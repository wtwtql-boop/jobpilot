"""
Job search — generates search queries from parsed resume JSON, calls external
search APIs (Serper / Tavily), or falls back to generating direct links to
Chinese recruitment platforms (Boss直聘, 猎聘, 拉勾, 智联招聘, 51Job).
"""

from __future__ import annotations

import json
import os
import re
from urllib.parse import quote

from dotenv import load_dotenv

from .models import ResumeJSON, JobItem

load_dotenv()

_ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
_SEARCH_PROVIDER = os.getenv("SEARCH_PROVIDER", "mock")
_SERPER_API_KEY = os.getenv("SERPER_API_KEY", "")
_TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")

QUERY_GENERATION_PROMPT = """You are a job search query generator. Based on the candidate's resume below,
generate 5 targeted search queries that would find relevant job listings on Chinese
recruitment platforms (Boss直聘, 猎聘, 拉勾, 智联招聘, etc.).

Rules:
- Each query should combine: role/position + key skills + preferred cities
- Queries should be in Chinese, matching how recruiters post jobs
- Vary the angle: some by role, some by skill, some by industry
- Keep each query under 30 characters — concise enough for a search box

Resume JSON:
"""


def generate_search_queries(resume_json: ResumeJSON) -> list[str]:
    """Generate targeted job search queries from a parsed resume."""
    if _ANTHROPIC_API_KEY and "sk-ant" in _ANTHROPIC_API_KEY:
        return _generate_with_claude(resume_json)
    return _generate_heuristic(resume_json)


def _generate_with_claude(resume_json: ResumeJSON) -> list[str]:
    from anthropic import Anthropic

    client = Anthropic(api_key=_ANTHROPIC_API_KEY)
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=512,
        temperature=0.3,
        messages=[
            {
                "role": "user",
                "content": QUERY_GENERATION_PROMPT
                + json.dumps(resume_json.model_dump(), ensure_ascii=False, indent=2),
            }
        ],
    )
    raw = response.content[0].text.strip()
    queries = _extract_queries_from_text(raw)
    return queries[:5] if len(queries) >= 3 else _generate_heuristic(resume_json)


def _extract_queries_from_text(text: str) -> list[str]:
    queries = []
    for line in text.split("\n"):
        line = line.strip()
        line = re.sub(r"^[\d]+[\.\)、]\s*", "", line)
        line = re.sub(r"^[-\*•]\s*", "", line)
        line = line.strip('"').strip("'").strip()
        if line and len(line) >= 3:
            queries.append(line)
    return queries


def _generate_heuristic(resume_json: ResumeJSON) -> list[str]:
    b = resume_json.basic
    e = resume_json.expect
    skills_all = resume_json.skills.core + resume_json.skills.llm + resume_json.skills.infra
    cities = e.city if e.city else ([b.city] if b.city else ["全国"])
    primary_city = cities[0] if cities else "全国"

    queries = []

    if b.role and skills_all:
        queries.append(f"{skills_all[0]} {b.role} {primary_city}")
    elif b.role:
        queries.append(f"{b.role} {primary_city}")

    if e.direction:
        queries.append(f"{e.direction[0]} {primary_city}")
    elif b.target:
        queries.append(f"{b.target} {primary_city}")

    if len(skills_all) >= 2:
        queries.append(f"{skills_all[0]} {skills_all[1]} 工程师 {primary_city}")
    if len(skills_all) >= 1:
        queries.append(f"{skills_all[0]} 高级 {primary_city}")
    if len(cities) >= 2:
        alt_city = cities[1]
        if b.role:
            queries.append(f"{b.role} {alt_city}")
        elif skills_all:
            queries.append(f"{skills_all[0]} 岗位 {alt_city}")

    seen = set()
    unique = []
    for q in queries:
        if q not in seen:
            seen.add(q)
            unique.append(q)
    return unique[:5]


async def search_jobs(
    resume_json: ResumeJSON, queries: list[str] | None = None
) -> list[JobItem]:
    """
    Search for job listings based on resume data.

    Uses the SEARCH_PROVIDER env var to choose the search backend:
    - "serper" → Serper.dev Google Search
    - "tavily" → Tavily AI Search
    - "mock"  → direct links to Chinese job platforms (default, no API key needed)
    """
    if queries is None:
        queries = generate_search_queries(resume_json)

    if _SEARCH_PROVIDER == "serper":
        jobs = await _search_serper(queries, resume_json)
    elif _SEARCH_PROVIDER == "tavily":
        jobs = await _search_tavily(queries, resume_json)
    else:
        jobs = _generate_direct_links(queries, resume_json)

    return jobs


def search_jobs_sync(
    resume_json: ResumeJSON, queries: list[str] | None = None
) -> list[JobItem]:
    """Synchronous wrapper for search_jobs."""
    import asyncio

    return asyncio.run(search_jobs(resume_json, queries))


async def _search_serper(
    queries: list[str], resume_json: ResumeJSON
) -> list[JobItem]:
    if not _SERPER_API_KEY:
        return _generate_direct_links(queries, resume_json)

    import httpx

    all_jobs: list[JobItem] = []
    async with httpx.AsyncClient(timeout=30.0) as client:
        for q in queries[:3]:
            try:
                resp = await client.post(
                    "https://google.serper.dev/search",
                    headers={
                        "X-API-KEY": _SERPER_API_KEY,
                        "Content-Type": "application/json",
                    },
                    json={"q": f"{q} 招聘", "gl": "cn", "hl": "zh-cn", "num": 5},
                )
                data = resp.json()
                for i, item in enumerate(data.get("organic", [])[:5]):
                    all_jobs.append(
                        JobItem(
                            id=f"SRP-{len(all_jobs)+1:03d}",
                            title=item.get("title", q),
                            company=_extract_company(
                                item.get("title", ""), item.get("snippet", "")
                            ),
                            city=_extract_city(item.get("snippet", "")),
                            salary="",
                            skills=[],
                            score=max(90 - i * 3, 60),
                            reason=item.get("snippet", "")[:200],
                            url=item.get("link", ""),
                        )
                    )
            except Exception:
                continue

    if not all_jobs:
        return _generate_direct_links(queries, resume_json)
    return all_jobs[:10]


async def _search_tavily(
    queries: list[str], resume_json: ResumeJSON
) -> list[JobItem]:
    if not _TAVILY_API_KEY:
        return _generate_direct_links(queries, resume_json)

    import httpx

    all_jobs: list[JobItem] = []
    async with httpx.AsyncClient(timeout=30.0) as client:
        for q in queries[:3]:
            try:
                resp = await client.post(
                    "https://api.tavily.com/search",
                    json={
                        "api_key": _TAVILY_API_KEY,
                        "query": f"{q} 招聘 岗位",
                        "search_depth": "basic",
                        "max_results": 5,
                    },
                )
                data = resp.json()
                for i, item in enumerate(data.get("results", [])[:5]):
                    all_jobs.append(
                        JobItem(
                            id=f"TVL-{len(all_jobs)+1:03d}",
                            title=item.get("title", q),
                            company="",
                            city="",
                            salary="",
                            skills=[],
                            score=max(90 - i * 3, 60),
                            reason=item.get("content", "")[:200],
                            url=item.get("url", ""),
                        )
                    )
            except Exception:
                continue

    if not all_jobs:
        return _generate_direct_links(queries, resume_json)
    return all_jobs[:10]


def _generate_direct_links(
    queries: list[str], resume_json: ResumeJSON
) -> list[JobItem]:
    """Generate real, clickable search URLs for major Chinese job platforms."""
    b = resume_json.basic
    e = resume_json.expect
    skills_all = resume_json.skills.core + resume_json.skills.llm + resume_json.skills.infra
    cities = e.city if e.city else ([b.city] if b.city else ["全国"])

    platforms = [
        {
            "name": "Boss直聘",
            "build_url": lambda q, c, raw_c: (
                f"https://www.zhipin.com/web/geek/job?"
                f"query={q}&city={_boss_city_code(raw_c)}"
            ),
        },
        {
            "name": "猎聘",
            "build_url": lambda q, c, raw_c: (
                f"https://www.liepin.com/zhaopin/?key={q}&dqs={c}"
            ),
        },
        {
            "name": "拉勾",
            "build_url": lambda q, c, raw_c: (
                f"https://www.lagou.com/jobs/list_{q}?city={c}"
            ),
        },
        {
            "name": "智联招聘",
            "build_url": lambda q, c, raw_c: (
                f"https://sou.zhaopin.com/?kw={q}&city={c}"
            ),
        },
        {
            "name": "51Job",
            "build_url": lambda q, c, raw_c: (
                f"https://we.51job.com/pc/search?keyword={q}&location={c}"
            ),
        },
    ]

    jobs: list[JobItem] = []
    job_id = 0

    for query in queries[:3]:
        for city in cities[:2]:
            for platform in platforms[:4]:
                job_id += 1
                if job_id > 12:
                    break
                encoded_query = quote(query)
                encoded_city = quote(city)
                url = platform["build_url"](encoded_query, encoded_city, city)
                jobs.append(
                    JobItem(
                        id=f"J-{job_id:03d}",
                        title=query,
                        company=platform["name"],
                        city=city,
                        salary=_estimate_salary(resume_json),
                        skills=skills_all[:5] if skills_all else [],
                        score=max(88 - job_id * 4, 55),
                        reason=f"在{platform['name']}搜索「{query}」的岗位结果",
                        url=url,
                    )
                )
            if job_id > 12:
                break
        if job_id > 12:
            break

    return jobs


def _boss_city_code(city: str) -> str:
    mapping = {
        "北京": "101010100", "上海": "101020100", "广州": "101280100",
        "深圳": "101280600", "杭州": "101210100", "成都": "101270100",
        "南京": "101190100", "武汉": "101200100", "西安": "101110100",
        "苏州": "101190400", "重庆": "101040100", "长沙": "101250100",
        "合肥": "101220100", "厦门": "101230200", "天津": "101030100",
    }
    for key, code in mapping.items():
        if key in city:
            return code
    return "101020100"


def _estimate_salary(resume_json: ResumeJSON) -> str:
    salary = resume_json.expect.salary
    if salary:
        return salary
    exp = resume_json.basic.experience
    if exp:
        try:
            years = int(re.search(r"(\d+)", exp).group(1))
            if years <= 1:
                return "10K - 20K"
            elif years <= 3:
                return "20K - 40K"
            elif years <= 5:
                return "30K - 55K"
            else:
                return "40K - 70K"
        except (ValueError, AttributeError):
            pass
    return "面议"


def _extract_company(title: str, snippet: str) -> str:
    for part in title.split("·"):
        part = part.strip()
        if 2 <= len(part) <= 20:
            return part
    return ""


def _extract_city(text: str) -> str:
    for c in [
        "北京", "上海", "深圳", "广州", "杭州", "成都", "南京",
        "武汉", "西安", "苏州", "重庆", "长沙", "合肥", "厦门",
    ]:
        if c in text:
            return c
    return ""
