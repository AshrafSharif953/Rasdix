@echo off
rem Waznoun offline refresh for Windows Task Scheduler.
rem Edit the paths below if your folders are different.
cd /d "%~dp0.."
python scripts\refresh.py --user default --out data\reports --lang ar
