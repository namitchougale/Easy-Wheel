@echo off
cd /d "%~dp0"
echo This installs OpenCV for webcam tracking using pip.
echo.
where py >nul 2>nul
if errorlevel 1 (set "PYTHON_CMD=python") else (set "PYTHON_CMD=py -3")
%PYTHON_CMD% -m pip install "opencv-python>=4.8,<5"
if errorlevel 1 goto failed
echo.
echo Camera support installed. Restart Easy Wheel.
pause
exit /b 0
:failed
echo.
echo Installation failed. Check Python, pip, and your internet connection.
pause
exit /b 1
