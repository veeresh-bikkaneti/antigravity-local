@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
REM Guard: never set up inside a Windows system folder (System32, Program Files).
REM Those folders need Admin rights, so setup half works and the first run dies oddly.
REM Blocked means: this folder IS the root, or it sits under "root\". cmd's variable
REM substitution does the compare: literal and case-insensitive, unlike findstr, which
REM regex-reads the needle and silently misses paths with a backslash-dot in them.
set "HP_DIR=%CD%"
set "HP_BLOCKED="
for %%R in ("%WINDIR%" "%SystemRoot%" "%ProgramFiles%" "%ProgramFiles(x86)%") do (
    set "HP_ROOT=%%~R"
    call :guard_root
)
if defined HP_BLOCKED (
    echo [ERROR] Homeport is inside a Windows system folder: %CD%
    echo This includes System32 and Program Files folders, which need Admin rights.
    echo Please clone it into your own folder from a normal, non-Admin terminal:
    echo   cd /d %USERPROFILE%
    echo   git clone https://github.com/veeresh-bikkaneti/homeport.git
    exit /b 1
)


echo ===================================================
echo  Homeport Setup (Windows)
echo ===================================================

REM Check Python installation
python --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.11, 3.12, or 3.13 from https://python.org
    exit /b 1
)

REM Create virtual environment if not present
if not exist "venv" (
    echo [1/3] Creating Python virtual environment in .\venv...
    python -m venv venv
) else (
    echo [1/3] Existing virtual environment found in .\venv.
)

REM Activate virtual environment
call venv\Scripts\activate.bat

REM Upgrade pip and install requirements
echo [2/3] Installing dependencies from requirements.txt...
python -m pip install --upgrade pip >nul 2>&1
pip install -r requirements.txt

REM Setup environment variables file
if not exist ".env" (
    echo [3/3] Copying .env.example to .env...
    copy .env.example .env >nul
) else (
    echo [3/3] Existing .env file found.
)

REM Turn on the commit-msg hook that blocks AI co-author trailers (only inside a git checkout)
git rev-parse --git-dir >nul 2>&1 && (
    REM Only when nothing is set yet, so a hooks folder you already use keeps working
    for /f "delims=" %%H in ('git config core.hooksPath 2^>nul') do set "HAVE_HOOKS=%%H"
    if not defined HAVE_HOOKS (
        git config core.hooksPath .githooks
        echo Commit hook on: AI co-author trailers are blocked [.githooks/commit-msg].
    )
)

echo.
echo ===================================================
echo  Setup Complete!
echo ===================================================
echo To get started:
echo   1. Activate venv:  venv\Scripts\activate.bat
echo   2. Start Ollama:   ollama pull qwen2.5:14b  (downloads about 9 GB the first time)
echo   3. Run test:       python test_local.py
echo   4. Run agent:      python agent_with_workspace.py
echo ===================================================
exit /b 0

:guard_root
rem One system root: blocked when the folder is the root or sits under "root\".
if not defined HP_ROOT exit /b 0
set "HP_TEST=!HP_DIR!\"
call set "HP_TEST=%%HP_TEST:!HP_ROOT!\=%%"
if not "!HP_TEST!"=="!HP_DIR!\" set "HP_BLOCKED=1"
exit /b 0
