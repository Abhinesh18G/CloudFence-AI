@echo off
REM Run from the CloudFence_AI folder or from scripts\ - both work.
cd /d "%~dp0\.."
echo [1/4] Checking Python...
python --version || (echo Python not found. Install from https://www.python.org/downloads/ and tick "Add python.exe to PATH". & pause & exit /b 1)
echo [2/4] Creating virtual environment...
if not exist venv python -m venv venv
echo [3/4] Installing dependencies...
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env copy .env.example .env >nul
echo [4/4] Initialising database...
python main.py init-db
echo.
echo Setup finished. Next: scripts\run_backend.bat
pause
