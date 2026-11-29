# Builds LucidifyBridge.exe (x86) with the C# compiler that ships with .NET Framework 4.x. Nothing to install.
#   powershell -ExecutionPolicy Bypass -File receiver\build.ps1 [-NetComDir <folder holding MNetComClient3.dll>]
# Output: receiver\bin\LucidifyBridge.exe plus copies of the two Neuralynx NetCom DLLs it loads at run time.
param([string]$NetComDir = 'C:\Program Files\Neuralynx\Cheetah\Resources\NeuralynxFirmwareUpdater')
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$bin = Join-Path $here 'bin'
New-Item -ItemType Directory -Force $bin | Out-Null
foreach ($d in 'MNetComClient3.dll', 'NetComClient3.dll') {
  $src = Join-Path $NetComDir $d
  if (-not (Test-Path $src)) { throw "missing $src (copy the two NetCom DLLs next to build.ps1 and pass -NetComDir)" }
  Copy-Item $src (Join-Path $bin $d) -Force
}
$csc = Join-Path $env:windir 'Microsoft.NET\Framework\v4.0.30319\csc.exe'
& $csc /nologo /optimize+ /platform:x86 /target:exe /out:"$bin\LucidifyBridge.exe" /r:"$bin\MNetComClient3.dll" "$here\LucidifyBridge.cs"
if ($LASTEXITCODE -ne 0) { throw "csc failed ($LASTEXITCODE)" }
Write-Output "built $bin\LucidifyBridge.exe"
