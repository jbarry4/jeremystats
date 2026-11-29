@echo off
rem Operation Lucidify: installs the NetCom bridge on the rig PC. Run once. Asks for administrator rights (firewall).
rem What it does: copies this kit to C:\Lucidify, allows LucidifyBridge.exe inbound on TCP 5150 from the lab network,
rem and puts a "Lucidify Bridge" shortcut on the desktop. It does not touch Cheetah or its configuration.
net session >nul 2>&1
if errorlevel 1 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\install.ps1" -Kit "%~dp0."
pause
