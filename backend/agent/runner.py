"""AgentRunner —— 单轮规划版"思考-工具调用-观察"循环。

执行流程：
  1) 根据 scenario 渲染 system prompt（含工具目录 + 简历画像）
  2) LLM 流式输出 "thought + plan" JSON：
     - thought 字段实时 token 喷到前端（事件 type=thought / token）
     - plan 字段最终一次性解出
  3) 按 plan 顺序执行每个 tool：
     - tool_running 事件
     - 真实调用（也会产生 query/job/recommendation/token 等细粒度事件）
     - tool_ok 事件
     - 让 LLM 总结一句 → emit_thought（短）
  4) emit result + done

如果 LLM 不可用：
  - 走 fallback_plan（每个 scenario 自带一份默认 plan）
  - thought 用预置具体文案（不再是空泛的"加载简历 JSON"）
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Iterable

from .llm import LLMClient, default_llm
from .prompts import (
    OPTIMIZE_SYSTEM,
    PARSE_SYSTEM,
    RECOMMEND_SYSTEM,
    SEARCH_SYSTEM,
    SUMMARIZE_RESULT,
)
from .tools import TOOLS, tool_catalog
from .tracer import SSETracer

log = logging.getLogger("jobpilot.agent.runner")


# ---------------------------------------------------------------------------
# 场景配置
# ---------------------------------------------------------------------------
@dataclass
class AgentScenario:
    name: str  # search / recommend / optimize / parse
    stages: list[tuple[str, str]]  # [(stage_id, label), ...]
    tools: list[str]  # 候选工具列表
    fallback_plan: list[dict[str, Any]]  # LLM 不可用时的脚本计划
    fallback_thought_intro: str  # 开场具体文案
    fallback_summaries: dict[str, str]  # 每个工具完成后的具体总结文案模板


SCENARIOS: dict[str, AgentScenario] = {
    "search": AgentScenario(
        name="search",
        stages=[
            ("profile", "读取简历画像"),
            ("query", "生成检索 Query"),
            ("rerank", "调用搜索 + 排序"),
        ],
        tools=["search_jobs"],
        fallback_plan=[{"tool": "search_jobs", "args": {}}],
        fallback_thought_intro=(
            "我读到这位候选人的目标方向和期望城市。"
            "接下来我会基于他的核心技能拼出 5 组检索 Query，分别去搜，最后按匹配度排序。"
        ),
        fallback_summaries={
            "search_jobs": "已经拉到 {jobs_count} 个匹配岗位（去重后），"
            "其中部分岗位与候选人方向高度吻合，已按匹配度排序。",
        },
    ),
    "recommend": AgentScenario(
        name="recommend",
        stages=[
            ("crawl", "browser-use 抓取"),
            ("embed", "切片 & Embedding"),
            ("query", "向量检索 Top-K"),
            ("reason", "生成匹配理由"),
        ],
        tools=["crawl_and_index", "vector_query", "rerank", "explain_match"],
        fallback_plan=[
            {"tool": "crawl_and_index", "args": {}},
            {"tool": "vector_query", "args": {}},
            {"tool": "rerank", "args": {}},
            {"tool": "explain_match", "args": {}},
        ],
        fallback_thought_intro=(
            "做 RAG 推荐，我会先拉取 JD 候选页面写入向量库，"
            "然后用候选人简历做 Top-K 召回，最后用打分器算出命中点 / 差距并整理改进建议。"
        ),
        fallback_summaries={
            "crawl_and_index": "已抓取 {pages} 个 JD 页面写入索引（{failed} 个失败）。",
            "vector_query": "向量召回到 {hits} 条候选 JD。",
            "rerank": "完成重排，匹配分布：{scores}。",
            "explain_match": "已生成 {count} 条 Top 推荐及命中/差距/改进点。",
        },
    ),
    "optimize": AgentScenario(
        name="optimize",
        stages=[
            ("align", "对齐目标岗位"),
            ("rewrite", "生成优化版简历"),
        ],
        tools=["optimize_resume"],
        fallback_plan=[{"tool": "optimize_resume", "args": {}}],
        fallback_thought_intro=(
            "我会按 {style_label} 风格重写：突出量化指标、补强目标岗位关键词、"
            "把项目用 STAR 法重组，确保每个 bullet point 都有数据支撑。"
        ),
        fallback_summaries={
            "optimize_resume": "已输出 {chars} 字符的优化简历，"
            "共 {sections} 个章节，token 流式回放完毕。",
        },
    ),
    "parse": AgentScenario(
        name="parse",
        stages=[("parse", "解析简历结构")],
        tools=["parse_resume"],
        fallback_plan=[{"tool": "parse_resume", "args": {}}],
        fallback_thought_intro=(
            "我先识别简历的格式（markdown / 纯文本），然后逐段抽取教育、工作、项目、技能。"
        ),
        fallback_summaries={
            "parse_resume": "解析完成：识别到 {edu_count} 段教育、"
            "{work_count} 段工作、{project_count} 个项目。",
        },
    ),
}


# ---------------------------------------------------------------------------
# 简历画像摘要（喂给 LLM 减少 token）
# ---------------------------------------------------------------------------
def _resume_brief(resume_dict: dict[str, Any]) -> str:
    if not resume_dict:
        return "（无简历）"
    basic = resume_dict.get("basic") or {}
    expect = resume_dict.get("expect") or {}
    skills_obj = resume_dict.get("skills") or {}
    skills = []
    for bucket in ("core", "llm", "infra"):
        skills.extend(skills_obj.get(bucket) or [])
    parts = [
        f"姓名：{basic.get('name') or '未知'}",
        f"目标：{basic.get('target') or basic.get('role') or '未指定'}",
        f"经验：{basic.get('experience') or '未知'}",
        f"期望城市：{'、'.join(expect.get('city') or []) or '未指定'}",
        f"技能：{'、'.join(skills[:8]) or '未指定'}",
        f"工作经历数：{len(resume_dict.get('work') or [])}",
        f"项目数：{len(resume_dict.get('projects') or [])}",
    ]
    return " / ".join(parts)


# ---------------------------------------------------------------------------
# JSON 解析（容错）
# ---------------------------------------------------------------------------
def _extract_json(text: str) -> dict[str, Any] | None:
    """从 LLM 返回里抠出第一个完整 JSON 对象。"""
    text = text.strip()
    # 去除 ```json 围栏
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    # 直接尝试
    try:
        return json.loads(text)
    except Exception:
        pass
    # 找第一个 { ... } 平衡块
    depth = 0
    start = -1
    for i, ch in enumerate(text):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start >= 0:
                try:
                    return json.loads(text[start : i + 1])
                except Exception:
                    return None
    return None


# ---------------------------------------------------------------------------
# 核心 Runner
# ---------------------------------------------------------------------------
class AgentRunner:
    """单轮规划版 Agent。

    使用方式：
        runner = AgentRunner(scenario="search", resume_dict=..., tracer=tracer)
        await runner.run()
    """

    def __init__(
        self,
        scenario: str,
        tracer: SSETracer,
        *,
        resume_dict: dict[str, Any] | None = None,
        resume_text: str | None = None,
        resume_md: str | None = None,
        top_k: int = 3,
        style: str | None = None,
        llm: LLMClient | None = None,
    ):
        if scenario not in SCENARIOS:
            raise ValueError(f"未知场景：{scenario}")
        self.scenario = SCENARIOS[scenario]
        self.tracer = tracer
        self.llm = llm or default_llm()
        self.ctx: dict[str, Any] = {
            "resume_dict": resume_dict or {},
            "resume_text": resume_text or "",
            "resume_md": resume_md or "",
            "top_k": top_k,
            "style": style,
            "emit": tracer.to_emit_dict(),
        }

    # ------------------------------------------------------------------
    # 主入口
    # ------------------------------------------------------------------
    async def run(self) -> dict[str, Any]:
        try:
            # === Phase 1: 规划 ===
            plan, thought_text = await self._plan()

            # === Phase 2: 执行 plan ===
            await self._execute_plan(plan)

            # === Phase 3: 收尾 result ===
            result = self._final_result()
            await self.tracer.result(result)
            await self.tracer.done()
            return result
        except Exception as e:  # noqa: BLE001
            log.exception("agent run failed")
            await self.tracer.error(f"{type(e).__name__}: {e}")
            await self.tracer.done()
            raise

    # ------------------------------------------------------------------
    # 规划：流式生成 thought + plan
    # ------------------------------------------------------------------
    async def _plan(self) -> tuple[list[dict[str, Any]], str]:
        # 渲染 system prompt
        system = self._render_system_prompt()

        # 标记第一阶段
        first_stage = self.scenario.stages[0]
        await self.tracer.stage(first_stage[0], first_stage[1], "running")

        if not self.llm.is_available():
            # 脚本降级
            thought = self._fallback_intro_text()
            await self.tracer.thought(thought)
            await self.tracer.stage(first_stage[0], first_stage[1], "done")
            return list(self.scenario.fallback_plan), thought

        # LLM 流式生成
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": "请输出 JSON 规划。"},
        ]

        full = ""
        # LLM 流式生成 thought 时，按 ~12 字累计 emit 一次 thought 事件，
        # 不占用 token 事件（token 事件留给 optimize 的真正输出切片）。
        thought_done = False
        thought_buf = ""
        last_emit_len = 0
        try:
            async for delta in self.llm.stream(messages, temperature=0.4):
                full += delta
                if not thought_done:
                    text, _, thought_done, new_buf = _extract_thought_delta(
                        full, False, thought_done, thought_buf
                    )
                    thought_buf = new_buf
                    # 每累积 ~12 字符或思考结束时 emit 一次
                    if thought_buf and (
                        len(thought_buf) - last_emit_len >= 12 or thought_done
                    ):
                        await self.tracer.thought(thought_buf)
                        last_emit_len = len(thought_buf)
        except Exception as e:  # noqa: BLE001
            log.warning("LLM stream failed, fallback: %s", e)
            thought = self._fallback_intro_text()
            await self.tracer.thought(thought)
            await self.tracer.stage(first_stage[0], first_stage[1], "done")
            return list(self.scenario.fallback_plan), thought

        # 解析最终 JSON
        data = _extract_json(full) or {}
        plan = data.get("plan") or []
        thought_text = data.get("thought") or thought_buf or self._fallback_intro_text()

        # 思考阶段结束：再发一次完整的 thought（前端按"最后一次"为准也行）
        if thought_text and thought_text != thought_buf:
            await self.tracer.thought(thought_text)
        await self.tracer.stage(first_stage[0], first_stage[1], "done")

        # 校验 plan：丢弃未注册工具，空时回退
        valid_plan = [
            step
            for step in plan
            if isinstance(step, dict) and step.get("tool") in TOOLS
            and step["tool"] in self.scenario.tools
        ]
        if not valid_plan:
            log.info("LLM 给的 plan 无效，使用 fallback")
            valid_plan = list(self.scenario.fallback_plan)

        return valid_plan, thought_text

    # ------------------------------------------------------------------
    # 执行：按 plan 顺序跑工具
    # ------------------------------------------------------------------
    async def _execute_plan(self, plan: list[dict[str, Any]]) -> None:
        # 把 plan 中每步对应的"虚拟 stage"用 scenario.stages[1:] 兜底（首个 stage 已在 _plan 中处理）
        remaining_stages = list(self.scenario.stages[1:])

        for idx, step in enumerate(plan):
            tool_name = step["tool"]
            args = step.get("args") or {}
            tool = TOOLS[tool_name]

            # 对应的 stage（可能比 plan 步数少，按顺序对齐）
            stage_id, stage_label = (
                remaining_stages.pop(0) if remaining_stages else ("step", tool_name)
            )
            await self.tracer.stage(stage_id, stage_label, "running")
            await self.tracer.tool_running(tool_name, args)

            try:
                result = await tool.fn(args, self.ctx)
                await self.tracer.tool_ok(tool_name, args, result)

                # 让 LLM/fallback 写一句总结
                summary = await self._summarize(tool_name, result)
                if summary:
                    await self.tracer.thought(summary)
            except Exception as e:  # noqa: BLE001
                log.exception("tool %s failed", tool_name)
                await self.tracer.tool_error(tool_name, args, f"{type(e).__name__}: {e}")
                await self.tracer.stage(stage_id, stage_label, "error")
                raise

            await self.tracer.stage(stage_id, stage_label, "done")

    # ------------------------------------------------------------------
    # 工具结果总结：LLM 优先，否则用 fallback 模板
    # ------------------------------------------------------------------
    async def _summarize(self, tool_name: str, result: dict[str, Any]) -> str:
        # 模板 fallback
        template = self.scenario.fallback_summaries.get(tool_name) or ""
        try:
            fallback_text = template.format(**result) if template else ""
        except Exception:
            fallback_text = template

        # 没配 LLM 直接用模板
        if not self.llm.is_available():
            return fallback_text

        # 否则让 LLM 写一句更具体的
        try:
            brief = json.dumps(result, ensure_ascii=False)[:400]
            text = await self.llm.chat(
                [
                    {"role": "system", "content": "你是 JobPilot 助理，用中文 1-2 句话总结工具结果，要具体不要客套。"},
                    {
                        "role": "user",
                        "content": SUMMARIZE_RESULT.format(
                            tool_name=tool_name, result_brief=brief
                        ),
                    },
                ],
                temperature=0.3,
            )
            return (text or "").strip() or fallback_text
        except Exception as e:  # noqa: BLE001
            log.warning("summarize via LLM failed, fallback: %s", e)
            return fallback_text

    # ------------------------------------------------------------------
    # 系统 prompt 渲染
    # ------------------------------------------------------------------
    def _render_system_prompt(self) -> str:
        catalog = tool_catalog(self.scenario.tools)
        resume_brief = _resume_brief(self.ctx.get("resume_dict") or {})
        resume_text = self.ctx.get("resume_text") or ""

        if self.scenario.name == "search":
            return SEARCH_SYSTEM.format(
                tool_catalog=catalog, resume_brief=resume_brief
            )
        if self.scenario.name == "recommend":
            return RECOMMEND_SYSTEM.format(
                tool_catalog=catalog,
                resume_brief=resume_brief,
                top_k=self.ctx.get("top_k") or 3,
            )
        if self.scenario.name == "optimize":
            return OPTIMIZE_SYSTEM.format(
                tool_catalog=catalog,
                resume_brief=resume_brief,
                style_label=self.ctx.get("style") or "big_tech",
            )
        if self.scenario.name == "parse":
            return PARSE_SYSTEM.format(
                tool_catalog=catalog, resume_excerpt=resume_text[:800]
            )
        return ""

    # ------------------------------------------------------------------
    # fallback 文案
    # ------------------------------------------------------------------
    def _fallback_intro_text(self) -> str:
        intro = self.scenario.fallback_thought_intro
        try:
            return intro.format(style_label=self.ctx.get("style") or "big_tech")
        except Exception:
            return intro

    # ------------------------------------------------------------------
    # 最终 result 字段（与原 router 对齐）
    # ------------------------------------------------------------------
    def _final_result(self) -> dict[str, Any]:
        s = self.scenario.name
        if s == "search":
            return {
                "total": len(self.ctx.get("jobs") or []),
                "queries": self.ctx.get("queries") or [],
            }
        if s == "recommend":
            return {
                "total": len(self.ctx.get("recommendations") or []),
                "topK": self.ctx.get("top_k") or 3,
            }
        if s == "optimize":
            return {
                "style": self.ctx.get("style") or "big_tech",
                "optimizedMD": self.ctx.get("optimized_md") or "",
            }
        if s == "parse":
            return {
                "resumeMDLen": len(self.ctx.get("resume_md") or ""),
            }
        return {}


# ---------------------------------------------------------------------------
# Streaming JSON 解析：从 LLM 增量输出里抠 thought 字段
# ---------------------------------------------------------------------------
def _extract_thought_delta(
    full: str, in_thought: bool, thought_done: bool, buf: str
) -> tuple[str, bool, bool, str]:
    """从累计 LLM 输出 `full` 中增量取出 `thought` 字符串内容。

    返回 (本次新增 token, in_thought 状态, thought_done 状态, 已累积 buf)。

    实现策略：每次重新扫描 full，找到 "thought":" 后到下一个未转义 " 为止的内容，
    与上次 buf 比较，只 yield 增量。简单粗暴但鲁棒。
    """
    if thought_done:
        return "", in_thought, thought_done, buf

    # 找 thought 字段起点："thought"
    key = '"thought"'
    start_idx = full.find(key)
    if start_idx < 0:
        return "", in_thought, False, buf

    # 跳过 "thought" 这串
    cursor = start_idx + len(key)
    # 跳过空白和冒号
    while cursor < len(full) and full[cursor] in (" ", "\t", "\r", "\n", ":"):
        cursor += 1
    # 此时应该指向值起始的 "
    if cursor >= len(full) or full[cursor] != '"':
        return "", in_thought, False, buf
    value_start = cursor + 1

    # 从 value_start 开始扫描，直到遇到非转义的 "
    i = value_start
    while i < len(full):
        ch = full[i]
        if ch == "\\":
            i += 2
            continue
        if ch == '"':
            # thought 完整结束
            content = full[value_start:i]
            content = _decode_json_string(content)
            new_part = content[len(buf) :]
            return new_part, True, True, content
        i += 1

    # 未结束，本次累积部分
    content = full[value_start:i]
    content = _decode_json_string(content)
    new_part = content[len(buf) :]
    return new_part, True, False, content


def _decode_json_string(s: str) -> str:
    """简单解码 JSON 字符串里的转义。容错版。"""
    try:
        return json.loads('"' + s + '"')
    except Exception:
        return (
            s.replace("\\n", "\n")
            .replace("\\t", "\t")
            .replace('\\"', '"')
            .replace("\\\\", "\\")
        )
