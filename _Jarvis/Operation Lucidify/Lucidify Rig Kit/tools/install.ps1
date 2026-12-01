# Operation Lucidify: rig install (called by "Install Lucidify on this rig (run once).bat", as administrator).
param([string]$Kit = (Split-Path -Parent $PSScriptRoot))
$ErrorActionPreference = 'Stop'
$dest = 'C:\Lucidify'
# Who may connect to the bridge. The token in token.txt is required as well, so this is a second fence, not the only one.
# Narrow it to the receiver's own address once you know it (the bridge window prints "receiver connected: <ip>").
$remote = @('LocalSubnet', '132.198.0.0/16', '10.0.0.0/8', '172.16.0.0/12')

Write-Output "Copying the kit to $dest ..."
New-Item -ItemType Directory -Force $dest | Out-Null
robocopy (Resolve-Path $Kit).Path $dest /E /NFL /NDL /NJH /NJS /XD __pycache__ | Out-Null

$exe = Join-Path $dest 'bin\LucidifyBridge.exe'
Write-Output "Firewall: allowing $exe inbound on TCP 5150 from $($remote -join ', ') ..."
Get-NetFirewallRule -DisplayName 'Lucidify Bridge (TCP 5150)' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -DisplayName 'Lucidify Bridge (TCP 5150)' -Description 'Operation Lucidify: live NetCom relay to the lab receiver. Remove with Uninstall Lucidify.bat.' `
  -Direction Inbound -Action Allow -Protocol TCP -LocalPort 5150 -Program $exe -Profile Any -RemoteAddress $remote | Out-Null

$lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Lucidify Bridge.lnk'
$sh = New-Object -ComObject WScript.Shell
$s = $sh.CreateShortcut($lnk)
$s.TargetPath = Join-Path $dest 'Start Lucidify Bridge.bat'
$s.WorkingDirectory = $dest
$s.WindowStyle = 7          # minimized
$s.Description = 'Start the Lucidify NetCom bridge (Cheetah must be running)'
$s.Save()

$ip = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceAlias -eq 'Ethernet' }).IPAddress
Write-Output ""
Write-Output "Done. Installed to $dest; desktop shortcut 'Lucidify Bridge'."
Write-Output "This rig's lab address: $ip  (the receiver connects to $ip`:5150)"
