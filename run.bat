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


REM 0. Show emojis correctly: switch this console to UTF-8 and make Python write UTF-8
chcp 65001 >nul
set PYTHONUTF8=1

REM 1. Prefer managed virtual environment Python if available
if exist "%~dp0venv\Scripts\python.exe" (
    "%~dp0venv\Scripts\python.exe" run.py %*
    goto :end
)

REM 2. Otherwise find system Python executable to bootstrap
python --version >nul 2>&1
if %ERRORLEVEL% equ 0 (
    python run.py %*
    goto :end
)

py --version >nul 2>&1
if %ERRORLEVEL% equ 0 (
    py run.py %*
    goto :end
)

echo [ERROR] Python was not found in your system PATH.
echo Please install Python (3.11, 3.12, or 3.13) from https://python.org or run:
echo winget install Python.Python.3.12
pause
exit /b 1

:guard_root
rem One system root: blocked when the folder is the root or sits under "root\".
if not defined HP_ROOT exit /b 0
set "HP_TEST=!HP_DIR!\"
call set "HP_TEST=%%HP_TEST:!HP_ROOT!\=%%"
if not "!HP_TEST!"=="!HP_DIR!\" set "HP_BLOCKED=1"
exit /b 0

:end
endlocal
