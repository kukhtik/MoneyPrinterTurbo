@echo off
REM ─── Storybeam launcher ──────────────────────────────────────────────────────
REM
REM One-time setup before first use:
REM   1. Edit config.toml with your API key and provider settings
REM   2. pip install -r requirements.txt
REM   3. cd frontend && npm install && npm run build
REM      (builds the frontend into resource/public/ — required for the WebUI to work)
REM
REM Usage:
REM   Double-click this file, or run it from cmd.
REM   To stop: use the power button in the WebUI, or /shutdown in Telegram,
REM            or just close the console windows.
REM ─────────────────────────────────────────────────────────────────────────────

REM cd to the directory containing this script (handles double-click from anywhere)
cd /d "%~dp0"

REM Activate virtual environment if it exists
if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
) else if exist "venv\Scripts\activate.bat" (
    call "venv\Scripts\activate.bat"
)

REM Start the API + WebUI server in this window
echo Starting Storybeam server...
start "Storybeam Server" cmd /k python main.py

REM Wait ~2 seconds for the server to initialise before opening the browser
timeout /t 2 /nobreak >nul

REM Open browser to the WebUI
start "" "http://127.0.0.1:8080"

REM If the Telegram bot is configured, start it in a separate window
REM (comment out the next two lines if you don't use the Telegram bot)
if exist "run_telegram_bot.py" (
    start "Storybeam Bot" cmd /k python run_telegram_bot.py
)

exit
