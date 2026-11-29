@echo off
taskkill /IM LucidifyBridge.exe /F >nul 2>&1 && echo Lucidify Bridge stopped. || echo Lucidify Bridge was not running.
timeout /t 3 >nul
