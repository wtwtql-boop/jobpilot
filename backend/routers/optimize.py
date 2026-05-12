"""简历优化路由。

- POST /optimize_resume          一次性回退（保留原行为）
- POST /stream/optimize_resume   SSE：交给 AgentRunner（场景 optimize）
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from backend.adapters.job import synthesize_job_requirement
from backend.adapters.resume import (
    frontend_to_optimizer_data,
    map_style,
    optimized_resume_to_markdown,
)
from backend.agent.runner import AgentRunner
from backend.agent.tracer import SSETracer
from backend.schemas.frontend import OptimizeReq, OptimizeResp
from backend.sse_utils import make_sse_response

log = logging.getLogger("jobpilot.optimize")

router = APIRouter()


_RESUME_FALLBACK = {
    "basic": {"name": "候选人"},
    "expect": {"city": [], "salary": "", "direction": []},
    "education": [],
    "work": [],
    "projects": [],
    "skills": {"core": [], "llm": [], "infra": [], "soft": []},
}


def _md_to_rough_resume_dict(md: str) -> dict:
    """前端只传了 resumeMD（无结构化 JSON），用 resume_parse 做一次启发式解析。"""
    try:
        from resume_parse import parse_resume_text

        rj, _ = parse_resume_text(md or "")
        return rj.model_dump()
    except Exception as e:  # noqa: BLE001
        log.warning("resume parse fallback for optimize: %s", e)
        return dict(_RESUME_FALLBACK)


async def _optimize_md(resume_md: str, fe_style: str) -> str:
    from resume_optimizer import OptimizeRequest, ResumeOptimizerAPI

    style = map_style(fe_style)
    resume_dict = _md_to_rough_resume_dict(resume_md)
    optimizer_resume = frontend_to_optimizer_data(resume_dict)
    job_req = synthesize_job_requirement(style, resume_dict)

    api = ResumeOptimizerAPI()
    request = OptimizeRequest(
        resume=optimizer_resume,
        job_requirements=job_req,
        style=style,
        output_format="markdown",
    )
    response = await api.optimize_resume(request)
    if not response.success or not response.optimized_resume:
        raise RuntimeError(response.error_message or "optimize failed")

    return optimized_resume_to_markdown(response.optimized_resume)


# ---------------------------------------------------------------------------
# REST
# ---------------------------------------------------------------------------
@router.post("/optimize_resume", response_model=OptimizeResp)
async def optimize_resume(req: OptimizeReq):
    try:
        md = await _optimize_md(req.resumeMD, req.style)
    except Exception as e:  # noqa: BLE001
        log.exception("optimize_resume failed")
        raise HTTPException(status_code=500, detail=f"优化失败：{type(e).__name__}: {e}")
    return OptimizeResp(style=req.style, optimizedMD=md)


# ---------------------------------------------------------------------------
# SSE
# ---------------------------------------------------------------------------
@router.post("/stream/optimize_resume")
async def stream_optimize_resume(req: OptimizeReq):
    async def producer(q):
        # 把 md 解析一次，让 runner 拿到 resume_dict 上下文
        resume_dict = _md_to_rough_resume_dict(req.resumeMD)
        tracer = SSETracer(q)
        runner = AgentRunner(
            scenario="optimize",
            tracer=tracer,
            resume_dict=resume_dict,
            resume_md=req.resumeMD,
            style=map_style(req.style),
        )
        try:
            await runner.run()
        except Exception:
            pass

    return make_sse_response(producer)
