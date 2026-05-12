# ResumeParse — 简历信息提取 + 岗位搜索

从简历文本中抽取结构化信息，根据简历内容自动生成搜索 query 并搜索岗位，返回可访问的招聘链接。

## 安装

```bash
pip install -r requirements.txt
```

依赖：`anthropic`、`httpx`、`pydantic`、`python-dotenv`

> `anthropic` 和 `httpx` 为可选依赖——不配置 API Key 时自动回退到本地启发式模式。

## 快速开始

```python
import asyncio
from resume_parse import parse_resume_text, search_jobs

# 1. 解析简历 → 结构化 JSON + Markdown
resume_text = open("resume.md").read()
resume_json, resume_md = parse_resume_text(resume_text)

print(resume_json.basic.name)     # 姓名
print(resume_json.basic.role)     # 职位
print(resume_json.expect.salary)  # 期望薪资
print(resume_json.skills.core)    # 核心技能

# 2. 搜索岗位 → 可点击的招聘链接
async def main():
    jobs = await search_jobs(resume_json)
    for j in jobs:
        print(f"[{j.score}] {j.title} | {j.company} | {j.city}")
        print(f"  {j.url}")

asyncio.run(main())
```

## API

### `parse_resume_text(text: str) -> tuple[ResumeJSON, str]`

解析简历文本，返回结构化 JSON 和重建的 Markdown。

- **LLM 模式**：设置环境变量 `ANTHROPIC_API_KEY` 后使用 Claude 高精度提取
- **启发式模式**：无 API Key 时使用正则规则提取（覆盖常见中文简历格式）

### `search_jobs(resume_json: ResumeJSON, queries=None) -> list[JobItem]`

根据简历 JSON 搜索岗位，返回带有点击链接的岗位列表。

搜索后端通过 `SEARCH_PROVIDER` 环境变量配置：

| 值 | 说明 | 需要配置 |
|----|------|----------|
| `mock` | 生成 Boss直聘/猎聘/拉勾/智联招聘 直链 | 无需任何 Key |
| `serper` | Serper.dev Google 搜索 | `SERPER_API_KEY` |
| `tavily` | Tavily AI 搜索 | `TAVILY_API_KEY` |

### `generate_search_queries(resume_json: ResumeJSON) -> list[str]`

根据简历生成 5 个精准搜索 query。

## 环境变量

在项目根目录创建 `.env` 文件：

```bash
# LLM 解析（可选，不配置则用正则回退）
ANTHROPIC_API_KEY=sk-ant-xxxxxxxx

# 搜索引擎（可选，默认 mock）
SEARCH_PROVIDER=mock
SERPER_API_KEY=your-serper-key
TAVILY_API_KEY=tvly-xxxxxxxx
```

## 数据模型

### ResumeJSON

| 字段 | 类型 | 说明 |
|------|------|------|
| `basic` | BasicInfo | 姓名、职位、邮箱、电话、城市、年限、目标 |
| `expect` | Expectation | 期望城市、薪资、方向 |
| `education` | list[Education] | 学校、专业、学位、时间、亮点 |
| `work` | list[WorkExperience] | 公司、职位、时间、工作要点 |
| `projects` | list[Project] | 项目名、角色、时间、描述、技术标签 |
| `skills` | Skills | core / llm / infra / soft 四类技能 |

### JobItem

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | str | 岗位 ID |
| `title` | str | 岗位名称 |
| `company` | str | 公司名 |
| `city` | str | 城市 |
| `salary` | str | 薪资范围 |
| `skills` | list[str] | 要求的技能 |
| `score` | int | 匹配评分 |
| `reason` | str | 匹配理由 |
| `url` | str | 可点击的岗位链接 |

## 文件结构

```
resume_parse/
├── __init__.py      # 公开 API 导出
├── models.py        # Pydantic 数据模型
├── parser.py        # 简历解析（LLM + 正则回退）
├── search.py        # 岗位搜索（Search API + 直链生成）
├── requirements.txt
└── README.md
```

## 集成到其他项目

直接将 `resume_parse/` 文件夹复制到目标项目根目录：

```bash
cp -r resume_parse/ /path/to/other/project/
```

然后在目标项目中：

```python
from resume_parse import parse_resume_text, search_jobs
```
