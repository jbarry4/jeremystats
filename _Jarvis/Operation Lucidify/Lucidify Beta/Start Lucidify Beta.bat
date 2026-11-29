@echo off
rem Lucidify Beta: starts the live receiver and opens it in the browser (http://127.0.0.1:8770).
rem Close this window to stop it.
title Lucidify Beta
cd /d "%~dp0"
start "" http://127.0.0.1:8770/
where python >nul 2>&1
if errorlevel 1 (py -3 lucidify_live.py) else (python lucidify_live.py)
echo.
echo Lucidify Beta stopped.
pause
