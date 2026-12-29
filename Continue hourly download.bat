@echo off
rem Safe to close and start again. It continues from the last finished month.
cd /d "%~dp05_code"
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
".venv\Scripts\python.exe" run_pipeline.py download --source hourly
pause
