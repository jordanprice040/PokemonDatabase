@echo off
rem Double-click this file to start the app. Closing the window stops it.
setlocal
title Oddbinder
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\exact-card-finder\venv\Scripts\python.exe"
if not exist "%PY%" goto noenv

rem Exit code 0: the app is already running. 3: another program answers on its address. 1: nothing is there.
"%PY%" -c "import socket,sys,urllib.request as u; s=socket.socket(); s.settimeout(2); s.connect_ex(('127.0.0.1',8765)) and sys.exit(1); s.close(); r=u.build_opener(u.ProxyHandler({})).open('http://127.0.0.1:8765/',timeout=10).read(); sys.exit(0 if b'<title>Oddbinder' in r else 3)" 2>nul
set "STATE=%ERRORLEVEL%"
if "%STATE%"=="0" goto running
if "%STATE%"=="3" goto taken

echo Starting the app. Your browser opens when it is ready.
echo Keep this window open while you use it. Close it to stop the app.
echo.
"%PY%" app.py
echo.
echo The app has stopped. If you did not stop it yourself, the reason is above.
goto wait

:running
echo The app is already running. Opening it in your browser.
start "" "http://127.0.0.1:8765"
exit /b 0

:taken
echo Another program is using the app's address, http://127.0.0.1:8765.
echo Close that program, then try again.
goto wait

:noenv
echo The app's Python environment was not found here:
echo   %PY%
echo Set it up once with the steps under "Run it (Windows)" in README.md, then try again.

:wait
echo.
pause
