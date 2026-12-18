@echo off
title CBAM AIA1 Updater
cd /d "%~dp0"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY (
  echo.
  echo [!] Python was not found on this computer.
  echo     Install Python 3.11 or newer from https://www.python.org/downloads/
  echo     Tick "Add python.exe to PATH" during setup, then double-click start.bat again.
  echo.
  pause
  exit /b 1
)

if not exist ".venv\installed.ok" (
  echo First run: installing, please wait a few minutes...
  if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
  if errorlevel 1 goto fail
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto fail
  echo ok> ".venv\installed.ok"
)

echo Opening http://127.0.0.1:8501  - close this window to stop the program.
".venv\Scripts\python.exe" -m streamlit run app.py
pause
exit /b 0

:fail
echo.
echo [!] Installation failed. Check the internet connection and run start.bat again.
pause
exit /b 1
