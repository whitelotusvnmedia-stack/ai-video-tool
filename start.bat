@echo off
REM AI Video Tool — Windows one-click launcher.
REM Double-click this file to run. First launch sets up everything (~3 min).
setlocal EnableDelayedExpansion

cd /d "%~dp0"
title AI Video Tool — Setup ^& Launch

echo.
echo ===============================================================
echo                    AI Video Tool - Khoi chay
echo ===============================================================
echo.

REM ---------- 1. Find a usable Python ----------
set "PY="
for %%C in (python py python3) do (
    where %%C >nul 2>nul
    if !errorlevel! == 0 (
        for /f "tokens=2" %%V in ('%%C --version 2^>^&1') do set "PYVER=%%V"
        if defined PYVER (
            for /f "tokens=1,2 delims=." %%a in ("!PYVER!") do (
                set /a PYMAJ=%%a 2>nul
                set /a PYMIN=%%b 2>nul
                if !PYMAJ! GEQ 3 if !PYMIN! GEQ 10 (
                    set "PY=%%C"
                    goto :found_python
                )
            )
        )
    )
)
:found_python

if not defined PY (
    echo [LOI] Khong tim thay Python 3.10+ tren may.
    echo Vui long cai Python 3.10 hoac moi hon: https://www.python.org/downloads/
    echo Khi cai, nho tick "Add python.exe to PATH".
    pause
    exit /b 1
)
echo [OK] Python: !PY! (v!PYVER!)

REM ---------- 2. Check ffmpeg ----------
where ffmpeg >nul 2>nul
if errorlevel 1 (
    echo [CANH BAO] Khong tim thay ffmpeg trong PATH.
    echo.
    echo  Tai ffmpeg: https://www.gyan.dev/ffmpeg/builds/  ^(file "essentials"^)
    echo  Giai nen, sao chep "bin\ffmpeg.exe" vao thu muc nay hoac them vao PATH.
    echo.
    echo Tool van se chay nhung KHONG render duoc video neu thieu ffmpeg.
    echo.
    pause
)

REM ---------- 3. Create / activate virtualenv ----------
set "VENV=.venv"
if not exist "%VENV%\Scripts\python.exe" (
    echo [LAN DAU] Tao virtualenv tai .venv ...
    !PY! -m venv "%VENV%"
    if errorlevel 1 (
        echo [LOI] Khong tao duoc virtualenv.
        pause
        exit /b 1
    )
)

call "%VENV%\Scripts\activate.bat"

REM ---------- 4. Install deps if needed ----------
"%VENV%\Scripts\python.exe" -c "import ai_video_tool" 2>nul
if errorlevel 1 (
    echo.
    echo [LAN DAU] Cai dependencies ^(~3 phut^)...
    "%VENV%\Scripts\python.exe" -m pip install --upgrade pip --quiet
    "%VENV%\Scripts\python.exe" -m pip install -e ".[whisper]" google-generativeai playwright
    if errorlevel 1 (
        echo [LOI] Cai deps that bai.
        pause
        exit /b 1
    )
    echo.
    echo [LAN DAU] Tai Chromium cho Playwright ^(~150 MB^)...
    "%VENV%\Scripts\python.exe" -m playwright install chromium
)

REM ---------- 5. Launch ----------
echo.
echo ===============================================================
echo  Dang khoi chay GUI...
echo  ^(Lan dau cai Gemini key trong ⚙ AI Setting^)
echo ===============================================================
echo.

"%VENV%\Scripts\python.exe" -m ai_video_tool

echo.
echo App da dong. Bam phim bat ky de thoat.
pause
endlocal
