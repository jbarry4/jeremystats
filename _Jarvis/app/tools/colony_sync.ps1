# Jarvis's daily colony sync: VOS and SoftMouse onto the Lab Operations schedule.
#
#   powershell -File tools/colony_sync.ps1                      sync now
#   powershell -File tools/colony_sync.ps1 -Register            every day at 07:30
#   powershell -File tools/colony_sync.ps1 -Register -At 06:00
#   Unregister-ScheduledTask -TaskName "Jarvis colony sync"     stop it
#
# What it does is tools/colony_sync.py. The sign-ins and the sheet's secret
# are on this computer only (%LOCALAPPDATA%\Jarvis). Log:
# %LOCALAPPDATA%\Jarvis\colony_sync.log. It never commits.
param([switch]$Register, [string]$At = "07:30")
$ErrorActionPreference = "Stop"
$name = "Jarvis colony sync"
$app = Split-Path -Parent $PSScriptRoot           # _Jarvis\app

if ($Register) {
  $act = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument ('-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $PSCommandPath + '"')
  $when = New-ScheduledTaskTrigger -Daily -At $At
  # A day the computer was off syncs when it is next on, not never.
  $how = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
  Register-ScheduledTask -TaskName $name -Action $act -Trigger $when -Settings $how `
    -Description "Syncs VOS and SoftMouse onto the Lab Operations schedule (tools/colony_sync.py). Never commits." `
    -Force | Out-Null
  Get-ScheduledTask -TaskName $name | Get-ScheduledTaskInfo | Select-Object TaskName, NextRunTime
  exit 0
}

$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { $py = (Get-Command py -ErrorAction SilentlyContinue).Source }
Set-Location $app
& $py (Join-Path $PSScriptRoot "colony_sync.py")
exit $LASTEXITCODE
