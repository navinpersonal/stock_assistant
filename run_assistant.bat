@echo off
echo =========================================================
echo 📈 Starting Stock Assistant Dashboard (NSE India) 📈
echo =========================================================
cd /d "%~dp0"
if not exist .venv (
    echo Error: Virtual environment .venv not found. Please run the setup first.
    pause
    exit /b
)
echo Activating virtual environment...
call .venv\Scripts\activate.bat
echo Starting Web Dashboard on https://127.0.0.1:5000/ ...
python app.py
pause
