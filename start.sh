#!/usr/bin/env bash
# JobPilot · macOS / Linux 一键启动脚本
#
# 该脚本会：
#   1) 创建 / 复用 backend/.venv 虚拟环境
#   2) pip install -r backend/requirements.txt（首次）
#   3) 后台启动 uvicorn (http://localhost:8000) → 提供 /api/v1/*
#   4) 前台启动 python -m http.server 5173 → 提供 frontend 静态资源
#   5) 自动打开浏览器：http://localhost:5173/index.html?mock=0&api=http://localhost:8000/api/v1
#
# Ctrl-C 会同时终止前后端进程。

set -e

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$REPO_DIR/backend"
FRONTEND_DIR="$REPO_DIR/frontend"
VENV_DIR="$BACKEND_DIR/.venv"
BACKEND_PORT="${JOBPILOT_PORT:-8000}"
FRONTEND_PORT="${JOBPILOT_FRONTEND_PORT:-5173}"
PY="${PYTHON:-python3}"

echo "[JobPilot] 仓库目录: $REPO_DIR"

# 1) venv
if [ ! -d "$VENV_DIR" ]; then
  echo "[JobPilot] 首次启动：创建虚拟环境 $VENV_DIR"
  "$PY" -m venv "$VENV_DIR"
fi
# shellcheck disable=SC1090
source "$VENV_DIR/bin/activate"

# 2) deps
if [ ! -f "$VENV_DIR/.deps_installed" ] || [ "$BACKEND_DIR/requirements.txt" -nt "$VENV_DIR/.deps_installed" ]; then
  echo "[JobPilot] 安装/升级依赖..."
  pip install --upgrade pip >/dev/null
  pip install -r "$BACKEND_DIR/requirements.txt"
  touch "$VENV_DIR/.deps_installed"
fi

# 3) 启动 uvicorn（后台）
echo "[JobPilot] 启动后端 :$BACKEND_PORT ..."
(
  cd "$BACKEND_DIR"
  uvicorn main:app --host 0.0.0.0 --port "$BACKEND_PORT" --reload
) &
BACKEND_PID=$!

cleanup() {
  echo ""
  echo "[JobPilot] 关闭进程..."
  kill "$BACKEND_PID" 2>/dev/null || true
  kill "$FRONTEND_PID" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

# 等待后端起来
sleep 1

# 4) 启动前端静态服务器（后台）
echo "[JobPilot] 启动前端 :$FRONTEND_PORT ..."
(
  cd "$FRONTEND_DIR"
  "$PY" -m http.server "$FRONTEND_PORT" --bind 127.0.0.1
) &
FRONTEND_PID=$!

sleep 1

URL="http://localhost:$FRONTEND_PORT/index.html?mock=0&api=http://localhost:$BACKEND_PORT/api/v1"
echo ""
echo "================================================================"
echo "[JobPilot] 已启动："
echo "  Backend  : http://localhost:$BACKEND_PORT  (docs: /docs)"
echo "  Frontend : http://localhost:$FRONTEND_PORT/index.html"
echo "  Demo URL : $URL"
echo "================================================================"
echo ""

# 5) 自动开浏览器
if command -v open >/dev/null 2>&1; then
  open "$URL" || true
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "$URL" || true
fi

echo "Ctrl-C 退出。"
wait $BACKEND_PID $FRONTEND_PID
