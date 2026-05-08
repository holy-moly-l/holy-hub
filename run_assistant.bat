@echo off
setlocal
cd /d "%~dp0"

call "%~dp0start_holyhub_electron.bat"
if errorlevel 1 (
    echo.
    echo Holy Hub Electron failed to start.
    echo Otkroyte README.md i prover'te trebovaniya.
    pause
)
