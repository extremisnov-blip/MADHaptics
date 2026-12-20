@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (
 ".build-env\Scripts\python.exe" Replay.py
) else (
 ".build-env\Scripts\python.exe" Replay.py "%~1"
)
pause
