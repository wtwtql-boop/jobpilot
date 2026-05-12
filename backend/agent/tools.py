"""把三模块的真实函数包装成 Agent 工具。

设计要点：
- 每个 Tool 是一个 (name, schema, async fn) 三元组
- fn 签名统一为 `async def(args: dict, ctx: dict) -> dict`
  - args  ：LLM 给的参数
  - ctx   ：Runner 内部上下文（含 resume_dict / resume_md / top_k / style 等）
  - return：结构化 dict（会序列化进 SSE 的 tool 事件 result 字段）
- 有些工具会"边跑边发事件"（如 search 要逐条 emit job），这种情况通过
  ctx['emit'] 字典里的回调来调用，不污染返回值。
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

log = logging.getLogger("jobpilot.agent.tools")


# ---------------------------------------------------------------------------
# Tool 抽象
# ---------------------------------------------------------------------------
@dataclass
class Tool:
    name: str
    description: str
    args_schema: dict[str, Any]
    fn: Callable[[dict, dict], Awaitable[dict]]

    def to_catalog_entry(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "args_schema": self.args_schema,
        }


# ---------------------------------------------------------------------------
# 工具实现
# ---------------------------------------------------------------------------
async def _t_parse_resume(args: dict, ctx: dict) -> dict:
    """解析原始简历文本 → resume_parse.ResumeJSON。"""
    from resume_parse import parse_resume_text

    text = args.get("text") or ctx.get("resume_text") or ""
    if not text:
        return {"ok": False, "error": "empty resume text"}

    rj, md = await asyncio.to_thread(parse_resume_text, text)
    ctx["resume_obj"] = rj
    ctx["resume_md"] = md
    return {
        "ok": True,
        "resume_md_len": len(md),
        "edu_count": len(rj.education),
        "work_count": len(rj.work),
        "project_count": len(rj.projects),
        "core_skills": rj.skills.core[:5] if rj.skills else [],
    }


async def _t_search_jobs(args: dict, ctx: dict) -> dict:
    """生成 query → 调 search_jobs。每个 query / job 通过 ctx['emit'] 实时推。"""
    from resume_parse import generate_search_queries, search_jobs as _search

    from backend.adapters.job import jobitem_to_jobcard
    from backend.adapters.resume import frontend_to_resume_parse

    resume_dict = ctx["resume_dict"]
    resume_obj = frontend_to_resume_parse(resume_dict)

    queries = await asyncio.to_thread(generate_search_queries, resume_obj)
    emit = ctx.get("emit") or {}
    for q in queries:
        if "query" in emit:
            await emit["query"]([q])

    jobs = await _search(resume_obj, queries=queries)
    cards = [jobitem_to_jobcard(j) for j in jobs]

    # 启发式补齐字段（match_score / tags）—— 见 adapters/job.py 的同名补丁
    from backend.adapters.job import enrich_jobcard

    cards = [enrich_jobcard(c, resume_dict, queries) for c in cards]

    if "job" in emit:
        for c in cards:
            await emit["job"](c)
            await asyncio.sleep(0.02)

    ctx["queries"] = queries
    ctx["jobs"] = cards
    return {
        "queries_count": len(queries),
        "jobs_count": len(cards),
        "queries_preview": queries[:5],
    }


async def _t_crawl_and_index(args: dict, ctx: dict) -> dict:
    """browser-use 抓取 → 抽取 → 入向量索引。

    args.urls 为空时自动用 job_rag examples/sample_candidate_urls.json 兜底。
    """
    import json as _json
    from job_rag.api.routes import crawl_jobs as crawl_api  # type: ignore
    from job_rag.config import EXAMPLES_DIR  # type: ignore
    from job_rag.indexing.vector_store import index_jobs  # type: ignore
    from job_rag.schemas import JobPosting  # type: ignore

    urls: list[str] = list(args.get("urls") or [])
    if not urls:
        sample = EXAMPLES_DIR / "sample_candidate_urls.json"
        if sample.exists():
            urls = [
                it.get("url")
                for it in _json.loads(sample.read_text(encoding="utf-8")).get(
                    "candidate_urls", []
                )
                if it.get("url")
            ]

    if not urls:
        return {"ok": False, "pages": 0, "reason": "no urls"}

    payload = {"candidate_urls": [{"url": u} for u in urls]}
    result = await crawl_api(payload)
    jobs = result.get("jobs") or []
    failed = result.get("failed_urls") or []
    if jobs:
        await asyncio.to_thread(
            index_jobs, [JobPosting.from_dict(j) for j in jobs]
        )
    ctx["crawled_pages"] = len(jobs)
    ctx["crawled_failed"] = len(failed)
    return {
        "pages": len(jobs),
        "failed": len(failed),
        "first_titles": [j.get("title") for j in jobs[:3]],
    }


async def _t_vector_query(args: dict, ctx: dict) -> dict:
    """向量召回 Top-K。"""
    from job_rag.matching.retriever import retrieve_jobs  # type: ignore

    from backend.adapters.job import frontend_to_resume_profile

    profile = frontend_to_resume_profile(ctx["resume_dict"])
    top_k = int(args.get("top_k") or ctx.get("top_k") or 3)
    retrieved = await asyncio.to_thread(retrieve_jobs, profile, top_k)
    ctx["retrieved"] = retrieved
    ctx["profile"] = profile
    return {
        "hits": len(retrieved),
        "top_k": top_k,
        "first_titles": [r.get("title") for r in retrieved[:3]] if retrieved else [],
    }


async def _t_rerank(args: dict, ctx: dict) -> dict:
    """重排 + 兜底字段。"""
    from job_rag.matching.scorer import rank_jobs  # type: ignore

    profile = ctx.get("profile")
    retrieved = ctx.get("retrieved") or []
    ranked = await asyncio.to_thread(rank_jobs, profile, retrieved)
    ranked_dicts = [m.to_dict() for m in ranked][: int(ctx.get("top_k") or 3)]
    ctx["ranked"] = ranked_dicts
    return {
        "count": len(ranked_dicts),
        "scores": [round(r.get("match_score") or 0, 1) for r in ranked_dicts],
    }


async def _t_explain_match(args: dict, ctx: dict) -> dict:
    """对 ranked 做 hits/gaps/tip 兜底补丁，并通过 emit['recommendation'] 推到前端。"""
    from backend.adapters.job import enrich_ragitem, matchresult_to_ragitem

    ranked = ctx.get("ranked") or []
    items: list[dict] = []
    emit = ctx.get("emit") or {}
    for m in ranked:
        item = matchresult_to_ragitem(m)
        item = enrich_ragitem(item, ctx["resume_dict"], m)
        items.append(item)
        if "recommendation" in emit:
            await emit["recommendation"](item)
            await asyncio.sleep(0.04)
    ctx["recommendations"] = items
    return {"count": len(items)}


async def _t_optimize_resume(args: dict, ctx: dict) -> dict:
    """调 resume_optimizer 真实函数，并把结果按 token 切片通过 emit['token'] 流出。"""
    from resume_optimizer import OptimizeRequest, ResumeOptimizerAPI

    from backend.adapters.job import synthesize_job_requirement
    from backend.adapters.resume import (
        frontend_to_optimizer_data,
        map_style,
        optimized_resume_to_markdown,
    )

    style = map_style(args.get("style") or ctx.get("style"))
    resume_dict = ctx["resume_dict"]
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

    md = optimized_resume_to_markdown(response.optimized_resume)
    ctx["optimized_md"] = md
    ctx["style"] = style

    # 模拟 token 流（resume_optimizer 不是 LLM 流，所以这里切片喷给前端）
    emit = ctx.get("emit") or {}
    if "token" in emit:
        import re as _re
        for chunk in _re.findall(r"[\s\S]{1,12}", md) or [md]:
            await emit["token"](chunk)
            await asyncio.sleep(0.01)

    return {
        "style": style,
        "chars": len(md),
        "sections": md.count("##"),
    }


# ---------------------------------------------------------------------------
# 工具注册表
# ---------------------------------------------------------------------------
TOOLS: dict[str, Tool] = {
    "parse_resume": Tool(
        name="parse_resume",
        description="把简历原文文本解析为结构化 JSON。",
        args_schema={"text": "string (optional, fallback to ctx.resume_text)"},
        fn=_t_parse_resume,
    ),
    "search_jobs": Tool(
        name="search_jobs",
        description="基于简历画像生成 5 组检索 Query 并联网搜索岗位。",
        args_schema={},
        fn=_t_search_jobs,
    ),
    "crawl_and_index": Tool(
        name="crawl_and_index",
        description="用 browser-use 抓取 JD 页面 → 抽取结构化 JD → 写入向量索引。",
        args_schema={"urls": "string[] (optional, fallback to local fixtures)"},
        fn=_t_crawl_and_index,
    ),
    "vector_query": Tool(
        name="vector_query",
        description="基于候选人画像在向量库里召回 Top-K JD。",
        args_schema={"top_k": "int (optional)"},
        fn=_t_vector_query,
    ),
    "rerank": Tool(
        name="rerank",
        description="对召回结果做重排打分（计算 match_score / 命中技能 / 差距）。",
        args_schema={},
        fn=_t_rerank,
    ),
    "explain_match": Tool(
        name="explain_match",
        description="把重排结果整理成 hits/gaps/tip 三元组，逐条吐到前端推荐位。",
        args_schema={},
        fn=_t_explain_match,
    ),
    "optimize_resume": Tool(
        name="optimize_resume",
        description="按指定风格(big_tech/research/product/algorithm/backend)生成优化版简历 markdown。",
        args_schema={
            "style": "string (big_tech|research|product|algorithm|backend)"
        },
        fn=_t_optimize_resume,
    ),
}


def tool_catalog(names: list[str]) -> str:
    """把指定工具列成给 LLM 的目录字符串。"""
    lines: list[str] = []
    for n in names:
        t = TOOLS.get(n)
        if not t:
            continue
        lines.append(f"- {t.name}({t.args_schema}) — {t.description}")
    return "\n".join(lines)
