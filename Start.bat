@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 easywheel.py
) else (
    python easywheel.py
)
if errorlevel 1 (
    echo.
    echo Easy Wheel could not start. Install Python 3.9 or newer and try again.
    pause
)
