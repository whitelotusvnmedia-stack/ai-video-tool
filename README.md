<h1 align="center">🎬 AI Video Tool</h1>

<p align="center"><b>Tiếng Việt</b> | <a href="README_EN.md">English</a></p>

<p align="center"><b>Công cụ tự động sản xuất video ngắn bằng AI — fork từ <a href="https://github.com/AIDC-AI/Pixelle-Video">AIDC-AI/Pixelle-Video</a> theo giấy phép Apache 2.0.</b></p>

<p align="center">
  <a href="https://github.com/whitelotusvnmedia-stack/ai-video-tool/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-Apache%202.0-blue.svg" alt="License"></a>
  <a href="https://github.com/whitelotusvnmedia-stack/ai-video-tool/stargazers"><img src="https://img.shields.io/github/stars/whitelotusvnmedia-stack/ai-video-tool.svg" alt="Stargazers"></a>
  <img src="https://img.shields.io/badge/python-%E2%89%A53.11-blue.svg" alt="Python 3.11+">
</p>

---

## ✨ Tính năng

Chỉ cần nhập **một chủ đề**, AI Video Tool tự động:

- ✍️ Viết kịch bản thuyết minh
- 🎨 Sinh ảnh / video minh hoạ bằng AI (qua ComfyUI / RunningHub)
- 🗣️ Tổng hợp giọng đọc (Edge-TTS, Index-TTS, …)
- 🎵 Thêm nhạc nền
- 🎬 Ghép thành video hoàn chỉnh

**Pipeline 4 bước**: Sinh kịch bản → Lập kế hoạch hình ảnh → Xử lý từng cảnh → Tổng hợp video.

## 🌍 Đa ngôn ngữ video (mở rộng so với upstream)

Bản fork này thay danh sách giọng cố định của upstream bằng cơ chế **tải động toàn bộ catalog Edge-TTS**, mở khoá:

- ~**322 giọng nói**, ~**142 locale** — bao gồm `vi-VN`, `ja-JP`, `ko-KR`, `th-TH`, `id-ID`, `hi-IN`, `ar-SA`, `fr-FR`, `de-DE`, `es-ES`, `ru-RU`, `pt-PT`, `zh-CN`, `en-US/GB/AU/IN/CA`, …
- Cache 7 ngày tại `~/.ai_video_tool/edge_voices_cache.json` để khởi động nhanh
- Có **fallback tĩnh** đảm bảo UI vẫn chạy khi offline (đã bao gồm vi/ja/ko/th/id/hi/ar)
- **UI tiếng Việt đầy đủ** (`web/i18n/locales/vi_VN.json`) — tự kích hoạt nếu hệ thống đặt `LANG=vi_VN.UTF-8`, hoặc chọn thủ công trong sidebar 🌐 Language

Ngoài ra, mọi tham số ngôn ngữ kịch bản (LLM prompt) đều agnostic — chỉ cần nhập chủ đề bằng tiếng Việt là AI sẽ trả về thuyết minh tiếng Việt.

## 🚀 Cài đặt nhanh

### Windows (khuyến nghị)
1. Cài Python 3.11+ tại https://www.python.org (chọn "Add to PATH")
2. Cài ffmpeg và thêm vào PATH (https://www.gyan.dev/ffmpeg/builds/)
3. Clone repo:
   ```bash
   git clone https://github.com/whitelotusvnmedia-stack/ai-video-tool.git
   cd ai-video-tool
   ```
4. Cài `uv` (tự động cài deps khi chạy lần đầu):
   ```powershell
   powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```
5. Double-click `start_web.bat` — trình duyệt sẽ tự mở `http://localhost:8501`

### macOS / Linux
```bash
brew install ffmpeg                                   # macOS
sudo apt install ffmpeg                               # Ubuntu / Debian
curl -LsSf https://astral.sh/uv/install.sh | sh       # Cài uv
git clone https://github.com/whitelotusvnmedia-stack/ai-video-tool.git
cd ai-video-tool
./start_web.sh
```

## ⚙️ Cấu hình lần đầu

Mở UI → mở rộng panel **⚙️ Cấu hình hệ thống**:
- **LLM**: chọn provider (Tongyi Qianwen, GPT-4o, DeepSeek, Ollama local…), nhập API Key
- **Sinh ảnh**: cấu hình ComfyUI URL (mặc định `http://127.0.0.1:8188`) hoặc RunningHub API Key

Sau đó chọn:
- 🎤 **Giọng TTS** — gõ "vi" để lọc các giọng tiếng Việt (`vi-VN-HoaiMyNeural` nữ, `vi-VN-NamMinhNeural` nam) hoặc bất kỳ locale nào
- 🌐 **Ngôn ngữ giao diện** — Tiếng Việt / English / 中文
- 🎬 **Template** — chọn theo kích thước (1080×1920 dọc, 1920×1080 ngang, 1080×1080 vuông)
- ▶️ Bấm **Tạo video** — tiến độ realtime: Kịch bản → Hình ảnh → TTS → Ghép video

Output ở thư mục `output/`.

## 📋 Provenance & Modifications

Repo này là bản fork của [AIDC-AI/Pixelle-Video](https://github.com/AIDC-AI/Pixelle-Video) v0.1.15 (commit `fd39263`), phân phối theo giấy phép **Apache License 2.0**. File `LICENSE` và `NOTICE` được giữ nguyên theo yêu cầu của Apache 2.0 §4.

**Thay đổi của WhiteLotus Media so với upstream**:
1. **Rebrand**: package `pixelle_video` → `ai_video_tool`; tên hiển thị `Pixelle-Video` → `AI Video Tool`; chữ ký mặc định `@Pixelle.AI` → `@WhiteLotus Media`.
2. **TTS đa ngôn ngữ**: thay danh sách `EDGE_TTS_VOICES` cố định (~30 giọng, 10 locale) bằng cơ chế tải động qua `edge_tts.list_voices()` (~322 giọng, ~142 locale, có cache 7 ngày + fallback tĩnh đã bao gồm vi/ja/ko/th/id/hi/ar). Xem `ai_video_tool/tts_voices.py`.
3. **Vietnamese UI** (`vi_VN.json`): dịch ~472 / 500 key (94 %), keys còn lại tự fallback en_US qua `web/i18n/__init__.py`.
4. **Header copyright**: mỗi file sửa được đánh dấu `Modifications (C) 2025-2026 WhiteLotus Media` bên cạnh dòng `Copyright (C) 2025 AIDC-AI` gốc.

## 📜 License

Apache License 2.0. Xem [`LICENSE`](LICENSE) và [`NOTICE`](NOTICE).

## 🙏 Credits

- Codebase gốc: [Pixelle-Video](https://github.com/AIDC-AI/Pixelle-Video) — AI 全自动短视频引擎 (AIDC-AI, Apache-2.0)
- Cảm hứng pipeline: [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo), [NarratoAI](https://github.com/linyqh/NarratoAI), [Pixelle-MCP](https://github.com/AIDC-AI/Pixelle-MCP)
- TTS: Microsoft Edge TTS (qua [edge-tts](https://github.com/rany2/edge-tts))
