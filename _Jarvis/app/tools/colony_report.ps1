# The weekly colony report: Jarvis's syncs, the sanity check and Requires
# action, emailed on its own (apart from "Last 7 days' work").
#
#   powershell -File tools/colony_report.ps1                    send it now (the colony list)
#   powershell -File tools/colony_report.ps1 -Test              send it now (the test list)
#   powershell -File tools/colony_report.ps1 -Register          every Friday at 15:00
#   powershell -File tools/colony_report.ps1 -Register -Day Monday -At 08:00
#   Unregister-ScheduledTask -TaskName "Jarvis colony report"  stop it
#
# What it does is tools/colony_report.py. Who it goes to is "colony" (else
# "lab") in %LOCALAPPDATA%\Jarvis\weekly\mail.json, on this computer only.
# What happened is in %LOCALAPPDATA%\Jarvis\colony\report.log. It never commits.
param([switch]$Register, [switch]$Test, [string]$Day = "Friday", [string]$At = "15:00")
$ErrorActionPreference = "Stop"
$name = "Jarvis colony report"
$app = Split-Path -Parent $PSScriptRoot           # _Jarvis\app

if ($Register) {
  $act = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument ('-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $PSCommandPath + '"')
  $when = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $Day -At $At
  # A week the computer was off at the time sends when it is next on, not never.
  $how = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1)
  Register-ScheduledTask -TaskName $name -Action $act -Trigger $when -Settings $how `
    -Description "Builds the colony report (VOS, SoftMouse, netfiles, the Lab Operations schedule) and emails it from barrylabuvm@gmail.com (tools/colony_report.py). Never commits." `
    -Force | Out-Null
  Get-ScheduledTask -TaskName $name | Get-ScheduledTaskInfo | Select-Object TaskName, NextRunTime
  exit 0
}

$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { $py = (Get-Command py -ErrorAction SilentlyContinue).Source }
$args_ = @((Join-Path $PSScriptRoot "colony_report.py"))
if ($Test) { $args_ += "--test" }
Set-Location $app
& $py @args_
exit $LASTEXITCODE
