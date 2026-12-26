@echo off
setlocal
cd /d "%~dp0"
set "PY=%USERPROFILE%\miniconda3\python.exe"
if exist "%PY%" (
  "%PY%" -B studio.py --open
) else (
  py -3 -B studio.py --open
)
if errorlevel 1 pause
