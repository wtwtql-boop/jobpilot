# JobPilot · AI 求职辅助系统 Demo

> 统一入口 HTML Demo，覆盖 **简历上传 → 岗位搜索 → RAG 推荐 → 简历优化** 完整流程，采用 **GPT / Gemini 风格**的三栏交互设计。

---

## 🚀 快速开始

直接**双击** `index.html` 即可在浏览器打开，无需任何服务器。

> 建议使用 **Chrome / Edge / Safari** 最新版；首次打开时需联网加载 Tailwind/Mermaid/marked 等 CDN 资源。

## 📂 目录结构

```
jobpilot/
├── index.html                    # 统一入口（三栏布局骨架）
├── README.md                     # 使用说明（本文件）
└── assets/
    ├── config.js                 # 全局开关：mock / baseUrl / 超时
    ├── styles.css                # 统一样式系统（CSS 变量 + GPT/Gemini 风）
    ├── api.js                    # REST + SSE 真实接口封装（含 Mock 兜底）
    ├── history.js                # localStorage 会话历史持久化
    ├── app.js                    # 应用主逻辑（Router + AppState + AgentUI + 6 Views）
    ├── mock-data.js              # 简历 / 岗位 / RAG / 5 种优化风格的硬编码数据
    ├── api-contract.md           # 前后端 API 契约文档（给后端同事）
    └── architecture.md           # 架构与工作流文本版（PPT 友好）
```

## 🧩 6 个功能模块

| 顺序 | 模块 | 主要内容 |
|------|------|----------|
| 1 | **上传简历** | 拖拽/点击上传 · 一键载入示例简历 · 流式解析动画 · 右侧结构化预览 |
| 2 | **岗位搜索** | Chat 风格输出 5 组 Query · Search API 工具调用卡 · 6 张岗位匹配卡片 |
| 3 | **RAG 推荐** | browser-use 抓取 · bge-m3 向量化 · Milvus 检索 · Top-3 匹配理由 & 差距 |
| 4 | **简历优化** | 大厂/科研/产品/算法/后端 5 种风格 · 右侧 MD 实时编辑 · 对比视图 · 撤销 |
| 5 | **Agent 详解** | Agent Loop · Planner · Tool Use · Memory · Reflection · 可运行决策日志 |
| 6 | **架构说明** | Mermaid 架构图 · 时序图 · 6 个 API 表 · 4 项评测指标 · 团队分工（截图可用） |

## 🎬 Demo 演示建议（4-6 分钟录屏）

1. **0:00-0:30** 介绍三栏骨架与 GPT/Gemini 风格
2. **0:30-1:30** 上传简历 → 点击「载入候选人简历（示例）」→ 右侧看到结构化卡片
3. **1:30-2:30** 切换「岗位搜索」→ 点击「开始搜索」→ 观察流式 Query 生成、工具调用、6 张岗位卡
4. **2:30-3:30** 切换「RAG 推荐」→ 点击「开始 RAG 推荐」→ 4 阶段流程 + Top-3 匹配卡
5. **3:30-4:30** 切换「简历优化」→ 选择「算法岗风」→ 点击「开始优化」→ 切到"源码"Tab 看 MD → 点击「对比视图」
6. **4:30-5:10** 切换「Agent 详解」→ 展示 Agent Loop、Memory、Tools，并运行一次决策日志
7. **5:10-5:40** 切换「架构说明」→ 展示架构图、时序图、API 表、评测指标

## 🖼 交互亮点

- **三栏固定布局**：左侧导航 / 中间 Agent 工作区 / 右侧简历预览 & MD 编辑
- **AI Agent 过程可视化**：思考气泡（多步骤按序点亮）+ 工具调用代码卡（ok/warn/err 三态）+ 流式打字机
- **最小 Agent 化改造**：新增 Agent Orchestrator 展示层，把 6 个接口包装为 Tools，并通过 Memory + Agent Loop 决定下一步
- **跨模块状态保留**：简历上传后，搜索 / RAG / 优化 全部共享同一个 `AppState.resumeJSON`
- **Markdown 实时编辑**：右侧「源码」Tab 编辑后，「预览」Tab 同步刷新（防抖 150ms）
- **风格化对比视图**：优化后点击「对比视图」，新增行会用绿色高亮
- **响应式**：< 940px 侧边栏与简历面板自动折叠为抽屉

## 🔌 接入真实后端

> 详细接口契约（含 SSE 事件协议）请看 [`assets/api-contract.md`](./assets/api-contract.md)。

### 一键切换 Mock / Real

所有开关都集中在 [`assets/config.js`](./assets/config.js)：

```js
window.JOBPILOT_CONFIG = {
  mock: true,              // ⬅️ 后端就绪后改为 false
  baseUrl: '/api/v1',      // ⬅️ 真实后端 URL
  sseBaseUrl: '/api/v1',
  timeoutMs: 60000,
  storagePrefix: 'jobpilot.'
};
```

也可以临时通过 URL 参数覆盖（无需改代码）：

| URL | 效果 |
|---|---|
| `index.html?mock=1` | 强制走 Mock |
| `index.html?mock=0` | 强制走真实后端 |
| `index.html?api=http://192.168.1.10:8000/api/v1` | 临时切换 baseUrl |

启动后浏览器控制台会打印当前模式：`[JobPilot] mode=REAL · baseUrl=/api/v1`。

### 真实后端需要实现的接口

**6 个 REST 接口**（一问一答）：

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/upload_resume` | multipart 上传简历文件，返回 `fileId` |
| POST | `/parse_resume`  | 按 `fileId` 解析，返回 `resumeJSON + resumeMD` |
| POST | `/search_jobs`   | 一次性搜索（前端不直接用，仅作回退） |
| POST | `/crawl_jobs`    | browser-use 抓取 JD HTML |
| POST | `/recommend_jobs`| 一次性 RAG 推荐（前端不直接用，仅作回退） |
| POST | `/optimize_resume` | 一次性优化（前端不直接用，仅作回退） |

**3 个 SSE 流式接口**（前端默认走这三条）：

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/stream/search_jobs`     | 边出 query / 边出 job 卡 |
| POST | `/stream/recommend_jobs`  | 4 阶段 + 逐条 Top 推荐 |
| POST | `/stream/optimize_resume` | token 级流式输出，实时写入右侧 MD 编辑器 |

### SSE 事件类型

```
event: stage    → { stage, label, status: "running"|"done"|"error" }
event: thought  → { text }                           # 一句"想法"
event: tool     → { name, params, result?, status } # 工具调用卡
event: query    → { queries: [...] }                # 仅 search
event: job      → { ...单条岗位 }                    # 仅 search
event: token    → { delta }                         # 仅 optimize
event: recommendation → { ...单条 RAG 结果 }         # 仅 recommend
event: result   → { ... 最终汇总 }
event: error    → { message, code? }
event: done     → {}
```

---

## 🗂 会话历史（localStorage）

- 侧边栏「新建求职会话」会创建一条新的 session，写入浏览器 `localStorage`（key 前缀 `jobpilot.`）。
- 每次解析 / 搜索 / RAG / 优化完成后会自动持久化当前 AppState（防抖 200ms）。
- 鼠标悬停在历史项上可看到🗑️删除按钮。
- 当前未做账号体系；不同设备 / 浏览器之间不同步，清空浏览器数据会丢失会话。
- 如需迁移到后端数据库，只需替换 [`assets/history.js`](./assets/history.js) 的 `list / save / remove` 实现，上层无感知。

## 📊 用于 PPT 的素材

- **Agent Loop / 架构图 / 时序图**：打开 `index.html` → 「Agent 详解」或「架构说明」Tab，浏览器 **右键 → 另存图片** 即可导出 SVG。
- **纯文本版**：直接复制 [`assets/architecture.md`](./assets/architecture.md) 到 PPT 备注区。
- **评测指标 / API 表 / 团队分工**：「架构说明」Tab 内已排好版，截图即用。

## ⚠️ 注意事项

- **Mock 模式（默认）**：所有数据为硬编码模拟，不会真的发出请求。
- **Real 模式**：前端会发出真实 fetch / SSE 请求；如果直接 `file://` 双击打开 `index.html` 调用 `/api/v1`，会因 CORS / 协议问题失败。建议：
  - 用 `python -m http.server 5173` 起一个本地静态服务器
  - 或把前端文件部署到与后端同源的路径（如 nginx 反代 `/api/` 到 FastAPI）
- 「载入候选人简历（示例）」按钮始终走 Mock 数据（不会调真实后端的 `/upload_resume`），方便演示 / 录屏。
- Mermaid / marked.js / Font Awesome / Google Fonts 通过公网 CDN 加载，离线环境样式会降级。

## 🧑‍💻 团队分工

| 成员 | 职责 |
|------|------|
| A | 简历解析 & 岗位搜索 |
| B | 前端 Agent UI（本 Demo） |
| C | RAG 与 browser-use 抓取 |
| D | 简历优化（SFT / DPO / GRPO） |
| E | PPT 与演示视频 |
| F | 后端 API 编排 & 集成测试 |

---

**🎉 打开 `index.html`，开始你的 JobPilot 之旅。**
