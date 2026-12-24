@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.9+ not found. Install Python and enable Add Python to PATH.
  pause
  exit /b 1
)
python windows_control_center.py
if errorlevel 1 pause
