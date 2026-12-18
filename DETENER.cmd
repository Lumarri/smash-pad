@echo off
setlocal
cd /d "%~dp0"
if exist "SmashPad-Consola.exe" (
  "SmashPad-Consola.exe" --stop
) else (
  ".venv\Scripts\python.exe" launcher.py --stop
)
pause
