@echo off
cd /d "%~dp0"
py -3 Build_All.py all --skip-install
if errorlevel 1 echo Build failed. Check Build_Logs. If dependencies are missing, run py -3 Build_All.py all
pause
