@echo off
title CBAM AIA1 Updater (server)
cd /d "%~dp0"
if not exist server.env (
  echo Create server.env first: copy server.env.example server.env and set APP_PASSWORD
  pause
  exit /b 1
)
for /f "usebackq eol=# tokens=1,* delims==" %%a in ("server.env") do set "%%a=%%b"
if "%APP_PASSWORD%"=="" goto nopw
if "%APP_PASSWORD%"=="change-me-to-a-long-password" goto nopw
if "%PORT%"=="" set "PORT=8501"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY (
  echo [!] Python was not found. Install Python 3.11+ from https://www.python.org/downloads/
  pause
  exit /b 1
)
if not exist ".venv\installed.ok" (
  if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto fail
  echo ok> ".venv\installed.ok"
)
set "CBAM_SERVER=1"
echo Serving on port %PORT% for other computers: http://%COMPUTERNAME%:%PORT%
".venv\Scripts\python.exe" -m streamlit run app.py --server.address 0.0.0.0 --server.port %PORT% --server.headless true
pause
exit /b 0

:nopw
echo [!] Set APP_PASSWORD in server.env
pause
exit /b 1

:fail
echo [!] Installation failed. Check the internet connection and try again.
pause
exit /b 1
