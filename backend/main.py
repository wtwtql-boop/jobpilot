"""JobPilot Backend 入口。

启动方式（开发）：
    cd Project_merged/backend
    uvicorn main:app --reload --host 0.0.0.0 --port 8000

或通过仓库根目录的 start.sh / start.bat 一键启动。

设计要点：
1. 三个真实业务模块原样放在 backend/modules/ 下，启动时把该目录注入
   sys.path，编排层用 `from resume_parse import ...` 等导入即可。
2. 全局 CORS 全开，方便 file:// 直开前端 / 本地静态服务器联调。
3. 所有路由统一挂在 /api/v1 前缀下，与前端 config.js 默认 baseUrl 对齐。
"""
from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

# ---------------------------------------------------------------------------
# 把 backend/modules/ 注入 sys.path，确保 `from resume_parse import ...` 可用
# ---------------------------------------------------------------------------
_BACKEND_DIR = Path(__file__).resolve().parent
_MODULES_DIR = _BACKEND_DIR / "modules"
if str(_MODULES_DIR) not in sys.path:
    sys.path.insert(0, str(_MODULES_DIR))
# 让 `from backend.xxx import ...` 也可用（uvicorn 在 backend/ 目录运行时）
_REPO_ROOT = _BACKEND_DIR.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

# 加载 .env（必须在 settings 初始化之前；config.py 已声明 env_file）
try:
    from dotenv import load_dotenv

    load_dotenv(_BACKEND_DIR / ".env")
except ImportError:
    pass

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.config import settings
from backend.routers import optimize, rag, search, upload


# ---------------------------------------------------------------------------
# 日志
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
log = logging.getLogger("jobpilot")


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    log.info("JobPilot backend starting · modules=%s", _MODULES_DIR)
    # 这里可以做 job_rag 索引预热等启动任务（暂时按需）
    yield
    log.info("JobPilot backend shutting down")


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="JobPilot Backend",
    version="1.0.0",
    description="编排层：把 resume_parse / job_rag / resume_optimizer 串成 6 REST + 3 SSE 接口。",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list or ["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 全局异常兜底
@app.exception_handler(Exception)
async def _unhandled(request, exc):  # noqa: ARG001
    log.exception("unhandled error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"message": "服务端异常", "detail": f"{type(exc).__name__}: {exc}"},
    )


# 注册业务路由（统一前缀 /api/v1，对齐前端 config.js）
PREFIX = "/api/v1"
app.include_router(upload.router, prefix=PREFIX, tags=["upload"])
app.include_router(search.router, prefix=PREFIX, tags=["search"])
app.include_router(rag.router, prefix=PREFIX, tags=["rag"])
app.include_router(optimize.router, prefix=PREFIX, tags=["optimize"])


@app.get("/")
async def root():
    return {
        "name": "JobPilot Backend",
        "version": app.version,
        "docs": "/docs",
        "api_prefix": PREFIX,
    }


@app.get("/healthz")
async def healthz():
    return {"ok": True}
