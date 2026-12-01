# Rebuilds bin\LucidifyBridge.exe (x86) with the C# compiler that ships with .NET Framework 4.x. Nothing to install.
#   powershell -ExecutionPolicy Bypass -File src\build.ps1
# The two Neuralynx NetCom DLLs it compiles against are already in bin\ (copies of the ones in
# C:\Program Files\Neuralynx\Cheetah\Resources\NeuralynxFirmwareUpdater\). You only need this if you change the source.
$ErrorActionPreference = 'Stop'
$bin = Join-Path (Split-Path -Parent $PSScriptRoot) 'bin'
foreach ($d in 'MNetComClient3.dll', 'NetComClient3.dll') {
  if (-not (Test-Path (Join-Path $bin $d))) {
    Copy-Item (Join-Path 'C:\Program Files\Neuralynx\Cheetah\Resources\NeuralynxFirmwareUpdater' $d) (Join-Path $bin $d)
  }
}
$csc = Join-Path $env:windir 'Microsoft.NET\Framework\v4.0.30319\csc.exe'
& $csc /nologo /optimize+ /platform:x86 /target:exe /out:"$bin\LucidifyBridge.exe" /r:"$bin\MNetComClient3.dll" "$PSScriptRoot\LucidifyBridge.cs"
if ($LASTEXITCODE -ne 0) { throw "csc failed ($LASTEXITCODE)" }
Write-Output "built $bin\LucidifyBridge.exe"
