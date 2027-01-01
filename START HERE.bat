@echo off
rem Works in the release zip (next to app.pyw) and in the project folder (next to build.py).
cd /d "%~dp0"
set "PY="
set "PYW="
py -3 --version >nul 2>&1
if not errorlevel 1 set "PY=py -3"
if not errorlevel 1 set "PYW=pyw -3"
if defined PY goto found
python --version >nul 2>&1
if errorlevel 1 goto nopython
set "PY=python"
set "PYW=pythonw"
:found
if exist "app.pyw" goto release
if exist "build.py" goto project
echo The app file is missing. Get lyric-corner-app.zip from
echo https://github.com/voodoovampire/lyric-corner/releases/latest
echo then right-click it, choose Extract All, and open START HERE from the new folder.
pause
exit /b 1
:release
start "" %PYW% "app.pyw"
exit /b 0
:project
%PY% build.py
if errorlevel 1 goto failed
start "" %PYW% "dist\Lyric Corner.pyw"
exit /b 0
:failed
echo The app could not be built. The reason is shown above.
pause
exit /b 1
:nopython
echo Python is not installed. Get it from https://www.python.org/downloads/
echo Then open START HERE again.
pause
exit /b 1
