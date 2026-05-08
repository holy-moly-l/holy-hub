@echo off
setlocal
cd /d "%~dp0"

if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" "%~dp0run_electron.py"
) else (
    python "%~dp0run_electron.py"
)

if errorlevel 1 (
    echo.
    echo Holy Hub Electron failed to start. See the error above.
    pause
)
