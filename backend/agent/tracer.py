"""把 Runner 的执行事件桥接到 sse_utils 的 emit_xxx。

Runner 不直接依赖 sse_utils（保持解耦，方便单元测试 / CLI 调试），
而是接受一个 Tracer 对象。Tracer 的方法都是 async，并把事件转成 SSE。
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from backend.sse_utils import (
    emit_done,
    emit_error,
    emit_job,
    emit_query,
    emit_recommendation,
    emit_result,
    emit_stage,
    emit_thought,
    emit_token,
    emit_tool,
)

log = logging.getLogger("jobpilot.agent.tracer")


class SSETracer:
    """把 AgentRunner 的事件转成 SSE 事件流。"""

    def __init__(self, queue: asyncio.Queue):
        self.q = queue

    # ---- 阶段 ----
    async def stage(self, stage_id: str, label: str, status: str = "running") -> None:
        await emit_stage(self.q, stage_id, label, status)

    # ---- 思考 ----
    async def thought(self, text: str) -> None:
        await emit_thought(self.q, text)

    # ---- 工具调用 ----
    async def tool_running(self, name: str, params: dict[str, Any]) -> None:
        await emit_tool(self.q, name=name, params=params, status="running")

    async def tool_ok(
        self, name: str, params: dict[str, Any], result: dict[str, Any]
    ) -> None:
        await emit_tool(
            self.q, name=name, params=params, status="ok", result=result
        )

    async def tool_error(
        self, name: str, params: dict[str, Any], err: str
    ) -> None:
        await emit_tool(
            self.q,
            name=name,
            params=params,
            status="error",
            result={"error": err},
        )

    # ---- 结果细粒度 ----
    async def query(self, queries: list[str]) -> None:
        await emit_query(self.q, queries)

    async def job(self, card: dict[str, Any]) -> None:
        await emit_job(self.q, card)

    async def recommendation(self, item: dict[str, Any]) -> None:
        await emit_recommendation(self.q, item)

    async def token(self, delta: str) -> None:
        await emit_token(self.q, delta)

    # ---- 收尾 ----
    async def result(self, payload: dict[str, Any]) -> None:
        await emit_result(self.q, payload)

    async def error(self, message: str, code: str | None = None) -> None:
        await emit_error(self.q, message, code=code)

    async def done(self) -> None:
        await emit_done(self.q)

    # 给 tools 用的 emit 字典（只暴露 query / job / token / recommendation 这种"流式细粒度"事件）
    def to_emit_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "job": self.job,
            "token": self.token,
            "recommendation": self.recommendation,
        }
