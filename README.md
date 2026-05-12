# JobPilot · 融合版（Project_merged）

> 把六份分工代码（前端 + 三个 Python 后端模块）融合到一个仓库，提供**一键运行的端到端 Demo**：
> 浏览器打开后，点击「上传简历 → 岗位搜索 → RAG 推荐 → 简历优化」会真实经过 FastAPI 后端
> 调用 `resume_parse / job_rag / resume_optimizer` 三个真实模块，并通过 SSE 实时回放
> 思考 / 工具调用 / token 级流式输出。

---

## 🚀 一键启动

### macOS / Linux
```bash
cd Project_merged
bash start.sh
```

### Windows
```bat
cd Project_merged
start.bat
```

启动脚本会自动：
1. 在 `backend/.venv` 创建虚拟环境（首次）
2. `pip install -r backend/requirements.txt`
3. 后台拉起 `uvicorn` 监听 :8000
4. 起一个 `http.server` 监听 :5173 提供前端静态文件
5. 自动打开浏览器：
   `http://localhost:5173/index.html?mock=0&api=http://localhost:8000/api/v1`

> 终端会同时打印 backend / frontend 地址，Ctrl-C 即可全部停掉。

---

## 📂 目录结构

```
Project_merged/
├── README.md                     # 本文件
├── start.sh / start.bat          # 一键启动
├── .gitignore
│
├── frontend/                     # 直接复制自 part_upload/jobpilot/，零改动
│   ├── index.html
│   ├── README.md                 # 前端模块自身说明
│   ├── samples/                  # 示例简历
│   └── assets/
│       ├── config.js             # mock=true 默认；启动脚本通过 ?mock=0&api=... 强制走 real
│       ├── api.js                # REST + SSE 封装
│       ├── app.js                # 6 Views + AgentUI
│       ├── styles.css / mock-data.js / history.js / api-contract.md / architecture.md
│
└── backend/                      # FastAPI 编排层（新增）
    ├── README.md                 # 后端独立说明
    ├── requirements.txt
    ├── .env.example              # 复制为 .env 后填 Key（可选）
    ├── main.py                   # FastAPI 入口（CORS + lifespan + /api/v1）
    ├── config.py                 # pydantic-settings 集中配置
    ├── sse_utils.py              # SSE 事件 helper
    ├── schemas/frontend.py       # 前端契约 Pydantic 模型
    ├── adapters/{resume,job}.py  # 三套 Schema 互转
    ├── storage/files.py          # 进程内 fileId → bytes
    ├── routers/
    │   ├── upload.py             # /upload_resume + /parse_resume
    │   ├── search.py             # /search_jobs + /stream/search_jobs
    │   ├── rag.py                # /crawl_jobs + /recommend_jobs + /stream/recommend_jobs
    │   └── optimize.py           # /optimize_resume + /stream/optimize_resume
    └── modules/                  # 三份分工模块（原样复制，不改源码）
        ├── resume_parse/         # A 同学：解析 + 搜索
        ├── job_rag/              # C 同学：browser-use + RAG
        └── resume_optimizer/     # D 同学：5 风格优化
```

---

## 🔌 API 协议

完整接口与 SSE 事件类型见 [`frontend/assets/api-contract.md`](./frontend/assets/api-contract.md)。

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/v1/upload_resume`        | multipart 上传 → `{fileId}` |
| POST | `/api/v1/parse_resume`         | `{fileId}` → `{resumeJSON, resumeMD}` |
| POST | `/api/v1/search_jobs`          | 一次性回退 |
| POST | `/api/v1/crawl_jobs`           | browser-use / 本地 fixture 抓取 |
| POST | `/api/v1/recommend_jobs`       | 一次性 RAG 回退 |
| POST | `/api/v1/optimize_resume`      | 一次性优化回退 |
| POST | `/api/v1/stream/search_jobs`     | SSE：`stage / thought / query / tool / job / result / done` |
| POST | `/api/v1/stream/recommend_jobs`  | SSE：`stage(crawl/embed/query/reason) / tool / thought / recommendation / result / done` |
| POST | `/api/v1/stream/optimize_resume` | SSE：`stage / tool / token / result / done` |

启动后访问 [`http://localhost:8000/docs`](http://localhost:8000/docs) 看 OpenAPI。

---

## ⚙️ 可选环境变量

复制 `backend/.env.example` 为 `backend/.env`，按需填写。**不填也能跑**，所有模块都有零依赖回退：

```bash
# resume_parse：不填 = 启发式正则；填 sk-ant-* = Claude
ANTHROPIC_API_KEY=

# resume_parse 搜索：mock = 生成 Boss/猎聘/拉勾直链；serper/tavily = 真搜索
SEARCH_PROVIDER=mock

# job_rag：默认 local 向量库 + 本地 fixture，无需任何 Key
JOB_RAG_VECTOR_BACKEND=local

# 其它见 .env.example
```

---


## ❓ 常见问题

- **打开浏览器仍然是 Mock 模式？**
  确认 URL 带了 `?mock=0&api=http://localhost:8000/api/v1`；浏览器控制台第一行会打印
  `[JobPilot] mode=REAL ...`。

- **CORS 报错？**
  后端默认 `allow_origins=["*"]`。若部署到不同源，改 `.env` 里的 `JOBPILOT_CORS_ORIGINS`。

- **PDF / DOCX 上传报 415？**
  目前 `/upload_resume` 编排层只解码文本类格式（.md / .txt / .html）。要支持 PDF/DOCX，
  在 `backend/requirements.txt` 取消注释 `PyPDF2 / python-docx`，并在 `routers/upload.py:_decode_resume`
  中扩展即可。Demo 默认建议直接用 `frontend/samples/1.md`。

- **真实 Anthropic / Serper 等 API Key 在哪？**
  `backend/.env` 自填即可。

---

🎉 **`bash start.sh` 直接开干。**
