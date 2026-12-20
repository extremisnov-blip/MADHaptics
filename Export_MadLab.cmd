@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (
 ".build-env\Scripts\python.exe" Replay.py --csv
) else (
 ".build-env\Scripts\python.exe" Replay.py --csv "%~1"
)
pause
