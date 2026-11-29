@echo off
rem Can this computer reach the rig's bridge? (TCP 5150 on the address in lucidify.json)
cd /d "%~dp0"
powershell -NoProfile -Command "$c = Get-Content lucidify.json -Raw | ConvertFrom-Json; Write-Output ('Testing ' + $c.rig_host + ':' + $c.rig_port + ' ...'); $r = Test-NetConnection $c.rig_host -Port $c.rig_port -WarningAction SilentlyContinue; if ($r.TcpTestSucceeded) { 'OK: the rig bridge is reachable.' } else { 'NOT reachable. Is the bridge running on the rig, and is this computer on the UVM network (lab wired LAN, UVM Wi-Fi, or the UVM VPN)?' }"
pause
