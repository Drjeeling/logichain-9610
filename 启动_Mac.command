#!/bin/bash
# 智关 Agent 9610 · macOS 一键启动
cd "$(dirname "$0")" || exit 1

echo "============================================================"
echo "   智关 Agent 9610 · 跨境电商出口申报自动化系统"
echo "============================================================"
echo

if ! command -v python3 >/dev/null 2>&1; then
  echo "未找到 python3。"
  echo "请先安装 Python 3.10-3.12：https://www.python.org/downloads/"
  echo "安装完成后再双击本文件。"
  read -r -p "按回车键退出..." _
  exit 1
fi

VER=$(python3 -c "import sys;print('%d.%d'%sys.version_info[:2])")
echo "[0/4] 已找到 Python $VER"

if [ ! -d .venv ]; then
  echo "[1/4] 首次运行，创建虚拟环境 .venv ..."
  python3 -m venv .venv || { echo "创建虚拟环境失败"; read -r -p "按回车退出..." _; exit 1; }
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
      echo "依赖安装失败，请检查网络后重试"; read -r -p "按回车退出..." _; exit 1; }
else
  echo "      依赖已就绪"
fi

echo "[3/4] 检查配置文件 ..."
[ -f .env ] || cp .env.example .env
echo "      配置文件 .env 已就绪"

echo "[4/4] 启动服务 ..."
echo
echo "------------------------------------------------------------"
echo "  浏览器将自动打开： http://localhost:8000"
echo "  关闭本窗口 或按 Ctrl+C 即可停止服务"
echo "------------------------------------------------------------"
echo

( sleep 2; open "http://localhost:8000" ) &
python -m uvicorn web.api.server:app --host 127.0.0.1 --port 8000
