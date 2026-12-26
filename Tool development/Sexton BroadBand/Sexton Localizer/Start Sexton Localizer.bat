@echo off
rem Sexton Localizer: starts the local server and opens it in the browser (http://127.0.0.1:8771).
rem Close this window to stop it.
title Sexton Localizer
cd /d "%~dp0"
set PY=
if exist "%USERPROFILE%\miniconda3\python.exe" set PY="%USERPROFILE%\miniconda3\python.exe"
if not defined PY if exist "%USERPROFILE%\anaconda3\python.exe" set PY="%USERPROFILE%\anaconda3\python.exe"
if not defined PY (where python >nul 2>&1 && set PY=python)
if not defined PY (echo No Python found. Install Miniconda, then: pip install numpy scipy scikit-learn matplotlib torch & pause & exit /b 1)
%PY% -c "import torch, scipy, sklearn, matplotlib" 2>nul
if errorlevel 1 (
  echo This Python is missing torch, scipy, scikit-learn or matplotlib.
  echo Install them once with:  %PY% -m pip install numpy scipy scikit-learn matplotlib torch --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple
  pause
  exit /b 1
)
%PY% server.py --open
echo.
echo Sexton Localizer stopped.
pause
