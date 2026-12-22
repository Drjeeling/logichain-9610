#!/bin/bash
# 智关 Agent 9610 · Linux 一键启动
cd "$(dirname "$0")" || exit 1

echo "============================================================"
echo "   智关 Agent 9610 · 跨境电商出口申报自动化系统"
echo "============================================================"
echo

if ! command -v python3 >/dev/null 2>&1; then
  echo "未找到 python3，请先安装 Python 3.10-3.12。"
  exit 1
fi

echo "[0/4] 已找到 $(python3 --version 2>&1)"

if [ ! -d .venv ]; then
  echo "[1/4] 首次运行，创建虚拟环境 .venv ..."
  python3 -m venv .venv || { echo "创建虚拟环境失败"; exit 1; }
else
  echo "[1/4] 虚拟环境已存在"
fi
# shellcheck disable=SC1091
source .venv/bin/activate

echo "[2/4] 检查依赖 ..."
if ! python -c "import fastapi,uvicorn,openai,openpyxl" >/dev/null 2>&1; then
  echo "      正在安装依赖（国内镜像，首次约 1-3 分钟）..."
  PIP_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple
  python -m pip install -q --upgrade pip -i "$PIP_INDEX" >/dev/null 2>&1
  python -m pip install -q -r requirements_local.txt -i "$PIP_INDEX" || \
    python -m pip install -q -r requirements_local.txt || {
      echo "依赖安装失败，请检查网络后重试"; exit 1; }
else
  echo "      依赖已就绪"
fi

echo "[3/4] 检查配置文件 ..."
[ -f .env ] || cp .env.example .env
echo "      配置文件 .env 已就绪"

echo "[4/4] 启动服务 ..."
echo
echo "浏览器打开： http://localhost:8000 （Ctrl+C 停止）"
echo

( sleep 2; command -v xdg-open >/dev/null 2>&1 && xdg-open "http://localhost:8000" >/dev/null 2>&1 ) &
python -m uvicorn web.api.server:app --host 127.0.0.1 --port 8000
