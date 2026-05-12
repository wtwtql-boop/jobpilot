"""前端契约 Pydantic 模型。

字段命名严格对齐 frontend/assets/api-contract.md 与 mock-data.js。
注意：resumeJSON 和 JobCard 的字段名恰好与 resume_parse.models 一致，
因此本模块的模型在编排层既用作前端契约，也作为内部传递格式。
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# /upload_resume
# ---------------------------------------------------------------------------
class UploadResp(BaseModel):
    fileId: str
    fileName: str
    size: int
    mime: str


# ---------------------------------------------------------------------------
# /parse_resume
# ---------------------------------------------------------------------------
class ParseReq(BaseModel):
    fileId: str


class ParseResp(BaseModel):
    """与 mock-data.mockResumeJSON 保持一致的形态。

    字段含义对照 resume_parse.models.ResumeJSON：
    - basic   ↔ BasicInfo
    - expect  ↔ Expectation
    - work    ↔ list[WorkExperience]
    - projects↔ list[Project]
    - skills  ↔ Skills
    """

    model_config = ConfigDict(extra="allow")

    fileId: str
    resumeJSON: dict[str, Any]
    resumeMD: str


# ---------------------------------------------------------------------------
# /search_jobs · /stream/search_jobs
# ---------------------------------------------------------------------------
class SearchReq(BaseModel):
    resumeJSON: dict[str, Any]


class JobCard(BaseModel):
    """前端 JobCard 形态（与 resume_parse.JobItem 字段一致）。"""

    model_config = ConfigDict(extra="allow")

    id: str
    title: str
    company: str
    city: str = ""
    salary: str = ""
    skills: list[str] = Field(default_factory=list)
    score: int = 0
    reason: str = ""
    url: str = ""


class SearchResp(BaseModel):
    queries: list[str]
    jobs: list[JobCard]


# ---------------------------------------------------------------------------
# /crawl_jobs
# ---------------------------------------------------------------------------
class CrawlReq(BaseModel):
    urls: list[str]


class CrawlPage(BaseModel):
    url: str
    title: str = ""
    size: int = 0
    chunks: int = 0


class CrawlResp(BaseModel):
    pages: list[CrawlPage]


# ---------------------------------------------------------------------------
# /recommend_jobs · /stream/recommend_jobs
# ---------------------------------------------------------------------------
class RecommendReq(BaseModel):
    resumeJSON: dict[str, Any]
    topK: int = 3


class RAGItem(BaseModel):
    """前端 RAG 推荐项（详见 frontend/assets/mock-data.js mockRAGResults）。"""

    model_config = ConfigDict(extra="allow")

    id: str
    title: str
    location: str = ""
    score: float = 0.0
    hits: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    tip: str = ""


class RecommendResp(BaseModel):
    topK: int
    results: list[RAGItem]


# ---------------------------------------------------------------------------
# /optimize_resume · /stream/optimize_resume
# ---------------------------------------------------------------------------
class OptimizeReq(BaseModel):
    """前端契约 style: bigtech | research | product | algo | backend"""

    resumeMD: str
    style: str = "bigtech"


class OptimizeResp(BaseModel):
    style: str
    optimizedMD: str
