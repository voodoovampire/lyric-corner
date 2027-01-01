@echo off
cd /d "%~dp0"
if not exist "app.pyw" (
  echo Please extract the zip first: right-click it and choose Extract All.
  echo Then open START HERE from the extracted folder.
  pause
  exit /b 1
)
py -3 --version >nul 2>&1
if not errorlevel 1 (
  start "" pyw -3 "app.pyw"
  exit /b 0
)
python --version >nul 2>&1
if not errorlevel 1 (
  start "" pythonw "app.pyw"
  exit /b 0
)
echo Python is not installed. Get it from https://www.python.org/downloads/
echo Then open START HERE again.
pause
exit /b 1
