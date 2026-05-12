"""岗位搜索路由。

- POST /search_jobs           一次性回退（保持原行为）
- POST /stream/search_jobs    SSE：交给 AgentRunner（场景 search）
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, HTTPException

from backend.adapters.job import enrich_jobcard, jobitem_to_jobcard
from backend.adapters.resume import frontend_to_resume_parse
from backend.agent.runner import AgentRunner
from backend.agent.tracer import SSETracer
from backend.schemas.frontend import SearchReq, SearchResp
from backend.sse_utils import make_sse_response

log = logging.getLogger("jobpilot.search")

router = APIRouter()


# ---------------------------------------------------------------------------
# REST 一次性（不变行为）
# ---------------------------------------------------------------------------
@router.post("/search_jobs", response_model=SearchResp)
async def search_jobs_rest(req: SearchReq):
    from resume_parse import generate_search_queries, search_jobs

    try:
        resume_obj = frontend_to_resume_parse(req.resumeJSON)
        queries = await asyncio.to_thread(generate_search_queries, resume_obj)
        jobs = await search_jobs(resume_obj, queries=queries)
        cards = [
            enrich_jobcard(jobitem_to_jobcard(j), req.resumeJSON, queries)
            for j in jobs
        ]
    except Exception as e:  # noqa: BLE001
        log.exception("search_jobs failed")
        raise HTTPException(status_code=500, detail=f"搜索失败：{type(e).__name__}: {e}")
    return SearchResp(queries=queries, jobs=cards)


# ---------------------------------------------------------------------------
# SSE：AgentRunner 接管
# ---------------------------------------------------------------------------
@router.post("/stream/search_jobs")
async def stream_search_jobs(req: SearchReq):
    async def producer(q):
        tracer = SSETracer(q)
        runner = AgentRunner(
            scenario="search",
            tracer=tracer,
            resume_dict=req.resumeJSON,
        )
        try:
            await runner.run()
        except Exception:
            # AgentRunner 内部已 emit error + done
            pass

    return make_sse_response(producer)
