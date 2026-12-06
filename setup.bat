@echo off
rem Waznoun setup for Windows: installs Python packages into a private folder (.venv). Run once.
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.10 or newer is required. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH", then run setup.bat again.
  pause
  exit /b 1
)
if not exist .venv (
  python -m venv .venv || goto :fail
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip || goto :fail
python -m pip install -r requirements.txt || goto :fail
echo.
echo Done. Start Waznoun by double-clicking run.bat
pause
exit /b 0
:fail
echo Setup failed. Check the message above and your internet connection.
pause
exit /b 1
