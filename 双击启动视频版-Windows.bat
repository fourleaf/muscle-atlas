@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
title 肌动 · Body Atlas 本地视频版

rem 肌动 · Body Atlas 本地视频版 —— Windows 启动文件
rem 双击本文件即可：启动本地视频服务（端口 19428），并自动用浏览器打开图谱。
rem 使用期间请保留此窗口；按 Ctrl+C 或直接关闭窗口即可结束。

set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY (
  python -c "import sys" >nul 2>nul && set "PY=python"
)
if not defined PY (
  python3 -c "import sys" >nul 2>nul && set "PY=python3"
)

if not defined PY (
  echo 未检测到 Python 3，无法启动本地视频服务。
  echo.
  echo 请先安装 Python 3: https://www.python.org/downloads/
  echo 安装时务必勾选 "Add python.exe to PATH"，装好后重新双击本文件。
  echo.
  pause
  exit /b 1
)

%PY% "atlas-server.py"
if errorlevel 1 (
  echo.
  echo 视频版服务未能启动，请查看上方提示。
  pause
)
