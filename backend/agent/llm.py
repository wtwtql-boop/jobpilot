"""统一 LLM 客户端 —— OpenAI 兼容接口。

复用 job_rag 已有的环境变量：
- JOB_RAG_LLM_BASE_URL    ：兼容 OpenAI 协议的 base_url（如 DashScope / DeepSeek / Ollama）
- JOB_RAG_LLM_MODEL       ：模型名
- JOB_RAG_LLM_API_KEY     ：API key

未配置时 `is_available()` 返回 False，AgentRunner 会优雅降级到脚本模式。

提供两个核心方法：
- `chat(messages, **kwargs)`           ：一次性返回完整文本
- `stream(messages, **kwargs)`         ：异步迭代器，逐 token yield
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any, AsyncIterator

import httpx

log = logging.getLogger("jobpilot.agent.llm")


class LLMClient:
    """OpenAI 兼容的轻量客户端（只用 chat.completions 这一个端点）。

    没有显式调用 openai SDK，是因为：
    1) 我们只用 chat 一个接口，httpx 100 行搞定，避免版本耦合
    2) 同步 SDK 在 SSE 下需要 to_thread 套一层，反而麻烦
    3) 让模块依赖更轻
    """

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.base_url = (base_url or os.getenv("JOB_RAG_LLM_BASE_URL", "")).rstrip("/")
        self.api_key = api_key or os.getenv("JOB_RAG_LLM_API_KEY", "")
        self.model = model or os.getenv("JOB_RAG_LLM_MODEL", "")
        self.timeout = timeout

    # ------------------------------------------------------------------
    # 可用性
    # ------------------------------------------------------------------
    def is_available(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    def describe(self) -> dict[str, Any]:
        return {
            "available": self.is_available(),
            "base_url": self.base_url or None,
            "model": self.model or None,
        }

    # ------------------------------------------------------------------
    # 公共参数
    # ------------------------------------------------------------------
    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _payload(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.5,
        max_tokens: int | None = None,
        stream: bool = False,
        response_format: dict | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": stream,
        }
        if max_tokens:
            body["max_tokens"] = max_tokens
        if response_format:
            body["response_format"] = response_format
        return body

    # ------------------------------------------------------------------
    # 一次性请求
    # ------------------------------------------------------------------
    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.5,
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> str:
        """阻塞等到一次完整响应。"""
        if not self.is_available():
            raise RuntimeError("LLM 未配置（缺少 JOB_RAG_LLM_* 环境变量）")

        url = f"{self.base_url}/chat/completions"
        body = self._payload(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=False,
            response_format=response_format,
        )
        async with httpx.AsyncClient(timeout=self.timeout) as cli:
            resp = await cli.post(url, headers=self._headers(), json=body)
            resp.raise_for_status()
            data = resp.json()
        try:
            return data["choices"][0]["message"]["content"] or ""
        except Exception:
            log.warning("chat response shape unexpected: %s", json.dumps(data)[:300])
            return ""

    # ------------------------------------------------------------------
    # 流式请求（异步迭代 token）
    # ------------------------------------------------------------------
    async def stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.5,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        """逐增量 yield，调用方拼接得完整内容。"""
        if not self.is_available():
            raise RuntimeError("LLM 未配置（缺少 JOB_RAG_LLM_* 环境变量）")

        url = f"{self.base_url}/chat/completions"
        body = self._payload(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )

        async with httpx.AsyncClient(timeout=self.timeout) as cli:
            async with cli.stream(
                "POST", url, headers=self._headers(), json=body
            ) as resp:
                resp.raise_for_status()
                async for raw_line in resp.aiter_lines():
                    if not raw_line:
                        continue
                    line = raw_line.strip()
                    if not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        data = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue
                    try:
                        delta = data["choices"][0]["delta"].get("content") or ""
                    except (KeyError, IndexError):
                        delta = ""
                    if delta:
                        yield delta


# 模块级单例，惰性加载（首次调用 is_available 时读 env）
_default: LLMClient | None = None


def default_llm() -> LLMClient:
    global _default
    if _default is None:
        _default = LLMClient()
    return _default
