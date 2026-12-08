@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
REM Guard: never set up inside a Windows system folder (System32, Program Files).
REM Those folders need Admin rights, so setup half works and the first run dies oddly.
set "HP_DIR=%CD%"
for %%R in ("%WINDIR%" "%SystemRoot%" "%ProgramFiles%" "%ProgramFiles(x86)%") do (
    set "HP_ROOT=%%~R"
    if defined HP_ROOT (
        echo !HP_DIR!\ | findstr /i /b /c:"!HP_ROOT!\" >nul && (
            echo [ERROR] Homeport is inside a Windows system folder: !HP_DIR!
            echo This includes System32 and Program Files folders, which need Admin rights.
            echo Please clone it into your own folder from a normal, non-Admin terminal:
            echo   cd /d %USERPROFILE%
            echo   git clone https://github.com/veeresh-bikkaneti/homeport.git
            exit /b 1
        )
    )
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

:end
endlocal
