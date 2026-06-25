"""
视频剪片/截帧 网页版 —— MVP (第0期, 本地跑通体验)

流程: 首页贴链接 -> 后端用 yt-dlp 取一份可拖动的预览 -> 浏览器里逐帧找点
      -> 标起止/选帧 -> ffmpeg 出片(mp4 H.264)/出图(png) -> 下载。

引擎: yt-dlp + ffmpeg (系统已装)。前端: 无构建的单页(static/index.html)。
公网加固(队列/代理/存储/限流)是后续第1、2期, 此处先把体验跑通。
"""
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE = Path(__file__).parent
WORK = BASE / "work"          # 临时预览文件
WORK.mkdir(exist_ok=True)
# 用户最终导出的成品, 也落到桌面方便取用
OUT = Path.home() / "Desktop" / "视频素材"
OUT.mkdir(parents=True, exist_ok=True)

# 预览画质上限: 低一点下得快、拖得顺; 导出时再追求清晰
PREVIEW_MAXH = 720

app = FastAPI(title="视频剪片/截帧")

# 内存里记一下 id -> 预览文件路径 (MVP 单机够用)
SESSIONS: dict[str, dict] = {}


def run(cmd: list[str], timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def ffprobe(path: Path) -> dict:
    cp = run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=r_frame_rate,width,height:format=duration",
        "-of", "json", str(path),
    ])
    info = json.loads(cp.stdout or "{}")
    stream = (info.get("streams") or [{}])[0]
    fmt = info.get("format") or {}
    # r_frame_rate 形如 "30000/1001"
    fps = 25.0
    rfr = stream.get("r_frame_rate", "25/1")
    try:
        num, den = rfr.split("/")
        fps = float(num) / float(den) if float(den) else float(num)
    except Exception:
        pass
    return {
        "fps": round(fps, 4),
        "width": stream.get("width"),
        "height": stream.get("height"),
        "duration": float(fmt.get("duration", 0) or 0),
    }


class LoadReq(BaseModel):
    url: str


@app.post("/api/load")
def load(req: LoadReq):
    url = (req.url or "").strip()
    if not re.match(r"^https?://", url):
        raise HTTPException(400, "请输入正确的视频链接(http/https)")

    sid = uuid.uuid4().hex[:12]
    # 文件名用真实标题, 但加 sid 前缀避免重名/穿越
    out_tpl = str(WORK / f"{sid}__%(title).80s.%(ext)s")
    fmt = f"bv*[height<={PREVIEW_MAXH}]+ba/b[height<={PREVIEW_MAXH}]/b"
    cp = run([
        "yt-dlp", "--no-playlist", "-f", fmt,
        "--merge-output-format", "mp4", "--restrict-filenames",
        "-o", out_tpl, "--print", "after_move:filepath",
        url,
    ], timeout=600)
    if cp.returncode != 0:
        msg = (cp.stderr or "").strip().splitlines()[-1:] or ["下载失败"]
        raise HTTPException(502, f"取视频失败: {msg[0]}")

    path = Path(cp.stdout.strip().splitlines()[-1])
    if not path.exists():
        raise HTTPException(502, "取到的文件不存在")

    meta = ffprobe(path)
    # 标题 = 去掉 "sid__" 前缀后的文件名
    title = path.stem.split("__", 1)[-1]
    SESSIONS[sid] = {"path": path, "title": title, **meta, "ts": time.time()}
    return {"id": sid, "title": title, **meta}


def _ranged(path: Path, request: Request):
    """支持 Range 的文件响应, 让 <video> 能拖动 seek。"""
    file_size = path.stat().st_size
    range_header = request.headers.get("range")
    if range_header is None:
        return FileResponse(path, media_type="video/mp4")
    m = re.match(r"bytes=(\d+)-(\d*)", range_header)
    if not m:
        return FileResponse(path, media_type="video/mp4")
    start = int(m.group(1))
    end = int(m.group(2)) if m.group(2) else file_size - 1
    end = min(end, file_size - 1)
    length = end - start + 1

    def iterfile():
        with open(path, "rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(1024 * 1024, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    headers = {
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(length),
        "Content-Type": "video/mp4",
    }
    return StreamingResponse(iterfile(), status_code=206, headers=headers)


@app.get("/api/video/{sid}")
def video(sid: str, request: Request):
    s = SESSIONS.get(sid)
    if not s:
        raise HTTPException(404, "会话不存在, 请重新加载链接")
    return _ranged(s["path"], request)


class ClipReq(BaseModel):
    id: str
    start: float
    end: float


@app.post("/api/clip")
def clip(req: ClipReq):
    s = SESSIONS.get(req.id)
    if not s:
        raise HTTPException(404, "会话不存在")
    if req.end <= req.start:
        raise HTTPException(400, "终点要晚于起点")
    name = _safe(s["title"]) + f"_{int(req.start)}-{int(req.end)}.mp4"
    out = OUT / name
    # 重编码成 H.264 + AAC, 保证 PPT/Keynote/HTML 都能播; 帧精确
    cp = run([
        "ffmpeg", "-y", "-i", str(s["path"]),
        "-ss", f"{req.start:.3f}", "-to", f"{req.end:.3f}",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-c:a", "aac", "-movflags", "+faststart",
        str(out),
    ], timeout=600)
    if cp.returncode != 0:
        raise HTTPException(500, "剪辑失败")
    return {"download": f"/api/file/{name}", "name": name}


class FrameReq(BaseModel):
    id: str
    time: float


@app.post("/api/frame")
def frame(req: FrameReq):
    s = SESSIONS.get(req.id)
    if not s:
        raise HTTPException(404, "会话不存在")
    name = _safe(s["title"]) + f"_{req.time:.2f}s.png"
    out = OUT / name
    cp = run([
        "ffmpeg", "-y", "-ss", f"{req.time:.3f}", "-i", str(s["path"]),
        "-frames:v", "1", "-q:v", "2", str(out),
    ], timeout=120)
    if cp.returncode != 0:
        raise HTTPException(500, "截帧失败")
    return {"download": f"/api/file/{name}", "name": name}


@app.get("/api/file/{name}")
def file(name: str):
    # 防目录穿越
    safe = Path(name).name
    p = OUT / safe
    if not p.exists():
        raise HTTPException(404, "文件不存在")
    return FileResponse(p, filename=safe, media_type="application/octet-stream")


def _safe(s: str) -> str:
    return re.sub(r"[^\w一-鿿\-]+", "_", s)[:60].strip("_") or "clip"


# 首页 / 静态资源
app.mount("/", StaticFiles(directory=str(BASE / "static"), html=True), name="static")
