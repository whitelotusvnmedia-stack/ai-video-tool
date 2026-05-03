@echo off
chcp 65001 >nul 2>&1
setlocal

cd /d "%~dp0"

echo 🚀 Starting AI Video Tool Web UI...
echo.

REM ----- Ensure uv is available -----
where uv >nul 2>&1
if errorlevel 1 (
    echo Installing uv ^(Python package manager^)...
    powershell -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    REM Refresh PATH for this session
    set "PATH=%USERPROFILE%\.local\bin;%PATH%"
    where uv >nul 2>&1
    if errorlevel 1 (
        echo.
        echo ❌ uv install failed. Please open a new shell and run this script again.
        pause
        exit /b 1
    )
)

REM ----- Warn if ffmpeg missing -----
where ffmpeg >nul 2>&1
if errorlevel 1 (
    echo ⚠️  ffmpeg was not found on PATH. Video generation will fail.
    echo     Download from https://www.gyan.dev/ffmpeg/builds/ and add to PATH.
    echo.
)

uv run streamlit run web/app.py

if errorlevel 1 (
    echo.
    echo ========================================
    echo   [ERROR] Streamlit failed to start
    echo ========================================
    echo.
    echo Common fixes:
    echo   1. Install Python 3.11+ from https://www.python.org
    echo      ^(tick "Add Python to PATH"^)
    echo   2. Install ffmpeg: https://www.gyan.dev/ffmpeg/builds/
    echo   3. From a fresh shell: uv sync, then re-run this script
    echo.
    echo For full instructions:
    echo   https://github.com/whitelotusvnmedia-stack/ai-video-tool#readme
    echo.
    pause
)
endlocal
