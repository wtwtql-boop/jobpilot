# JobPilot Backend

FastAPI 编排层，把 `modules/resume_parse`、`modules/job_rag`、`modules/resume_optimizer`
三个分工模块串成一套 6 REST + 3 SSE 接口，对齐 `frontend/assets/api-contract.md`。

## 启动

推荐用根目录的 `start.sh`/`start.bat`。手动启动：

```bash
cd Project_merged/backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

打开 [http://localhost:8000/docs](http://localhost:8000/docs) 看 OpenAPI。

## 结构

```
backend/
├── main.py              FastAPI app；启动时把 ./modules 注入 sys.path
├── config.py            pydantic-settings 单例（端口、CORS、上传上限）
├── sse_utils.py         SSE 事件 helper（emit_stage/thought/tool/...）
├── schemas/frontend.py  前端契约模型
├── adapters/
│   ├── resume.py        ResumeJSON / ResumeData / 前端 dict 三方互转 + MD 渲染
│   └── job.py           JobItem / JobMatchResult / JobRequirement / RAGItem 互转
├── storage/files.py     进程内 fileId → bytes（LRU 上限 64）
├── routers/
│   ├── upload.py        /upload_resume + /parse_resume
│   ├── search.py        /search_jobs + /stream/search_jobs
│   ├── rag.py           /crawl_jobs + /recommend_jobs + /stream/recommend_jobs
│   └── optimize.py      /optimize_resume + /stream/optimize_resume
└── modules/             三个分工模块（原样复制，不改源码）
    ├── resume_parse/
    ├── job_rag/
    └── resume_optimizer/
```

## SSE 事件时序

### `/stream/search_jobs`
```
stage  profile running
thought "加载简历 JSON · 提取求职方向 / 期望城市"
stage  profile done
stage  query running
query  [<q1>]            ← 逐条 emit，由 generate_search_queries 真实产出
...
stage  query done
tool   searchAPI.batch running
tool   searchAPI.batch ok    ← await search_jobs() 完成
stage  rerank running
thought "去重 / 过滤重复公司..."
job    {...}                 ← 逐条 emit，来自 resume_parse.search_jobs
...
stage  rerank done
result {total, queries}
done
```

### `/stream/recommend_jobs`
```
stage  crawl running
tool   browser_use.scrape running
tool   browser_use.scrape ok   ← await job_rag.api.crawl_jobs() + index_jobs
stage  crawl done
stage  embed running
tool   embed ok
stage  embed done
stage  query running
tool   vector.query running
tool   vector.query ok         ← await job_rag.matching.retrieve_jobs
stage  query done
stage  reason running
thought "拼接 Top-K JD 片段..."
recommendation {...}           ← 逐条，来自 job_rag.matching.rank_jobs
...
stage  reason done
result {total, topK}
done
```

### `/stream/optimize_resume`
```
stage  align running
thought "关键词 / 硬技能注入..."
stage  align done
tool   optimizer.run running
tool   optimizer.run ok        ← await ResumeOptimizerAPI.optimize_resume
token  {delta}                  ← 把最终 markdown 切成 ~12 字符切片喂出
... (~N 帧)
result {style, optimizedMD}
done
```

> token 流是"事后切片模拟"：因为 `resume_optimizer` 不流式产出。
> 后续接入真实流式 LLM 时，只需替换 `routers/optimize.py:stream_optimize_resume`
> 中 `_chunk_for_token_stream` 那段为真实 token callback。

## Schema 适配速查

| 前端字段                | resume_parse 字段           | resume_optimizer 字段          |
|-------------------------|-----------------------------|--------------------------------|
| `basic.name`            | `BasicInfo.name`            | `ResumeData.name`              |
| `basic.email`           | `BasicInfo.email`           | `ResumeData.email`             |
| `basic.phone`           | `BasicInfo.phone`           | `ResumeData.phone`             |
| `basic.city`            | `BasicInfo.city`            | `ResumeData.location`          |
| `basic.target` + `expect.direction` | —                | `ResumeData.summary`（合成）   |
| `education[].school`    | `Education.school`          | `Education.institution`        |
| `education[].major`     | `Education.major`           | `Education.field`              |
| `education[].time`      | `Education.time`（"2019-2023"） | `start_date` / `end_date`（拆分） |
| `work[].company/role/time` | `WorkExperience.*`        | `Experience.company/position/duration` |
| `work[].points[]`       | `WorkExperience.points`     | `Experience.description`（join） |
| `projects[].desc`       | `Project.desc`              | `Project.description`          |
| `projects[].tags`       | `Project.tags`              | `Project.technologies`         |
| `skills.{core,llm,infra,soft}` | `Skills.*`            | `ResumeData.skills`（合并）    |
| `JobCard.{id,title,company,city,salary,skills,score,reason,url}` | `JobItem.*` 1:1 | `JobRequirement` 需合成 |
| `RAGItem.score/hits/gaps/tip` | —                     | 由 `JobMatchResult` 适配生成   |

## 故障排查

- 控制台报 `ModuleNotFoundError: resume_parse` → 检查 `backend/modules/resume_parse/__init__.py` 是否存在；`main.py` 启动时会把 `modules/` 加入 sys.path。
- `/parse_resume` 返回 415 → 上传的不是文本格式（.md/.txt/.html）。安装 PyPDF2 后扩展 `routers/upload.py:_decode_resume`。
- `/recommend_jobs` 返回空数组 → `job_rag` 索引为空。路由会自动用 `examples/sample_candidate_urls.json` 做一次 crawl+index 兜底；若仍为空检查 `job_rag/examples/local_jobs/` 是否存在。
- LLM 模式不生效 → 确认 `.env` 里 `ANTHROPIC_API_KEY` 是 `sk-ant-*` 开头。
