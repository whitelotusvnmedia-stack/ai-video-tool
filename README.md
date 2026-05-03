# 🎬 AI Video Tool

> Faceless content automation for YouTube Shorts / TikTok — paste a script, get a 9:16 video with voice-over, images, and karaoke-style subtitles.

A 3-layer system inspired by the architecture in [this video](https://www.youtube.com/watch?v=lYnN5f2B1j0):

```
┌────────────────────────────────────────────────────┐
│  Presentation (PyQt6 dark UI)                      │
│  • Script editor   • Scene grid   • Video preview  │
└────────────────────────────────────────────────────┘
                        │  QThread workers (no UI freeze)
┌────────────────────────────────────────────────────┐
│  AI / Logic (Multi-Agent)                          │
│  • Script Agent → splits text into scenes          │
│  • Asset  Agent → Pexels / placeholder per scene   │
│  • TTS    Agent → gTTS / Edge / ElevenLabs         │
│  • Subtitle Agent → faster-whisper word timings    │
└────────────────────────────────────────────────────┘
                        │
┌────────────────────────────────────────────────────┐
│  Render (FFmpeg)                                    │
│  • zoompan (Ken Burns)                              │
│  • ASS karaoke subtitles                            │
│  • concat demuxer → 9:16 MP4                        │
└────────────────────────────────────────────────────┘
```

## ✨ Features

- **PyQt6 dark UI** with sidebar, scene grid, and integrated video preview
- **Multi-Agent pipeline** with swappable providers (Pexels, gTTS, Edge TTS, ElevenLabs)
- **Word-level karaoke subtitles** (via `faster-whisper`, with a uniform-timing fallback)
- **Vertical 9:16 output** ready for Shorts / TikTok / Reels
- **Ken Burns zoompan** so still images don't look static
- **Both GUI and CLI** entry points
- **Free-tier friendly** — works without any API key (gTTS + placeholder images)
- **CI tested** on Python 3.10 / 3.11 / 3.12

## 🚀 Quickstart — One-click

### Yêu cầu trước
- **Python 3.10+** đã cài (https://www.python.org/downloads/ — nhớ tick *"Add python.exe to PATH"* khi cài trên Windows)
- **FFmpeg** trên `PATH` (https://ffmpeg.org/download.html — Windows: tải gói "essentials" từ https://www.gyan.dev/ffmpeg/builds/, copy `ffmpeg.exe` cùng thư mục với `start.bat` là xong)

### Bước 1: Tải code
- Nếu đã có repo: `git clone …`
- Hoặc tải file `.zip` từ GitHub (nút **Code → Download ZIP**) rồi giải nén

### Bước 2: Double-click launcher

| Hệ điều hành | File chạy |
|---|---|
| **Windows** | `start.bat` (double-click) |
| **macOS** | `start.command` (double-click trong Finder) |
| **Linux** | `./start.sh` từ terminal |

Lần đầu chạy mất ~3 phút (tự tạo venv, cài deps, tải Chromium). Lần sau mở liền.

### Bước 3: (Tuỳ chọn) Nhập API keys
Mở app → bấm nút **⚙ AI Setting** → paste Gemini key (mỗi dòng 1 key để xoay vòng), Pexels key, ElevenLabs key. Tất cả lưu lại `~/.ai_video_tool/settings.json`, không cần gõ lại.

---

### Cài thủ công (advanced)
```bash
git clone https://github.com/whitelotusvnmedia-stack/ai-video-tool.git
cd ai-video-tool
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -e ".[whisper]" google-generativeai playwright
python -m playwright install chromium
```

### (Optional) API keys
Copy `.env.example` to `.env` and fill in any of:
```env
PEXELS_API_KEY=...        # https://www.pexels.com/api/
ELEVENLABS_API_KEY=...    # https://elevenlabs.io/app/settings/api-keys
TTS_PROVIDER=gtts         # gtts | edge | elevenlabs
TTS_LANG=vi
```
**You don't need any keys to get started** — the tool falls back to gTTS for voice and a coloured placeholder for images.

### Launch the GUI
```bash
ai-video-tool
# or:  python -m ai_video_tool
```

### Run from the CLI (no UI required)
```bash
ai-video-tool-cli examples/sample_script.txt --title my_news --tts edge --lang vi
```

## 🧱 Architecture

| Layer | Module | Notes |
|------|--------|-------|
| UI | `ai_video_tool.ui.main_window` | PyQt6 with dark QSS, splitter layout |
| UI workers | `ai_video_tool.ui.workers` | `QThread` wrappers — UI never freezes during render |
| Script | `ai_video_tool.agents.script_agent` | Sentence split + keyword extraction (VI/EN aware) |
| Asset | `ai_video_tool.agents.asset_agent` | Pexels API → placeholder fallback |
| TTS | `ai_video_tool.agents.tts_agent` | Provider Protocol; gTTS, Edge TTS, ElevenLabs |
| Subtitles | `ai_video_tool.agents.subtitle_agent` | `faster-whisper` word timestamps with uniform fallback |
| ASS gen | `ai_video_tool.render.ass_subtitles` | Karaoke `\kf` highlighting per word |
| Render | `ai_video_tool.render.ffmpeg_engine` | zoompan + subtitles filter + concat demuxer |
| Pipeline | `ai_video_tool.pipeline` | Orchestrates the full flow with progress callbacks |

## 🧪 Testing
```bash
pip install -e ".[dev]"
ruff check src tests
QT_QPA_PLATFORM=offscreen pytest
```

## ⚙️ Customisation tips

- **Different voice in ElevenLabs** → set `ELEVENLABS_VOICE_ID` (find IDs in the ElevenLabs voice library).
- **Different Edge TTS voice** → edit `EdgeTTSProvider.DEFAULT_VOICES` in `src/ai_video_tool/agents/tts_agent.py`.
- **Lower-quality / faster Whisper** → set `WHISPER_MODEL=tiny` (default `base`).
- **Brand kit / fonts** → swap the `subtitle_*` defaults in `AppConfig`, or modify `ass_subtitles.py`.

## 📁 Output layout

Each project gets its own workspace under `OUTPUT_DIR`:
```
output/
└── my_news/
    ├── audio/       scene_001.mp3, scene_002.mp3, …
    ├── images/      scene_001.jpg, …
    ├── subtitles/   scene_001.ass, …
    ├── clips/       scene_001.mp4, … (per-scene rendered)
    ├── concat.txt
    └── my_news.mp4   ← final 9:16 video
```

## 🤝 Contributing

PRs welcome — please run `ruff check` and `pytest` before pushing.

## 📝 License

MIT — see [LICENSE](LICENSE).
