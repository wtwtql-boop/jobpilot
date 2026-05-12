# JobPilot · 前后端 API 契约

> 本文档是前端 (`assets/api.js`) 与后端 (`FastAPI / Celery`) 之间的对齐文档。
> 任何字段调整都请同步更新这里 + Mock 数据 + 前端调用，避免双方失联。

## 0. 通用约定

| 项 | 取值 |
|---|---|
| 前端开发地址 | 直接 `index.html` 双击 |
| 后端默认 Base URL | `/api/v1`（可在 `assets/config.js` 中改） |
| Content-Type | 普通接口 `application/json`；上传接口 `multipart/form-data`；流式接口 `text/event-stream` |
| 字符编码 | UTF-8 |
| CORS | 后端需放行前端 origin（开发期可用 `*`） |
| 鉴权 | 当前不做。预留 `Authorization: Bearer <token>` header，后端如启用鉴权返回 401 即可 |
| 错误格式 | HTTP 4xx / 5xx 时返回 `{ "error": { "code": "string", "message": "string" } }` |

> **Mock 模式**：前端 `JOBPILOT_CONFIG.mock = true` 时，所有请求都不会真正发出，
> 由 `assets/api.js` 内部用 `mock-data.js` + `setTimeout` 模拟应答，方便后端未就绪时联调前端。

---

## 1. REST 接口（一问一答）

### 1.1 `POST /upload_resume`

**作用**：上传简历原始文件，返回服务端 `fileId` 用于后续解析。

**请求**：`multipart/form-data`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `file` | File | ✅ | 简历文件，PDF / DOC / DOCX / MD / TXT / HTML，<= 10 MB |

**响应**：

```json
{
  "fileId": "file_20260507_abc123",
  "fileName": "林见深_算法工程师.pdf",
  "size": 186342,
  "mime": "application/pdf"
}
```

---

### 1.2 `POST /parse_resume`

**作用**：根据 `fileId` 做结构化解析，返回 JSON + Markdown 双版本。

**请求**：

```json
{ "fileId": "file_20260507_abc123" }
```

**响应**：

```json
{
  "fileId": "file_20260507_abc123",
  "resumeJSON": {
    "basic": {
      "name": "林见深",
      "role": "算法工程师 / AI 应用开发",
      "email": "...",
      "phone": "...",
      "city": "上海 · 杨浦",
      "experience": "3 年",
      "target": "大模型应用 / LLM Agent / 推荐系统算法"
    },
    "expect": {
      "city":   ["上海", "杭州", "北京"],
      "salary": "30K - 50K",
      "direction": ["大模型应用", "LLM Agent", "RAG 系统"]
    },
    "education":[ { "school":"复旦大学", "major":"计算机", "degree":"硕士", "time":"2021-2024", "highlight":"..." } ],
    "work":     [ { "company":"字节跳动 · AI Lab", "role":"算法工程师（实习）", "time":"2023.06-2024.03", "points":["..."] } ],
    "projects": [ { "name":"JobPilot", "role":"全栈主力", "time":"2024.03-至今", "desc":"...", "tags":["LangGraph"] } ],
    "skills": {
      "core":  ["Python","PyTorch"],
      "llm":   ["Qwen","RAG"],
      "infra": ["Milvus","FAISS"],
      "soft":  ["跨团队协作"]
    }
  },
  "resumeMD": "# 林见深 · 算法工程师\n\n..."
}
```

> 字段命名与 `mock-data.js` 中 `mockResumeJSON` 完全一致；如需新增请保持兼容（不删旧字段）。

---

### 1.3 `POST /search_jobs`（一次性版）

**作用**：基于简历 JSON 生成 query 并搜索岗位，**一次返回所有结果**。流式版见 §2.1。

**请求**：

```json
{ "resumeJSON": { ... 同上 ... } }
```

**响应**：

```json
{
  "queries": ["大模型 应用 工程师 上海", "LLM Agent 算法工程师", "..."],
  "jobs": [
    {
      "id":       "j_001",
      "title":    "AI Agent 应用工程师",
      "company":  "字节跳动 · 抖音",
      "city":     "上海",
      "salary":   "30-55K · 14薪",
      "score":    93,
      "url":      "https://jobs.bytedance.com/...",
      "skills":   ["LangGraph", "Qwen", "RAG"],
      "reason":   "JD 核心要求 LLM Agent 框架经验，简历 JobPilot 项目高度匹配..."
    }
  ]
}
```

---

### 1.4 `POST /crawl_jobs`

**作用**：调用 `browser-use` 抓取岗位详情页 HTML（供 RAG 入库）。

**请求**：

```json
{ "urls": ["https://...", "https://..."] }
```

**响应**：

```json
{
  "pages": [
    { "url": "https://...", "title": "Job Detail #1", "size": 18, "chunks": 24 }
  ]
}
```

---

### 1.5 `POST /recommend_jobs`（一次性版）

**作用**：RAG 检索 Top-K 并生成匹配理由 / 差距分析。流式版见 §2.2。

**请求**：

```json
{ "resumeJSON": { ... }, "topK": 3 }
```

**响应**：

```json
{
  "topK": 3,
  "results": [
    {
      "id":        "j_001",
      "title":     "AI Agent 应用工程师 · 字节跳动",
      "location":  "上海",
      "score":     0.91,
      "hits":  ["JD 提到 LangGraph，简历项目命中", "..."],
      "gaps":  ["缺少线上 QPS 量化", "..."],
      "tip":   "建议在 JobPilot 项目中补充线上 QPS / 延迟数据"
    }
  ]
}
```

---

### 1.6 `POST /optimize_resume`（一次性版）

**作用**：按风格定向改写简历。流式版见 §2.3。

**请求**：

```json
{
  "resumeMD": "# 林见深 · 算法工程师\n...",
  "style":    "bigtech"
}
```

`style` 枚举：`bigtech` / `research` / `product` / `algo` / `backend`

**响应**：

```json
{
  "style":       "bigtech",
  "optimizedMD": "# 林见深 · 大模型应用工程师\n..."
}
```

---

## 2. SSE 流式接口

> **协议**：所有流式接口都使用 `POST` + `text/event-stream`，body 为 JSON。
> 前端用 `fetch` + `ReadableStream` 解析（不用 `EventSource`，因为 EventSource 仅支持 GET）。
>
> **事件帧格式**（与标准 SSE 一致）：
>
> ```
> event: <type>
> data: <json string>
>
> ```
>
> 事件之间用空行（`\n\n`）分隔。

### 2.0 通用事件类型

| event | data 字段 | 用途 |
|---|---|---|
| `stage` | `{ stage, label, status: "running" \| "done" \| "error" }` | 大阶段切换（前端用来高亮 4 阶段卡 / 思考气泡） |
| `thought` | `{ text }` | Agent 一句"想法"，作为 thinking step 写入当前 stage 气泡 |
| `tool` | `{ name, params, result?, status: "running" \| "ok" \| "warn" \| "err" }` | 工具调用卡（前端会显示一张 ToolCall 卡） |
| `result` | `{ ... 接口最终汇总 }` | 流结束前的最终聚合结果（可选） |
| `error` | `{ message, code? }` | 任意阶段出错都用这个事件，前端会显示红色 ToolCall 卡 + Toast |
| `done` | `{}` | 流正常结束的最后一帧 |

> 如果发生错误，请按 `error → done` 顺序发，让前端能复位"忙碌中"按钮状态。

---

### 2.1 `POST /stream/search_jobs`

**请求 body**：

```json
{ "resumeJSON": { ... } }
```

**特有事件**：

| event | data | 时机 |
|---|---|---|
| `query` | `{ "queries": ["...", "..."] }` | 每生成一组 query 推一帧（也可以一次推完） |
| `job`   | `{ ...单条岗位，结构同 §1.3 jobs[i] }` | 每检索/排序出一条岗位推一帧（前端逐张渲染卡片） |

**事件流示例**：

```
event: stage
data: {"stage":"profile","label":"读取简历画像","status":"running"}

event: thought
data: {"text":"加载简历 JSON · 提取求职方向"}

event: stage
data: {"stage":"profile","label":"读取简历画像","status":"done"}

event: stage
data: {"stage":"query","label":"生成 5 组检索 Query","status":"running"}

event: query
data: {"queries":["大模型 应用 工程师 上海"]}

event: query
data: {"queries":["LLM Agent 算法工程师"]}

event: stage
data: {"stage":"query","label":"生成 5 组检索 Query","status":"done"}

event: tool
data: {"name":"searchAPI.batch","params":{"queries":[...],"topK":10},"status":"running"}

event: tool
data: {"name":"searchAPI.batch","params":{...},"result":{"hits":87,"latencyMs":820},"status":"ok"}

event: job
data: {"id":"j_001","title":"AI Agent 应用工程师","company":"字节跳动",...}

event: job
data: {"id":"j_002",...}

event: result
data: {"total":6,"queries":[...]}

event: done
data: {}
```

---

### 2.2 `POST /stream/recommend_jobs`

**请求 body**：

```json
{ "resumeJSON": { ... }, "topK": 3 }
```

**stage 取值**（前端用这些 key 高亮 4 阶段卡）：

| stage | 含义 |
|---|---|
| `crawl`  | browser-use 抓取 JD |
| `embed`  | 切片 & Embedding |
| `query`  | 向量检索 Top-K |
| `reason` | LLM 生成匹配理由 |

**特有事件**：

| event | data | 时机 |
|---|---|---|
| `recommendation` | `{ ...结构同 §1.5 results[i] }` | 每生成一条 Top 推荐推一帧 |

---

### 2.3 `POST /stream/optimize_resume`

**请求 body**：

```json
{ "resumeMD": "...", "style": "bigtech" }
```

**特有事件**：

| event | data | 时机 |
|---|---|---|
| `token` | `{ "delta": "..." }` | LLM 每产出一段文字（可逐 token，也可几十字符一帧）就推一帧。前端会按顺序拼接到右侧 Markdown 编辑器 |

**事件流示例**：

```
event: stage
data: {"stage":"align","label":"目标岗位画像对齐","status":"running"}

event: thought
data: {"text":"关键词 / 硬技能注入"}

event: stage
data: {"stage":"align","status":"done"}

event: tool
data: {"name":"llm.generate","params":{"model":"Qwen2-72B","style":"bigtech"},"status":"running"}

event: token
data: {"delta":"# "}

event: token
data: {"delta":"林见深 · "}

event: token
data: {"delta":"大模型应用工程师\n\n"}

... 继续 token ...

event: tool
data: {"name":"llm.generate","result":{"tokensIn":940,"tokensOut":1520},"status":"ok"}

event: result
data: {"style":"bigtech","optimizedMD":"# 林见深 · 大模型应用工程师\n..."}

event: done
data: {}
```

> `result` 帧可省略；如果不发，前端会自动用拼接出来的 token 串作为最终 MD。

---

## 3. 错误处理

### REST 接口

后端如果失败请返回非 2xx 状态码 + 如下 JSON：

```json
{
  "error": {
    "code": "RESUME_PARSE_FAILED",
    "message": "无法识别简历正文，请尝试上传 PDF / Word"
  }
}
```

前端会用 Toast 显示 `message`。

### SSE 接口

请按下列顺序发两帧后关闭流：

```
event: error
data: {"message":"Milvus 连接超时","code":"MILVUS_TIMEOUT"}

event: done
data: {}
```

前端会：
- 把 `error` 事件渲染成一张红色 ToolCall 卡
- 弹一个 Toast
- 复位"忙碌中"按钮

---

## 4. 推荐的 FastAPI 实现要点

```python
# app.py（仅示意）
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import json, asyncio

app = FastAPI()

@app.post("/api/v1/upload_resume")
async def upload(file: UploadFile = File(...)):
    fid = save_to_minio(file)
    return {"fileId": fid, "fileName": file.filename, "size": file.size, "mime": file.content_type}

class ParseReq(BaseModel):
    fileId: str

@app.post("/api/v1/parse_resume")
async def parse(req: ParseReq):
    return llm_parser.parse(req.fileId)

# ---------- SSE ----------
def sse_event(event: str, data: dict) -> bytes:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf-8")

class SearchReq(BaseModel):
    resumeJSON: dict

@app.post("/api/v1/stream/search_jobs")
async def stream_search(req: SearchReq):
    async def gen():
        yield sse_event("stage", {"stage":"profile","label":"读取简历画像","status":"running"})
        yield sse_event("thought", {"text":"加载简历 JSON"})
        yield sse_event("stage", {"stage":"profile","label":"读取简历画像","status":"done"})
        ...
        async for job in agent.search(req.resumeJSON):
            yield sse_event("job", job)
        yield sse_event("done", {})
    return StreamingResponse(gen(), media_type="text/event-stream")
```

CORS 中间件：

```python
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
```

> SSE 接口务必加 `media_type="text/event-stream"`，并在反向代理（Nginx 等）关闭对应 location 的 `proxy_buffering`，否则前端拿不到流。

---

## 5. 联调 Checklist

- [ ] `IS_MOCK = false`（在 `assets/config.js` 改）
- [ ] `baseUrl` 指向后端真实地址（http://localhost:8000/api/v1 等）
- [ ] 后端 CORS 已放行前端 origin
- [ ] Nginx / 反代对 `/stream/*` 关闭 buffering
- [ ] 任意一个流式接口跑通后，再依次切到 search / rag / optimize 验证
- [ ] 浏览器 DevTools → Network 面板能看到 EventStream 类型的请求，且事件按预期到达
