"""RAG / browser-use 抓取路由。

- POST /crawl_jobs              单次 JD 抓取（不变）
- POST /recommend_jobs          一次性回退（不变）
- POST /stream/recommend_jobs   SSE：交给 AgentRunner（场景 recommend）
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, HTTPException

from backend.adapters.job import (
    enrich_ragitem,
    frontend_to_resume_profile,
    matchresult_to_ragitem,
)
from backend.agent.runner import AgentRunner
from backend.agent.tracer import SSETracer
from backend.schemas.frontend import (
    CrawlPage,
    CrawlReq,
    CrawlResp,
    RecommendReq,
    RecommendResp,
)
from backend.sse_utils import make_sse_response

log = logging.getLogger("jobpilot.rag")

router = APIRouter()


# ---------------------------------------------------------------------------
# 内部 helper（被 REST 接口复用）
# ---------------------------------------------------------------------------
async def _crawl_and_index(urls: list[str]) -> tuple[list[dict], list[dict]]:
    from job_rag.api.routes import crawl_jobs as crawl_jobs_api  # type: ignore
    from job_rag.indexing.vector_store import index_jobs  # type: ignore
    from job_rag.schemas import JobPosting  # type: ignore

    payload = {"candidate_urls": [{"url": u} for u in urls]}
    result = await crawl_jobs_api(payload)
    jobs = result.get("jobs") or []
    failed = result.get("failed_urls") or []
    if jobs:
        await asyncio.to_thread(
            index_jobs, [JobPosting.from_dict(j) for j in jobs]
        )
    return jobs, failed


# ---------------------------------------------------------------------------
# REST 接口（保留原行为）
# ---------------------------------------------------------------------------
@router.post("/crawl_jobs", response_model=CrawlResp)
async def crawl_jobs(req: CrawlReq):
    try:
        jobs, _failed = await _crawl_and_index(req.urls)
    except Exception as e:  # noqa: BLE001
        log.exception("crawl_jobs failed")
        raise HTTPException(status_code=500, detail=f"抓取失败：{type(e).__name__}: {e}")

    pages: list[CrawlPage] = []
    for j in jobs:
        text = j.get("raw_text") or ""
        pages.append(
            CrawlPage(
                url=j.get("url", ""),
                title=j.get("title") or "",
                size=len(text),
                chunks=max(1, len(text) // 500),
            )
        )
    return CrawlResp(pages=pages)


@router.post("/recommend_jobs", response_model=RecommendResp)
async def recommend_jobs(req: RecommendReq):
    """一次性回退：跑 crawl_and_index + retrieve + rank，输出 RAGItem。"""
    from job_rag.matching.retriever import retrieve_jobs  # type: ignore
    from job_rag.matching.scorer import rank_jobs  # type: ignore

    profile = frontend_to_resume_profile(req.resumeJSON)
    try:
        retrieved = await asyncio.to_thread(retrieve_jobs, profile, req.topK)
        if not retrieved:
            # 索引空：用本地 fixture 兜底跑一次抓取
            try:
                from job_rag.config import EXAMPLES_DIR  # type: ignore
                import json as _json

                sample = EXAMPLES_DIR / "sample_candidate_urls.json"
                if sample.exists():
                    payload = _json.loads(sample.read_text(encoding="utf-8"))
                    urls = [
                        it.get("url")
                        for it in payload.get("candidate_urls", [])
                        if it.get("url")
                    ]
                    if urls:
                        await _crawl_and_index(urls)
                        retrieved = await asyncio.to_thread(
                            retrieve_jobs, profile, req.topK
                        )
            except Exception as e:  # noqa: BLE001
                log.warning("recommend fixture fallback failed: %s", e)

        ranked = await asyncio.to_thread(rank_jobs, profile, retrieved or [])
        items: list[dict] = []
        for m in ranked[: req.topK]:
            d = m.to_dict()
            items.append(enrich_ragitem(matchresult_to_ragitem(d), req.resumeJSON, d))
    except Exception as e:  # noqa: BLE001
        log.exception("recommend_jobs failed")
        raise HTTPException(status_code=500, detail=f"推荐失败：{type(e).__name__}: {e}")

    return RecommendResp(topK=req.topK, results=items)


# ---------------------------------------------------------------------------
# SSE：AgentRunner 接管
# ---------------------------------------------------------------------------
@router.post("/stream/recommend_jobs")
async def stream_recommend_jobs(req: RecommendReq):
    async def producer(q):
        tracer = SSETracer(q)
        runner = AgentRunner(
            scenario="recommend",
            tracer=tracer,
            resume_dict=req.resumeJSON,
            top_k=req.topK,
        )
        try:
            await runner.run()
        except Exception:
            pass

    return make_sse_response(producer)
