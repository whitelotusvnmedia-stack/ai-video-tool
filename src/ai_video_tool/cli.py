"""Headless CLI: render a video from a script file without launching the GUI."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ai_video_tool.agents.script_agent import ScriptOptions
from ai_video_tool.config import get_config
from ai_video_tool.pipeline import VideoPipeline


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ai-video-tool-cli",
        description="Render a faceless short video from a script file.",
    )
    p.add_argument("script", type=Path, help="Path to the .txt script file")
    p.add_argument("-t", "--title", default="project", help="Project / output filename slug")
    p.add_argument("-o", "--output-dir", type=Path, help="Override output directory")
    p.add_argument("--tts", choices=["gtts", "edge", "elevenlabs"], help="TTS provider override")
    p.add_argument("--lang", help="TTS language code (e.g. vi, en)")
    p.add_argument("--image-provider", choices=["pexels", "local", "unsplash", "placeholder"])
    p.add_argument("--max-words", type=int, help="Max words per scene")
    p.add_argument("--min-words", type=int, help="Min words per scene")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if not args.script.exists():
        print(f"error: script not found: {args.script}", file=sys.stderr)
        return 2

    config = get_config()
    if args.tts:
        config.tts_provider = args.tts
    if args.lang:
        config.tts_lang = args.lang
    if args.image_provider:
        config.image_provider = args.image_provider
    if args.output_dir:
        config.output_dir = args.output_dir.resolve()
        config.ensure_dirs()

    script_opts = ScriptOptions()
    if args.max_words:
        script_opts.max_words_per_scene = args.max_words
    if args.min_words:
        script_opts.min_words_per_scene = args.min_words

    text = args.script.read_text(encoding="utf-8")

    def progress(msg: str, frac: float) -> None:
        bar_w = 30
        filled = int(bar_w * frac)
        bar = "█" * filled + "░" * (bar_w - filled)
        sys.stdout.write(f"\r[{bar}] {frac*100:5.1f}%  {msg:<40}")
        sys.stdout.flush()

    pipeline = VideoPipeline(config=config, script_options=script_opts)
    project = pipeline.build(text=text, title=args.title, on_progress=progress)
    sys.stdout.write("\n")
    print(f"\n✔ Final video: {project.final_video}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
