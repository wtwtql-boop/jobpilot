"""JobPilot Agent 编排层。

四个 SSE 接口（search / recommend / optimize / parse）共用一套
"思考-工具调用-观察"循环（单轮规划版）。

入口：`from backend.agent.runner import AgentRunner`
"""
from .runner import AgentRunner, AgentScenario  # noqa: F401
