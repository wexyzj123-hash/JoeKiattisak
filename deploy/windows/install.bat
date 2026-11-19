@echo off
chcp 65001 >nul
setlocal
set "PYTHONUTF8=1"
cd /d "%~dp0"
title AIAT Safety - Install
echo ============================================================
echo  AIAT Safety + Hub  -  ติดตั้ง (Install)
echo ============================================================

rem ---- 1) หา Python 3.10+ ----
set "PY="
where py >nul 2>nul && py -3 -c "import sys;sys.exit(0 if sys.version_info>=(3,10) else 1)" >nul 2>nul && set "PY=py -3"
if defined PY goto :py_ok
where python >nul 2>nul && python -c "import sys;sys.exit(0 if sys.version_info>=(3,10) else 1)" >nul 2>nul && set "PY=python"
if defined PY goto :py_ok
echo [!] ไม่พบ Python 3.10 ขึ้นไป - กำลังลองติดตั้งด้วย winget ...
where winget >nul 2>nul && winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
echo.
echo ถ้าติดตั้ง Python เสร็จแล้ว ให้ปิดหน้าต่างนี้ แล้วดับเบิลคลิก install.bat ใหม่อีกครั้ง
echo ถ้ายังไม่มี Python: โหลดที่ https://www.python.org/downloads/ โดยติ๊ก Add python.exe to PATH
pause
exit /b 1

:py_ok
echo [OK] ใช้ Python: %PY%

rem ---- 2) สร้าง virtual environment และติดตั้งไลบรารี ----
if exist ".venv\Scripts\python.exe" goto :venv_ok
echo กำลังสร้าง .venv ...
%PY% -m venv .venv || goto :fail
:venv_ok
echo กำลังติดตั้งไลบรารี - ต้องต่ออินเทอร์เน็ต ...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :fail
".venv\Scripts\python.exe" tools\service.py markdeps

rem ---- 3) สร้าง .env (ความลับสุ่ม + ที่อยู่ + พอร์ต) ----
if exist ".env" goto :env_done
echo.
echo ที่อยู่ที่ผู้ใช้จะเปิดเว็บ: ถ้าใช้เครื่องนี้เครื่องเดียวกด Enter
echo ถ้าเปิดจากเครื่องอื่นในบริษัท ให้พิมพ์ชื่อเครื่อง หรือ IP ของเซิร์ฟเวอร์นี้ เช่น 192.168.1.10
set "HOSTNAME_IN="
set /p HOSTNAME_IN=ที่อยู่เซิร์ฟเวอร์ [localhost]: 
echo.
echo ตรวจหาพอร์ตว่าง (ไม่ชนกับระบบอื่นบนเครื่อง เช่น E-Checksheet / UTCMMS) ...
for /f %%p in ('".venv\Scripts\python.exe" tools\ports.py suggest 5000') do set "SUG_H=%%p"
set "HUBP="
set /p HUBP=พอร์ตของ Hub [%SUG_H%]: 
if "%HUBP%"=="" set "HUBP=%SUG_H%"
for /f %%p in ('".venv\Scripts\python.exe" tools\ports.py suggest 5200 %HUBP%') do set "SUG_S=%%p"
set "SAFP="
set /p SAFP=พอร์ตของ Safety [%SUG_S%]: 
if "%SAFP%"=="" set "SAFP=%SUG_S%"
for /f %%p in ('".venv\Scripts\python.exe" tools\ports.py suggest 5300 %HUBP% %SAFP%') do set "SUG_E=%%p"
set "ENVP="
set /p ENVP=พอร์ตของ Environment Store [%SUG_E%]: 
if "%ENVP%"=="" set "ENVP=%SUG_E%"
echo.
echo ปุ่มบน Hub สำหรับเปิดระบบเดิม - ใส่ที่อยู่เต็ม เช่น http://192.168.133.129:5000/ หรือกด Enter เพื่อข้าม (เพิ่มทีหลังได้ที่ Hub ทะเบียนระบบ)
set "UTU="
set /p UTU=ที่อยู่ UT CMMS: 
set "ECU="
set /p ECU=ที่อยู่ E-Checksheet: 
".venv\Scripts\python.exe" tools\make_env.py "%HOSTNAME_IN%" %HUBP% %SAFP% "%UTU%" "%ECU%" %ENVP% || goto :fail
:env_done

rem ---- 4) โฟลเดอร์ข้อมูลและสำรอง ----
if not exist "hub\data" mkdir "hub\data"
if not exist "safety\data" mkdir "safety\data"
if not exist "envstore\data" mkdir "envstore\data"
if not exist "backup" mkdir "backup"

rem ---- 5) ตรวจว่าเปิดระบบได้ (โหลดแอปทั้งสามตัว) ----
".venv\Scripts\python.exe" tools\selfcheck.py || goto :fail

for /f "tokens=1,2,3" %%a in ('".venv\Scripts\python.exe" tools\ports.py show') do (set "HUB_PORT=%%a" & set "SAFETY_PORT=%%b" & set "ENV_PORT=%%c")
net session >nul 2>nul || goto :fw_hint
call "%~dp0firewall.bat" quiet
goto :fw_done
:fw_hint
echo.
echo [!] เครื่องอื่นในวง LAN จะเปิดไม่ได้ถ้าไฟร์วอลล์ยังบล็อกพอร์ต %HUB_PORT% %SAFETY_PORT% %ENV_PORT% - คลิกขวา firewall.bat แล้วเลือก Run as administrator (ทำครั้งเดียว)
:fw_done
echo.
echo ============================================================
echo  ติดตั้งเสร็จแล้ว  (Hub พอร์ต %HUB_PORT% / Safety พอร์ต %SAFETY_PORT% / Environment Store พอร์ต %ENV_PORT%)
echo   1) ดับเบิลคลิก start.bat เพื่อเปิดระบบ (ทำงานเบื้องหลัง ไม่มีหน้าต่างค้าง)
echo   2) กดไทล์ Safety ที่หน้า Hub (ครั้งแรกจะพาไปหน้าสร้างผู้ดูแลระบบคนแรกของ Safety)
echo   3) ทำตามรายการตรวจสอบใน docs\DEPLOY.md
echo  ให้เปิดระบบอัตโนมัติเมื่อเปิดเครื่อง: คลิกขวา autostart.bat แล้วเลือก Run as administrator
echo  อัปเดตเวอร์ชันภายหลัง: แตก Zip ใหม่ทับ แล้วดับเบิลคลิก RestartPortal.bat (ไม่ต้องรัน install.bat อีก)
echo  เปลี่ยนพอร์ตภายหลัง: แก้ HUB_PORT / SAFETY_PORT / ENV_PORT / HUB_URL / SAFETY_URL / ENVSTORE_URL ใน .env
echo ============================================================
pause
exit /b 0

:fail
echo.
echo [X] ติดตั้งไม่สำเร็จ - ดูข้อความด้านบน แล้วลองใหม่ (ตรวจอินเทอร์เน็ต/สิทธิ์โฟลเดอร์)
pause
exit /b 1
