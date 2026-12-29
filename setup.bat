@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py -3 -m venv 5_code\.venv) || (python -m venv 5_code\.venv)
if not exist "5_code\.venv\Scripts\python.exe" (
  echo Python was not found. Install Python 3.12 from https://www.python.org/downloads/ and run this file again.
  pause
  exit /b 1
)
"5_code\.venv\Scripts\python.exe" -m pip install -r 6_app\requirements.txt
if errorlevel 1 (
  echo Installation failed. Check the internet connection and run this file again.
  pause
  exit /b 1
)
echo Setup finished. Open "Start app.bat" to run the app.
if not "%1"=="nopause" pause
