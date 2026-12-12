@echo off
cd /d "%~dp0\.."
call venv\Scripts\activate.bat
echo The dashboard opens at http://localhost:8501. Press Ctrl+C to stop.
python -m streamlit run dashboard\app.py
pause
