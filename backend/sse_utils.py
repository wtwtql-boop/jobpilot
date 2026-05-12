"""SSE 事件统一出口。

设计要点：
- 路由内部用 `asyncio.Queue` 缓冲事件，业务侧通过 emit_xxx 投递事件，
  生成器侧从队列里读出来再格式化成 SSE 文本块。
- 这样我们既能在调用同步阻塞的真实模块函数（asyncio.to_thread）时正常 emit，
  又不会被业务逻辑阻塞 SSE 心跳。
- 事件类型对齐前端 assets/api.js 的 dispatchSSE：stage / thought / tool /
  query / job / token / recommendation / result / error / done。
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, AsyncIterator, Awaitable, Callable

from sse_starlette.sse import EventSourceResponse


log = logging.getLogger("jobpilot.sse")


# ---------------------------------------------------------------------------
# 事件投递
# ---------------------------------------------------------------------------


async def _put(queue: asyncio.Queue, event: str, data: dict[str, Any]) -> None:
    payload = json.dumps(data, ensure_ascii=False)
    log.debug("emit event=%s len=%d", event, len(payload))
    await queue.put({"event": event, "data": payload})


async def emit_stage(
    q: asyncio.Queue, stage: str, label: str, status: str = "running"
) -> None:
    await _put(q, "stage", {"stage": stage, "label": label, "status": status})


async def emit_thought(q: asyncio.Queue, text: str) -> None:
    await _put(q, "thought", {"text": text})


async def emit_tool(
    q: asyncio.Queue,
    name: str,
    params: dict[str, Any] | None = None,
    status: str = "running",
    result: dict[str, Any] | None = None,
) -> None:
    payload: dict[str, Any] = {"name": name, "params": params or {}, "status": status}
    if result is not None:
        payload["result"] = result
    await _put(q, "tool", payload)


async def emit_query(q: asyncio.Queue, queries: list[str]) -> None:
    await _put(q, "query", {"queries": queries})


async def emit_job(q: asyncio.Queue, job: dict[str, Any]) -> None:
    await _put(q, "job", job)


async def emit_token(q: asyncio.Queue, delta: str) -> None:
    await _put(q, "token", {"delta": delta})


async def emit_recommendation(q: asyncio.Queue, item: dict[str, Any]) -> None:
    await _put(q, "recommendation", item)


async def emit_result(q: asyncio.Queue, data: dict[str, Any]) -> None:
    await _put(q, "result", data)


async def emit_error(
    q: asyncio.Queue, message: str, code: str | None = None
) -> None:
    payload: dict[str, Any] = {"message": message}
    if code:
        payload["code"] = code
    await _put(q, "error", payload)


async def emit_done(q: asyncio.Queue) -> None:
    await _put(q, "done", {})


# ---------------------------------------------------------------------------
# 事件流装配
# ---------------------------------------------------------------------------


_END = object()  # 内部哨兵，标记业务端已结束


async def _drain(queue: asyncio.Queue) -> AsyncIterator[dict[str, Any]]:
    """从队列拉事件，直到收到哨兵。"""
    while True:
        item = await queue.get()
        if item is _END:
            return
        yield item


def make_sse_response(
    producer: Callable[[asyncio.Queue], Awaitable[None]],
) -> EventSourceResponse:
    """把一个 async producer(queue) 包装成 SSE 响应。

    producer 必须确保最后调用 emit_done(queue)；外层会自动追加哨兵关流。
    """
    queue: asyncio.Queue = asyncio.Queue()

    async def runner() -> None:
        try:
            await producer(queue)
        except Exception as exc:  # noqa: BLE001
            log.exception("SSE producer crashed: %s", exc)
            try:
                await emit_error(queue, f"服务端异常：{exc}", code="internal")
                await emit_done(queue)
            except Exception:  # noqa: BLE001
                pass
        finally:
            await queue.put(_END)

    async def event_iter() -> AsyncIterator[dict[str, Any]]:
        task = asyncio.create_task(runner())
        try:
            async for ev in _drain(queue):
                yield ev
        finally:
            if not task.done():
                task.cancel()

    return EventSourceResponse(event_iter())
