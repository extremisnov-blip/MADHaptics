@echo off
cd /d "%~dp0.."
py -3 Build_All.py madlab
if errorlevel 1 echo Build failed. Check Build_Logs.
pause
