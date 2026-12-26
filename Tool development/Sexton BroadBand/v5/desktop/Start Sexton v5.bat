@echo off
setlocal
cd /d "%~dp0"
set "PY=%USERPROFILE%\miniconda3\python.exe"
if exist "%PY%" (
  "%PY%" -B sexton5.py studio --open
) else (
  py -3 -B sexton5.py studio --open
)
if errorlevel 1 pause
