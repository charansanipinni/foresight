@echo off
rem Double-click to set up (first time) and start the app.
cd /d "%~dp0"
set PORT=8010
if not exist .venv py -m venv .venv || (echo Install Python 3.12 or newer from python.org first. & pause & exit /b 1)
.venv\Scripts\python -m pip install -q -r requirements.txt || (pause & exit /b 1)
if not exist .env copy .env.example .env >nul
start "" http://127.0.0.1:8010
.venv\Scripts\python -m uvicorn app.main:app --port 8010
pause
