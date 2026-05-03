#!/usr/bin/env bash
# AI Video Tool — macOS / Linux one-click launcher.
# Make executable once:  chmod +x start.sh
# Then double-click in Finder (macOS uses start.command), or run ./start.sh.
set -e
cd "$(dirname "$0")"

echo
echo "==============================================================="
echo "                AI Video Tool — Khởi chạy"
echo "==============================================================="
echo

# ---------- 1. Find a usable Python ----------
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3 python; do
    if command -v "$c" >/dev/null 2>&1; then
        ver=$("$c" -c "import sys; print(sys.version_info[:2] >= (3,10))" 2>/dev/null || echo "False")
        if [ "$ver" = "True" ]; then
            PY="$c"
            break
        fi
    fi
done

if [ -z "$PY" ]; then
    echo "[LỖI] Không tìm thấy Python 3.10+ trên máy."
    echo "  macOS:  brew install python@3.12"
    echo "  Ubuntu: sudo apt install python3.12 python3.12-venv"
    echo "  Hoặc tải từ: https://www.python.org/downloads/"
    read -rp "Bấm Enter để thoát…" _
    exit 1
fi
echo "[OK] Python: $PY ($($PY --version 2>&1))"

# ---------- 2. Check ffmpeg ----------
if ! command -v ffmpeg >/dev/null 2>&1; then
    echo "[CẢNH BÁO] Không tìm thấy ffmpeg trong PATH."
    echo "  macOS:  brew install ffmpeg"
    echo "  Ubuntu: sudo apt install ffmpeg"
    echo "  Khác:   https://ffmpeg.org/download.html"
    echo
    echo "Tool sẽ chạy nhưng KHÔNG render được video nếu thiếu ffmpeg."
    echo
    read -rp "Bấm Enter để tiếp tục…" _
fi

# ---------- 3. Create / activate virtualenv ----------
VENV=".venv"
if [ ! -f "$VENV/bin/python" ]; then
    echo "[LẦN ĐẦU] Tạo virtualenv tại $VENV …"
    "$PY" -m venv "$VENV"
fi

# shellcheck disable=SC1091
source "$VENV/bin/activate"

# ---------- 4. Install deps if needed ----------
if ! python -c "import ai_video_tool" 2>/dev/null; then
    echo
    echo "[LẦN ĐẦU] Cài dependencies (~3 phút)…"
    python -m pip install --upgrade pip --quiet
    python -m pip install -e ".[whisper]" google-generativeai playwright
    echo
    echo "[LẦN ĐẦU] Tải Chromium cho Playwright (~150 MB)…"
    python -m playwright install chromium
fi

# ---------- 5. Launch ----------
echo
echo "==============================================================="
echo " Đang khởi chạy GUI…"
echo " (Lần đầu cài Gemini key trong ⚙ AI Setting)"
echo "==============================================================="
echo

exec python -m ai_video_tool
