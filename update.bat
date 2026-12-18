@echo off
cd /d "%~dp0"
if exist ".venv\installed.ok" del ".venv\installed.ok"
echo Reinstalling libraries...
call start.bat
