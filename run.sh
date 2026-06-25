#!/bin/zsh
# 启动网页版剪片/截帧工具,然后浏览器打开 http://127.0.0.1:8000
cd "$(dirname "$0")"
echo "▶ 启动中… 打开浏览器访问 http://127.0.0.1:8000"
(sleep 1; open "http://127.0.0.1:8000") &
exec ./.venv/bin/uvicorn app:app --host 127.0.0.1 --port 8000
