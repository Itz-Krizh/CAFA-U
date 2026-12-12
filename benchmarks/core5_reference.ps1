# Run from PowerShell. The optional -CheckOnly validates the binary set without launching a trial.
[CmdletBinding()]
param(
  [Parameter(Mandatory=$true)][string]$BinaryDir,
  [string]$OutputDir,
  [switch]$CheckOnly
)
$ErrorActionPreference = 'Stop'
$expected = @{
  'cafa-native-control.exe' = '38337F70D2B316DFE3C2C4A70C9A9C0E9E3E5284895228B4045634FBF86C8D1F'
  'libgmp-10.dll' = 'C2567CCF3F410C3411BA7CD4B7BA14F393A0E70A1D0C0593297DF6706B5FBA96'
  'libwinpthread-1.dll' = '94A9A4E2FE27B4BC827A4B209E9DEB4CC3DC34BC025DF06B849144F9D4C588F8'
}
foreach ($name in $expected.Keys) {
  $path = Join-Path $BinaryDir $name
  if ((Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash -ne $expected[$name]) {
    throw "Not the recorded 479.833-second binary set. Mismatch in $name"
  }
}
Write-Output 'All three reference hashes match.'
if ($CheckOnly) { return }
if (!$OutputDir -or (Test-Path -LiteralPath $OutputDir)) { throw 'Specify a new -OutputDir.' }
Add-Type -AssemblyName System.Windows.Forms
if ([System.Windows.Forms.SystemInformation]::PowerStatus.PowerLineStatus.ToString() -ne 'Online') {
  throw 'Connect AC power for the reference run.'
}
if ((powercfg.exe /getactivescheme) -notmatch '381b4222-f694-41f0-9685-ff5bb260df2e') {
  throw 'The reference used the Balanced plan.'
}
python (Join-Path $PSScriptRoot 'core5_native_windows.py') (Join-Path $BinaryDir 'cafa-native-control.exe') (Join-Path $PSScriptRoot 'core5_sub100_development.txt') $OutputDir --threads 8 --high-qos --pair-scale 1 --seconds 650
if ($LASTEXITCODE -ne 0) { throw 'Harness failed.' }
$r = Get-Content -Raw -LiteralPath (Join-Path $OutputDir 'result.json') | ConvertFrom-Json
if ($r.status -ne 'verified' -or !$r.settings.pair_confirmed -or $r.final_sample.power.ac -ne 'online' -or
    @($r.process_samples | Where-Object { $_.power.ac -ne 'online' }).Count -gt 0) {
  throw 'Run failed verification, changed power or used the wrong pair bound. See result.json.'
}
