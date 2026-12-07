@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Story Engine

where python >nul 2>nul
if errorlevel 1 (
  echo Python is not installed. Get it from https://www.python.org/downloads/ and tick "Add to PATH".
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo First run: setting things up, this takes a minute...
  python -m venv .venv || (echo Could not create .venv & pause & exit /b 1)
  ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || (echo Install failed & pause & exit /b 1)
)

echo.
echo   Story Engine opens in your browser at http://127.0.0.1:5000
echo   Keep this window open while you use it. Close it to stop.
echo.
".venv\Scripts\python.exe" "%~dp0app.py"
pause
