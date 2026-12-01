@echo off
rem Removes what the installer added: the firewall rule, the desktop shortcut and C:\Lucidify.
net session >nul 2>&1
if errorlevel 1 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
taskkill /IM LucidifyBridge.exe /F >nul 2>&1
powershell -NoProfile -Command "Get-NetFirewallRule -DisplayName 'Lucidify Bridge (TCP 5150)' -ErrorAction SilentlyContinue | Remove-NetFirewallRule; Remove-Item ([IO.Path]::Combine([Environment]::GetFolderPath('Desktop'),'Lucidify Bridge.lnk')) -ErrorAction SilentlyContinue"
cd /d C:\
rmdir /s /q C:\Lucidify
echo Lucidify removed.
pause
