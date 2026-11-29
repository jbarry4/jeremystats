# Operation Lucidify: read-only survey of the rig computer.
#
#   powershell -ExecutionPolicy Bypass -File tools\survey.ps1
#
# Reads only. Writes one text file next to this folder: survey_<computer>_<date>.txt
# Light on purpose: no full-disk search, shallow folder walks, and it runs at below-normal priority.
# Windows PowerShell 5.1 compatible.

$ErrorActionPreference = 'SilentlyContinue'
try { (Get-Process -Id $PID).PriorityClass = 'BelowNormal' } catch {}

$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path $root ("survey_{0}_{1}.txt" -f $env:COMPUTERNAME, (Get-Date -Format 'yyyy-MM-dd_HHmm'))
function Section($t) { "`r`n==== $t ====" | Out-File $out -Append -Encoding utf8 }
function Put($x) { ($x | Out-String -Width 220) | Out-File $out -Append -Encoding utf8 }

"Operation Lucidify survey  $(Get-Date)  on $env:COMPUTERNAME" | Out-File $out -Encoding utf8

Section 'Computer'
Put (Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, OSArchitecture, LastBootUpTime,
     @{n='RAM_GB';e={[math]::Round($_.TotalVisibleMemorySize/1MB,1)}}, @{n='FreeRAM_GB';e={[math]::Round($_.FreePhysicalMemory/1MB,1)}})
Put (Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors, MaxClockSpeed)
Put (Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | Select-Object DeviceID, VolumeName,
     @{n='SizeGB';e={[math]::Round($_.Size/1GB)}}, @{n='FreeGB';e={[math]::Round($_.FreeSpace/1GB)}})
Put (Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer, Model, Domain)

Section 'Load now (CPU %, top processes)'
Put (Get-Counter '\Processor(_Total)\% Processor Time' -SampleInterval 1 -MaxSamples 3 | ForEach-Object { $_.CounterSamples.CookedValue })
Put (Get-Process | Sort-Object CPU -Descending | Select-Object -First 12 Name, Id, CPU, @{n='WS_MB';e={[math]::Round($_.WorkingSet64/1MB)}})

Section 'Network adapters'
Put (Get-NetAdapter | Select-Object Name, InterfaceDescription, Status, LinkSpeed, MacAddress)
Put (Get-NetIPAddress -AddressFamily IPv4 | Select-Object InterfaceAlias, IPAddress, PrefixLength)
Put (Get-NetRoute -AddressFamily IPv4 | Where-Object { $_.DestinationPrefix -eq '0.0.0.0/0' } | Select-Object InterfaceAlias, NextHop)
Put (Get-NetConnectionProfile | Select-Object InterfaceAlias, NetworkCategory, IPv4Connectivity)

Section 'Firewall'
Put (Get-NetFirewallProfile | Select-Object Name, Enabled, DefaultInboundAction)
Put (Get-NetFirewallRule -Enabled True -Direction Inbound | Where-Object { $_.DisplayName -match 'Neuralynx|Cheetah|NetCom|Lucidify|SMB|File and Printer' } |
     Select-Object DisplayName, Action, Profile)

Section 'Listening TCP ports (with process)'
$procs = @{}; Get-Process | ForEach-Object { $procs[$_.Id] = $_.Name }
Put (Get-NetTCPConnection -State Listen | Sort-Object LocalPort | Select-Object LocalAddress, LocalPort, @{n='Process';e={$procs[[int]$_.OwningProcess]}})
Section 'UDP endpoints (with process)'
Put (Get-NetUDPEndpoint | Sort-Object LocalPort | Select-Object LocalAddress, LocalPort, @{n='Process';e={$procs[[int]$_.OwningProcess]}} | Select-Object -First 60)

Section 'Neuralynx / Cheetah software (registry)'
$keys = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
Put (Get-ItemProperty $keys | Where-Object { $_.DisplayName -match 'Neuralynx|Cheetah|NetCom|Pegasus|MATLAB|Python|Spike' } |
     Select-Object DisplayName, DisplayVersion, InstallLocation, Publisher)

Section 'Neuralynx folders (shallow)'
$cands = @('C:\Program Files\Neuralynx', 'C:\Program Files (x86)\Neuralynx', 'C:\Neuralynx', 'C:\CheetahData', 'D:\CheetahData',
           "$env:PUBLIC\Documents\Neuralynx", "$env:USERPROFILE\Documents\Neuralynx")
foreach ($c in $cands) {
  if (Test-Path $c) {
    "--- $c" | Out-File $out -Append -Encoding utf8
    Put (Get-ChildItem $c -Recurse -Depth 2 | Select-Object FullName, Length, LastWriteTime | Select-Object -First 200)
  }
}

Section 'Cheetah configuration files (*.cfg, shallow, newest first)'
$cfgRoots = @('C:\Program Files\Neuralynx', 'C:\Program Files (x86)\Neuralynx', 'C:\Neuralynx', 'C:\CheetahData', 'D:\CheetahData') | Where-Object { Test-Path $_ }
Put (Get-ChildItem $cfgRoots -Recurse -Depth 4 -Filter *.cfg | Sort-Object LastWriteTime -Descending |
     Select-Object FullName, LastWriteTime -First 40)

Section 'NetCom pieces on disk (shallow)'
Put (Get-ChildItem $cfgRoots -Recurse -Depth 4 -Include *NetCom*, *Router* | Select-Object FullName -First 40)

Section 'Running Neuralynx processes'
Put (Get-Process | Where-Object { $_.Name -match 'Cheetah|NetCom|Router|Neuralynx|Pegasus' } | Select-Object Name, Id, Path, CPU)

Section 'Python / MATLAB on PATH'
foreach ($n in 'python', 'py', 'python3', 'matlab') { $c = Get-Command $n; if ($c) { Put "$n -> $($c.Source)" } }

Section 'Newest session folders (CheetahLogFile.txt, shallow on each data drive)'
foreach ($d in (Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3").DeviceID) {
  Put (Get-ChildItem "$d\" -Recurse -Depth 5 -Filter CheetahLogFile.txt | Sort-Object LastWriteTime -Descending |
       Select-Object FullName, LastWriteTime -First 5)
}

Section 'SMB shares'
Put (Get-SmbShare | Select-Object Name, Path, Description)

"`r`nDone $(Get-Date). Read the file, then look further by hand." | Out-File $out -Append -Encoding utf8
Write-Output "Survey written to $out"
