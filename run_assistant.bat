@echo off
setlocal
cd /d "%~dp0"

if exist "%~dp0.venv\Scripts\pythonw.exe" if exist "%~dp0models\vosk-model-small-ru-0.22" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0gui.py"
    exit /b 0
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0bootstrap.ps1"
if errorlevel 1 (
    echo.
    echo Proizoshla oshibka pri podgotovke ili zapuske Holy Hub.
    echo Otkroyte README.md i prover'te trebovaniya.
    pause
)
