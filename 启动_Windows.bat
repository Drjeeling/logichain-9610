@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 智关 Agent 9610 - 一键启动

echo ============================================================
echo    智关 Agent 9610  ·  跨境电商出口申报自动化系统
echo ============================================================
echo.

set PYEXE=

echo [0/4] 检测 Python 环境（需要 3.10 - 3.12）...
py -3 -c "import sys; sys.exit(0 if (3,10)<=sys.version_info<(3,13) else 1)" >nul 2>nul
if not errorlevel 1 set PYEXE=py -3
if not "%PYEXE%"=="" goto found

python -c "import sys; sys.exit(0 if (3,10)<=sys.version_info<(3,13) else 1)" >nul 2>nul
if not errorlevel 1 set PYEXE=python
if not "%PYEXE%"=="" goto found

echo       未找到 Python 3.10 - 3.12，尝试用 winget 自动安装 ...
where winget >nul 2>nul
if errorlevel 1 goto manual
winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
echo.
echo       安装完成，请关闭本窗口后重新双击本文件。
pause
exit /b 0

:manual
echo.
echo ------------------------------------------------------------
echo  需要手动安装 Python 3.12：
echo   1. 打开 https://www.python.org/downloads/
echo   2. 下载 Windows 安装包（64-bit）
echo   3. 安装时务必勾选 "Add python.exe to PATH"
echo   4. 装好后重新双击本文件
echo ------------------------------------------------------------
pause
exit /b 1

:found
for /f "tokens=2" %%v in ('%PYEXE% --version 2^>^&1') do echo       已找到 Python %%v

if not exist .venv (
  echo.
  echo [1/4] 首次运行，创建虚拟环境 .venv ...
  %PYEXE% -m venv .venv
  if errorlevel 1 (
    echo       创建虚拟环境失败，请确认 Python 安装完整
    pause
    exit /b 1
  )
) else (
  echo.
  echo [1/4] 虚拟环境已存在
)
call .venv\Scripts\activate.bat

echo [2/4] 检查依赖 ...
python -c "import fastapi,uvicorn,openai,openpyxl" >nul 2>nul
if not errorlevel 1 goto deps_ok
echo       正在安装依赖（使用国内镜像，首次约 1-3 分钟）...
set PIP_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple
pip install -q --upgrade pip -i %PIP_INDEX% >nul 2>nul
pip install -q -r requirements_local.txt -i %PIP_INDEX%
if errorlevel 1 (
  echo       镜像安装失败，改用官方源重试 ...
  pip install -q -r requirements_local.txt
)
if errorlevel 1 (
  echo       依赖安装失败，请检查网络后重试
  pause
  exit /b 1
)
goto deps_done

:deps_ok
echo       依赖已就绪

:deps_done
echo [3/4] 检查配置文件 ...
if not exist .env (
  copy .env.example .env >nul
  echo       已生成 .env，按需填写 DEEPSEEK_API_KEY
) else (
  echo       配置文件 .env 已就绪（已内置演示用 API Key）
)

echo [4/4] 启动服务 ...
echo.
echo ------------------------------------------------------------
echo   浏览器将自动打开： http://localhost:8000
echo   如果没有自动打开，请手动复制上面的地址到浏览器
echo   关闭本窗口 或按 Ctrl+C 即可停止服务
echo ------------------------------------------------------------
echo.

start "" http://localhost:8000
python -m uvicorn web.api.server:app --host 127.0.0.1 --port 8000
pause
