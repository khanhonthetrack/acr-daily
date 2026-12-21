# Builds "ACR Daily PLAY.exe" next to this script with the C# compiler that comes with Windows (.NET Framework 4).
$ErrorActionPreference = 'Stop'
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$out = Join-Path $PSScriptRoot 'ACR Daily PLAY.exe'
$icon = Join-Path $PSScriptRoot '..\..\client\acr_daily\icon.ico'
$opts = @('/nologo', '/target:winexe', '/optimize+', "/out:$out")
if (Test-Path $icon) { $opts += "/win32icon:$((Resolve-Path $icon).Path)" }
& $csc @opts (Join-Path $PSScriptRoot 'AcrDailyPlay.cs')
if ($LASTEXITCODE) { throw "csc failed ($LASTEXITCODE)" }
Write-Output "built $out"
