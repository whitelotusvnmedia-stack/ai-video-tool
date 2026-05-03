#!/usr/bin/env bash
# AI Video Tool - One-click launcher (macOS / Linux)
#
# Auto-installs `uv` if it isn't on PATH, then boots the Streamlit web UI.
# `uv run` will lazily resolve & install Python deps from pyproject.toml.

set -euo pipefail
cd "$(dirname "$0")"

echo "🚀 Starting AI Video Tool Web UI..."
echo

# Ensure uv is available
if ! command -v uv >/dev/null 2>&1; then
    echo "⚙️  Installing uv (Python package manager) ..."
    if command -v curl >/dev/null 2>&1; then
        curl -LsSf https://astral.sh/uv/install.sh | sh
    elif command -v wget >/dev/null 2>&1; then
        wget -qO- https://astral.sh/uv/install.sh | sh
    else
        echo "❌ Need either curl or wget to install uv. Aborting."
        exit 1
    fi
    # Refresh PATH for this session (uv installs into ~/.local/bin or ~/.cargo/bin)
    export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
fi

# Check ffmpeg presence (warn but don't block — user can install later)
if ! command -v ffmpeg >/dev/null 2>&1; then
    echo "⚠️  ffmpeg not found on PATH. Video generation will fail."
    echo "    macOS:  brew install ffmpeg"
    echo "    Ubuntu: sudo apt install ffmpeg"
    echo
fi

uv run streamlit run web/app.py
