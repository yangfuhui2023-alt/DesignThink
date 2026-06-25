# DesignThink

> **版本:`v0.1.0-poc`(原型 / Proof of Concept)**
> 在浏览器里贴一个视频链接 → 找到那一刻 → **截一张图** 或 **剪一小段视频** → 用于 PPT / Keynote / HTML 演示。

这是一个**原型(PoC)**,用来验证"贴链接 → 可视化截图/剪片"的产品体验。引擎用成熟的 `yt-dlp` + `ffmpeg`,自研的只是网页交互那一层。

---

## 它能做什么

- 首页一个输入框,贴视频链接即开始(YouTube / Shorts / Vimeo / X 等 yt-dlp 支持的站点)
- 浏览器内置播放器,逐帧定位
- **📸 截图**:把视频停在想要的画面,一键保存为图片(PNG)
- **✂️ 剪片段**:拖动时间轴上的两个把手框选起止,一键导出为 **MP4(H.264 + AAC)**,可直接插入 PPT / Keynote / HTML `<video>`
- 成品自动下载,同时存到 `~/Desktop/视频素材/`

## 技术栈

| 层 | 用什么 |
|---|---|
| 抓取 / 段下载 | [`yt-dlp`](https://github.com/yt-dlp/yt-dlp)(系统依赖) |
| 剪辑 / 截帧 | [`ffmpeg`](https://ffmpeg.org/)(系统依赖) |
| 后端 | Python + FastAPI |
| 前端 | 无构建单页(原生 HTML/CSS/JS) |

## 本地运行

前置:已安装 `yt-dlp` 与 `ffmpeg`(macOS:`brew install yt-dlp ffmpeg`)。

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
./.venv/bin/uvicorn app:app --host 127.0.0.1 --port 8000
# 浏览器打开 http://127.0.0.1:8000
```

或直接 `./run.sh`(会自动打开浏览器)。

## 现状与路线

这是 **第 0 期(PoC,本地单机)**,只为验证体验。要成为面向公网的多人产品,还需:

- **第 1 期**:任务队列、对象存储(如 Cloudflare R2)+ TTL 自动清理、限流、ToS 页
- **第 2 期**:住宅代理(YouTube 对数据中心 IP 成功率仅 20–40%)、横向扩容、防滥用 / 验证码
- **优化**:找点阶段嵌入源站播放器、导出时只取所选片段,以省带宽

## ⚠️ 使用须知

本工具仅用于个人学习 / 演示等合理使用场景。请遵守各视频平台的服务条款与所在地版权法律;下载 / 再利用受版权保护的内容的责任由使用者自行承担。

## 许可

PoC 阶段暂未指定开源许可证(默认保留所有权利)。
