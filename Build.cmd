@echo off
setlocal
cd /d "%~dp0"
set "PYEXE="
if not "%~1"=="" call :probe "%~1"
for %%V in (313 312 311 310 314) do (
  if not defined PYEXE call :probe "%LocalAppData%\Programs\Python\Python%%V\python.exe"
  if not defined PYEXE call :probe "%ProgramFiles%\Python%%V\python.exe"
)
if not defined PYEXE for /f "delims=" %%P in ('where python.exe 2^>nul ^| findstr /i /v "WindowsApps"') do if not defined PYEXE call :probe "%%P"
if not defined PYEXE for /f "delims=" %%P in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do call :probe "%%P"
if not defined PYEXE goto missing
echo Using "%PYEXE%"
"%PYEXE%" -m venv .build-env
if errorlevel 1 goto failed
".build-env\Scripts\python.exe" -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto failed
".build-env\Scripts\python.exe" build_windows.py
if errorlevel 1 goto failed
echo Built dist\Arbiter.exe and dist\MADHaptics_Arbiter_2.5.zip
pause
exit /b 0
:failed
echo Build failed. Check the error above.
pause
exit /b 1

:probe
if not exist "%~1" exit /b 0
"%~1" -E -s -c "import sys,venv;sys.exit(0 if sys.version_info[:2] >= (3,10) and sys.maxsize>2**32 else 1)" >nul 2>&1
if not errorlevel 1 set "PYEXE=%~1"
exit /b 0
:missing
echo Could not locate 64-bit Python. Drag python.exe onto Build.cmd.
pause
exit /b 1
