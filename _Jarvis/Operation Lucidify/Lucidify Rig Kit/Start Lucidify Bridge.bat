@echo off
rem Operation Lucidify: relays Cheetah's live NetCom stream (CSC1-64 + events) to the Lucidify Beta receiver.
rem Start Cheetah first (H3 config). Close this window, or run "Stop Lucidify Bridge.bat", to stop.
title Lucidify Bridge
cd /d "%~dp0"
set /p TOKEN=<token.txt
:loop
tasklist /FI "IMAGENAME eq Cheetah.exe" | find /I "Cheetah.exe" >nul
if errorlevel 1 (
  echo %time%  Cheetah is not running. Waiting for it ... ^(close this window to give up^)
  timeout /t 15 >nul
  goto loop
)
bin\LucidifyBridge.exe --server localhost --channels 1-64 --events --allow-recording --listen 0.0.0.0:5150 --token %TOKEN% --priority belownormal --stats 30
echo %time%  The bridge stopped (code %errorlevel%). Starting again in 10 s; close this window to stop for good.
timeout /t 10 >nul
goto loop
