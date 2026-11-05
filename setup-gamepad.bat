@echo off
cd /d "%~dp0"
echo OPTIONAL: This installs vgamepad and may launch a Windows driver installer.
echo The required ViGEmBus driver is retired; read README.md before continuing.
echo Close this window now if you do not want to install it.
echo.
pause
where py >nul 2>nul
if errorlevel 1 (set "PYTHON_CMD=python") else (set "PYTHON_CMD=py -3")
%PYTHON_CMD% -m pip install "vgamepad>=0.1.0,<0.2"
if errorlevel 1 goto failed
echo.
echo Package installation finished. Complete the driver installer if prompted.
echo The driver is required and must be separately verified; restart Easy Wheel.
pause
exit /b 0
:failed
echo.
echo Installation failed. Check Python, pip, and your internet connection.
pause
exit /b 1
