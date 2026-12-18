@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv (
  echo กำลังติดตั้งครั้งแรก...
  py -3 -m venv .venv || python -m venv .venv
  call .venv\Scripts\activate.bat
  python -m pip install --upgrade pip
  pip install -r requirements.txt
) else (
  call .venv\Scripts\activate.bat
)
streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
pause
