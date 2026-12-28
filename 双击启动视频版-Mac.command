#!/bin/bash
# 肌动 · Body Atlas 本地视频版 —— macOS 启动文件
# 双击本文件即可：在终端里启动本地视频服务（端口 19428），并自动用浏览器打开图谱。
# 使用期间请保留终端窗口；按 Control+C 或关闭窗口即可结束。
cd "$(dirname "$0")" || exit 1

if command -v python3 >/dev/null 2>&1; then
  exec python3 atlas-server.py
fi

echo "未找到 python3，无法启动本地视频服务。"
echo "请先安装 Python 3：https://www.python.org/downloads/"
echo "（安装完成后，重新双击本文件即可）"
echo "按回车键关闭窗口…"
read -r _
exit 1
