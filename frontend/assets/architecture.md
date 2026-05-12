# JobPilot · 系统架构与工作流程（PPT 文本版）

> 本文件是系统「架构说明」页面的**文本镜像**，用于直接复制到 PPT / 答辩稿，无需截图。图形版本请在 `index.html` 的「架构说明」Tab 中查看（由 Mermaid 渲染）。

---

## 1. 产品定位

**JobPilot** 是一个 AI 驱动的求职辅助 Agent，覆盖简历解析 → 岗位搜索 → RAG 推荐 → 简历优化的端到端流程。系统面向求职者，目标是把 3-5 天的简历/岗位筛选工作压缩到 **5 分钟内** 完成，并输出可落地的简历优化结果。

## 2. 系统分层

```
┌──────────────────────────────────────────────────┐
│  前端（HTML · GPT / Gemini 风格）                  │
│  index.html · 三栏布局                            │
│  ├─ 侧边栏：品牌 / 5 入口 / 任务流程 / 会话历史      │
│  ├─ 工作区：Agent 流式输出 · 6 个模块视图           │
│  └─ 简历面板：预览卡片 / Markdown 源码 / 导出       │
└──────────────────────────────────────────────────┘
                    ↓ 用户目标 / 当前状态
┌──────────────────────────────────────────────────┐
│  Agent Orchestrator                              │
│  Agent Loop · Planner · Tool Router · Memory      │
│  ├─ Observe：读取 resumeJSON / jobs / JD / result │
│  ├─ Plan：判断下一步调用哪个工具                    │
│  ├─ Act：调用现有 6 个 API Tool                    │
│  └─ Memory：更新短期状态与长期偏好                  │
└──────────────────────────────────────────────────┘
                    ↓ REST / SSE / Tools
┌──────────────────────────────────────────────────┐
│  后端 API（FastAPI + Celery）                     │
│  /upload_resume · /parse_resume                   │
│  /search_jobs   · /crawl_jobs                     │
│  /recommend_jobs · /optimize_resume               │
└──────────────────────────────────────────────────┘
                    ↓
┌──────────────────────────────────────────────────┐
│  核心组件                                          │
│  Resume Parser (LLM)                              │
│  Search Aggregator                                │
│  browser-use Crawler                              │
│  Embedding (bge-m3)                               │
│  Vector DB (Milvus)                               │
│  LLM Optimizer (Qwen2 · SFT/DPO)                  │
└──────────────────────────────────────────────────┘
                    ↓
┌──────────────────────────────────────────────────┐
│  存储层                                            │
│  PostgreSQL · Redis · MinIO/S3                    │
└──────────────────────────────────────────────────┘
```

## 3. 完整 Pipeline（Agent 调度时序）

正式 Agent 版本中，下面步骤不是由前端硬编码串行推进，而是由 Agent Orchestrator 根据当前 Memory 判断下一步是否需要执行。

1. **用户上传简历** → 前端 → `/upload_resume`（得到 fileId）
2. **结构化解析** → `/parse_resume` → LLM Parser 输出 JSON + Markdown
3. **岗位搜索** → `/search_jobs` → 生成 5 组 query → 调用 Search API → 返回 Top-N
4. **抓取 JD** → `/crawl_jobs` → browser-use 抓取 Top-N 岗位详情 HTML
5. **向量化入库** → bge-m3 embedding → Milvus upsert
6. **RAG 推荐** → `/recommend_jobs` → 简历 embedding ANN 检索 → LLM 生成匹配理由/差距
7. **简历优化** → `/optimize_resume` → 按风格（大厂/科研/产品/算法/后端）LLM 改写
8. **结果返回前端** → Markdown 回填 → 用户可编辑 / 导出

## 4. Agent 化最小改造

当前 demo 原本更像固定 workflow。最小改动方式是在现有 6 个能力外层增加 **Agent Orchestrator**，不重写业务模块，只改变调度方式：

1. **Agent Loop**：Observe 当前状态 → Plan 下一步 → Act 调用工具 → Observation 读取结果 → Update Memory → 判断目标是否完成。
2. **Tool Use**：把 `/parse_resume`、`/search_jobs`、`/crawl_jobs`、`/recommend_jobs`、`/optimize_resume` 等接口注册为 Agent 可调用工具。
3. **Memory**：短期记忆保存 `resumeJSON`、岗位池、JD 页面、推荐结果和优化版本；长期记忆保存求职方向、城市偏好、风格反馈和历史投递。
4. **Reflection**：如果岗位匹配度低、城市不符、JD 信息不足或技能差距过大，Agent 可以重新生成 query、补抓 JD 或调整简历优化策略。
5. **Demo 展示**：新增「Agent 详解」页，以 Thought / Action / Observation 日志展示 Agent 如何按状态动态调用工具。

## 5. 6 个 API 接口

| 方法 | 路径 | 入参 | 出参 |
|------|------|------|------|
| POST | `/upload_resume` | `file` (multipart) | `fileId`、`size` |
| POST | `/parse_resume` | `fileId` | `resumeJSON`、`resumeMD` |
| POST | `/search_jobs` | `resumeJSON` | `queries[]`、`jobs[]` |
| POST | `/crawl_jobs` | `urls[]` | `pages[]`（含 chunks / size / title）|
| POST | `/recommend_jobs` | `resumeJSON`、`topK` | `results[]`（hits / gaps / tip）|
| POST | `/optimize_resume` | `resumeMD`、`style` | `optimizedMD` |

## 6. 评测指标

| 指标 | 目标值 | 说明 |
|------|--------|------|
| 简历解析准确率 | **96.2%** | 字段级 F1，基于 500 份人工标注集 |
| 岗位信息抽取完整率 | **91.5%** | JD 6 字段（职位/公司/技能/城市/薪资/经验）均被抽取 |
| 推荐 Top-3 匹配度 | **0.83** | 与专家标注相关性（Spearman） |
| 优化前后质量 Δ | **+38%** | 人工评测"通过率"相对提升 |

## 7. 关键技术选型

| 层 | 技术 | 原因 |
|----|------|------|
| Agent Orchestrator | 轻量状态机 / LangGraph | 将固定 workflow 升级为可观察、可规划、可调用工具的 Agent Loop |
| LLM | Qwen2-72B-Instruct | 中文 & 工具调用能力强、生态完善 |
| Embedding | bge-m3 | 多语言 & 多粒度检索 |
| Vector DB | Milvus | 成熟、易运维、HNSW/IVF 双索引 |
| 抓取 | browser-use | 基于 Playwright 的 LLM 可控浏览器 |
| 后端 | FastAPI + Celery | 轻量高性能，异步任务天然适合 LLM 流式 |
| 前端 | 原生 HTML + CSS | 零依赖，Demo 一键打开 |
| 对齐 | SFT + DPO + GRPO | 简历改写领域已验证有效 |

## 8. 团队分工示意

| 成员 | 职责 |
|------|------|
| A | 简历解析 & 岗位搜索：Parser / Prompt / Search API |
| B | 前端 Agent UI：HTML / 三栏布局 / 交互 |
| C | RAG & 抓取：browser-use / Milvus / Rerank |
| D | 简历优化：SFT / DPO / Prompt / 风格适配 |
| E | PPT & 演示：PPT / 录屏 / Demo 脚本 |
| F | 后端编排 & 集成：FastAPI / 缓存 / 评测 |

## 9. Demo 演示顺序（录屏建议 4-6 分钟）

1. **0:00-0:30** 打开 `Project/index.html`，介绍三栏骨架与 GPT/Gemini 风格
2. **0:30-1:30** 上传简历 → 点击"载入候选人简历（示例）" → 右侧看到结构化卡片
3. **1:30-2:30** 切换"岗位搜索" → 演示流式 5 组 query 生成 + 6 张岗位卡片
4. **2:30-3:30** 切换"RAG 推荐" → 演示 4 阶段流程 + Top-3 匹配理由 & 差距
5. **3:30-4:30** 切换"简历优化" → 选择"算法岗风" → 看右侧源码 Tab 实时切换 → 对比视图
6. **4:30-5:20** 切换"Agent 详解" → 展示 Agent Loop、Memory、Tools，并运行一次决策日志
7. **5:20-6:00** 切换"架构说明" → 展示 Mermaid 架构图、时序图、API、评测指标
