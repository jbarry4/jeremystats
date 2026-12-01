# Operation Lucidify: is the bridge set up and running on this rig? Read-only.
$ok = { param($b) if ($b) { 'OK ' } else { '-- ' } }
$cheetah = Get-Process Cheetah -ErrorAction SilentlyContinue
$bridge = Get-Process LucidifyBridge -ErrorAction SilentlyContinue
$rule = Get-NetFirewallRule -DisplayName 'Lucidify Bridge (TCP 5150)' -ErrorAction SilentlyContinue
$listen = Get-NetTCPConnection -LocalPort 5150 -State Listen -ErrorAction SilentlyContinue
$peers = Get-NetTCPConnection -LocalPort 5150 -State Established -ErrorAction SilentlyContinue
"{0}Cheetah running" -f (& $ok $cheetah)
"{0}Bridge running{1}" -f (& $ok $bridge), $(if ($bridge) { " (pid $($bridge.Id), $([math]::Round($bridge.WorkingSet64/1MB)) MB)" } else { '' })
"{0}Firewall rule{1}" -f (& $ok $rule), $(if ($rule) { ': ' + (($rule | Get-NetFirewallAddressFilter).RemoteAddress -join ', ') } else { ' missing: run the installer' })
"{0}Listening on 5150{1}" -f (& $ok $listen), $(if ($listen) { ' (' + ($listen.LocalAddress -join ', ') + ')' } else { '' })
"   Receivers connected: " + $(if ($peers) { ($peers | ForEach-Object { $_.RemoteAddress }) -join ', ' } else { 'none' })
"   This rig's addresses: " + ((Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '127.*' } | ForEach-Object { "$($_.InterfaceAlias)=$($_.IPAddress)" }) -join '  ')
$cpu = (Get-Counter '\Processor(_Total)\% Processor Time' -SampleInterval 1 -MaxSamples 2).CounterSamples | Measure-Object CookedValue -Average
"   Machine CPU now: {0:N0}%   free RAM: {1:N1} GB" -f $cpu.Average, ((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB)
