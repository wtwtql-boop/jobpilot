"""
ResumeParse — 简历信息提取 + 岗位搜索

Usage:
    from resume_parse import parse_resume_text, search_jobs

    resume_json, resume_md = parse_resume_text(open("resume.md").read())
    jobs = await search_jobs(resume_json)

Requires:
    pip install anthropic httpx pydantic python-dotenv

Optional env vars:
    ANTHROPIC_API_KEY   — Claude API key for LLM-powered parsing
    SEARCH_PROVIDER      — "serper" / "tavily" / "mock" (default: mock)
    SERPER_API_KEY       — Serper.dev key (if using serper)
    TAVILY_API_KEY       — Tavily key (if using tavily)
"""

from .models import (
    ResumeJSON,
    BasicInfo,
    Expectation,
    Education,
    WorkExperience,
    Project,
    Skills,
    JobItem,
)
from .parser import parse_resume_text
from .search import search_jobs, generate_search_queries

__all__ = [
    "parse_resume_text",
    "search_jobs",
    "generate_search_queries",
    "ResumeJSON",
    "BasicInfo",
    "Expectation",
    "Education",
    "WorkExperience",
    "Project",
    "Skills",
    "JobItem",
]
