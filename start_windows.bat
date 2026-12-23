@echo off
cd /d "%~dp0"
echo Casual Flow 5.0 - Signal Observatory -- open http://localhost:8001 in your browser.
echo Keep this terminal running. Press Ctrl+C to stop.
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 app.py
) else (
    python app.py
)
pause
