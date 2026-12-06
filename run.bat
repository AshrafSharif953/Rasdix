@echo off
rem Starts Waznoun on this computer and opens it in your browser. Nothing is sent anywhere.
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\activate.bat (
  echo Run setup.bat first.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
python -m streamlit run app.py --server.headless false --browser.gatherUsageStats false
pause
