# Samples CPU every -Every seconds for -Seconds: whole machine, and Cheetah / LucidifyBridge / python separately.
#   powershell -ExecutionPolicy Bypass -File receiver\cpu_sampler.ps1 -Seconds 60 -Out cpu.csv
# Per-process % is of the whole machine (all cores = 100%), like Task Manager.
param([int]$Seconds = 20, [double]$Every = 2, [string]$Out = '')
try { (Get-Process -Id $PID).PriorityClass = 'BelowNormal' } catch {}
$cores = [Environment]::ProcessorCount
$names = 'Cheetah', 'LucidifyBridge', 'python'
function Snap { $h = @{}; foreach ($n in $names) { $h[$n] = (Get-Process -Name $n -ErrorAction SilentlyContinue | Measure-Object -Property TotalProcessorTime -Sum).Sum }; $h }
function Ms($ts) { if ($ts -eq $null) { 0 } else { [double]$ts } }
$rows = @()
$prev = @{}; foreach ($n in $names) { $p = Get-Process -Name $n -ErrorAction SilentlyContinue; $prev[$n] = ($p | ForEach-Object { $_.TotalProcessorTime.TotalMilliseconds } | Measure-Object -Sum).Sum }
$t0 = Get-Date; $tp = $t0
while (((Get-Date) - $t0).TotalSeconds -lt $Seconds) {
  $tot = (Get-Counter '\Processor(_Total)\% Processor Time' -SampleInterval ([int][math]::Max(1, $Every)) -MaxSamples 1).CounterSamples[0].CookedValue
  $now = Get-Date; $dt = ($now - $tp).TotalMilliseconds; $tp = $now
  $row = [ordered]@{ t = [math]::Round(($now - $t0).TotalSeconds, 1); total = [math]::Round($tot, 1) }
  foreach ($n in $names) {
    $cur = (Get-Process -Name $n -ErrorAction SilentlyContinue | ForEach-Object { $_.TotalProcessorTime.TotalMilliseconds } | Measure-Object -Sum).Sum
    if ($cur -eq $null) { $cur = 0 }; if ($prev[$n] -eq $null) { $prev[$n] = $cur }
    $row[$n] = [math]::Round(($cur - $prev[$n]) / $dt / $cores * 100, 1); $prev[$n] = $cur
  }
  $rows += [pscustomobject]$row
}
if ($Out) { $rows | Export-Csv -NoTypeInformation -Path $Out }
$rows | Format-Table -AutoSize | Out-String
'mean: ' + (($rows | Measure-Object total, Cheetah, LucidifyBridge, python -Average) | ForEach-Object { '{0}={1:F1}%' -f $_.Property, $_.Average }) -join '  '
'Cheetah RAM MB: ' + [math]::Round(((Get-Process Cheetah -ErrorAction SilentlyContinue).WorkingSet64 | Measure-Object -Sum).Sum / 1MB) + '   free RAM GB: ' + [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB, 2)
