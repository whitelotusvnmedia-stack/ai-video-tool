"""Entry point for ``python -m ai_video_tool`` — launches the PyQt6 GUI."""
from __future__ import annotations

import sys


def main() -> int:
    """Launch the GUI. Imported lazily so the CLI works without PyQt6 installed."""
    try:
        from ai_video_tool.ui.app import run_app
    except ImportError as exc:  # pragma: no cover - dependency missing
        print(f"PyQt6 is required to launch the GUI: {exc}", file=sys.stderr)
        print("Install it with:  pip install PyQt6", file=sys.stderr)
        return 1
    return run_app(sys.argv)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
