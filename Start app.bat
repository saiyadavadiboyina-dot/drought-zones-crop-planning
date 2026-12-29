@echo off
cd /d "%~dp0"
if not exist "5_code\.venv\Scripts\streamlit.exe" call "%~dp0setup.bat" nopause
cd 6_app
"..\5_code\.venv\Scripts\python.exe" -m streamlit run app.py
pause
