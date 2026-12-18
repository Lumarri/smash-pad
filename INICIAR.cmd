@echo off
setlocal
cd /d "%~dp0"
if exist "SmashPad.exe" (
  if /I "%~1"=="--console" (
    "SmashPad-Consola.exe" --console
  ) else (
    start "" "SmashPad.exe"
  )
  exit /b
)
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 goto error
)
".venv\Scripts\python.exe" -c "import aiohttp, qrcode" >nul 2>&1
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto error
)
if /I "%~1"=="--console" (
  ".venv\Scripts\python.exe" launcher.py --console
  if errorlevel 1 goto error
) else (
  start "" ".venv\Scripts\pythonw.exe" "%~dp0launcher.py"
  if errorlevel 1 goto error
)
exit /b 0
:error
echo No se pudo iniciar Smash Pad. Revisa el mensaje anterior.
pause
exit /b 1
