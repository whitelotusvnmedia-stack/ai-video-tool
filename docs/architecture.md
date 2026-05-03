# Architecture

## Layers

### 1. Presentation (PyQt6)

The UI is intentionally thin: it renders state and delegates all work to background threads. Layout-wise:

- **Header** — app title + the primary "Bắt đầu" button.
- **Sidebar** — runtime config: title, TTS provider, language, image provider, scene length.
- **Center** — script `QPlainTextEdit` + a horizontally scrolling grid of `SceneCard`s.
- **Right** — `QMediaPlayer` + `QVideoWidget` to preview the rendered MP4.

Why split the layout across a `QSplitter`? It lets users resize the script vs the scene grid vs the preview without reflow surprises.

### 2. AI / Logic (Multi-Agent)

| Agent | Input | Output | Failure mode |
|-------|-------|--------|--------------|
| `ScriptAgent` | raw text | `list[Scene]` (text, keywords, image query) | empty list |
| `AssetAgent` | `Scene` | image file path on disk | placeholder image |
| `TTSAgent` | `Scene` | mp3 file + duration | provider exception bubbled up |
| `SubtitleAgent` | `Scene` (with audio) | `list[WordTiming]` | falls back to uniform |

All agents share a single `AppConfig` (env-driven). Providers are pluggable via duck typing — `TTSProvider` is a `Protocol`, so you can drop in your own.

### 3. Render (FFmpeg)

Per-scene render command (simplified):
```
ffmpeg -loop 1 -i scene_001.jpg -i scene_001.mp3 \
  -vf "scale=8000:-1,zoompan=z='min(zoom+0.0005,1.10)':d=N:s=1080x1920:fps=30,setsar=1,subtitles='scene_001.ass'" \
  -t {duration} -c:v libx264 -preset veryfast -crf 20 \
  -pix_fmt yuv420p -c:a aac -b:a 192k -shortest \
  scene_001.mp4
```

The trailing concat is a copy-stream `concat` demuxer (fast). If clip params drift (rare), we fall back to a re-encode concat automatically.

### Karaoke subtitles

We pre-render an `.ass` file per scene with `\kf<centiseconds>` tags. FFmpeg's `subtitles=` filter picks them up natively, so we don't have to manage frame-level color changes ourselves.

```
{\kf80}Iran {\kf60}vừa {\kf90}gửi …
```

When `faster-whisper` is installed, we get accurate word-level timestamps from the actual TTS audio. Without it, words are spread evenly across `scene.duration`.

## Threading model

```
Main thread (Qt)
 └── QThread A : ScriptSplitWorker      (cheap, optional)
 └── QThread B : PipelineWorker
       ├── AssetAgent  (per scene)
       ├── TTSAgent    (per scene)
       ├── SubtitleAgent
       └── FFmpegEngine.render_project
```

The worker emits `progress(msg, frac)` and `scene_updated(idx)` signals; the main window updates the progress bar and corresponding `SceneCard` thumbnail without re-rendering everything.

## File layout

See the [README](../README.md#-output-layout) for output project layout.
