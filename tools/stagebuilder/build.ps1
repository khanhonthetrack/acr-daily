# Makes the stage builder the app downloads (client/acr_daily/tcstage.py, BUILDER): acr-ref and acr-additive with .NET in
# them (nothing to install), retoc, their config and licences -> <Out>\ and <Out>.zip, with its size and SHA-256.
#   powershell -File tools\stagebuilder\build.ps1 -Out D:\stage-builder -Retoc <retoc.exe v0.1.5>  [-Dotnet <dotnet.exe>]
# Never in it: Oodle's library (each PC fetches its own: retoc and CUE4Parse do) and anything of the game's.
param([Parameter(Mandatory)][string]$Out, [Parameter(Mandatory)][string]$Retoc, [string]$Dotnet = 'dotnet')
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
if ((Get-FileHash $Retoc).Hash -ne 'D8266AE6F145F3212D257D499FB671D9A8F75615E58BDB8DC204806AE08D1801') { throw 'not the retoc.exe this was checked with (v0.1.5)' }
if ((Test-Path $Out) -and (Get-ChildItem $Out)) { throw "$Out isn't empty" }
New-Item -ItemType Directory -Force $Out, "$Out\bin", "$Out\licences" | Out-Null
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('stagebuilder-' + [guid]::NewGuid().ToString('N'))
foreach ($p in @(@('acr-ref', 'AcrRef'), @('acr-additive', 'AcrAdditive'))) {
    & $Dotnet publish "$here\tools\$($p[0])\$($p[1]).csproj" -c Release -r win-x64 --self-contained true -p:DebugType=none -p:SatelliteResourceLanguages=en `
        --artifacts-path $tmp -o "$tmp\$($p[0])" --nologo -v q
    if ($LASTEXITCODE) { throw "$($p[0]) doesn't build" }
    # (one folder for both: the same .NET and libraries)
    Copy-Item "$tmp\$($p[0])\*" "$Out\bin" -Recurse -Force
}
Copy-Item $Retoc "$Out\retoc.exe"
Copy-Item "$here\config" $Out -Recurse
Copy-Item "$here\LICENSE-MIT", "$here\LICENSE-APACHE", "$here\THIRD_PARTY_NOTICES.md", "$here\VERSION" "$Out\licences"
# (CUE4Parse's NOTICE goes with its library: https://raw.githubusercontent.com/FabianFG/CUE4Parse/master/NOTICE, saved as below)
$notice = "$here\CUE4PARSE-NOTICE.txt"
if (Test-Path $notice) { Copy-Item $notice "$Out\licences" } else { Write-Warning 'CUE4PARSE-NOTICE.txt is missing: only for a test on this PC, not to be published' }
Get-ChildItem $Out -Recurse -File | Where-Object Name -match '^(oo2core|oodle-data).*\.dll$' | Remove-Item
Remove-Item $tmp -Recurse -Force
Compress-Archive "$Out\*" "$Out.zip" -CompressionLevel Optimal -Force
$z = Get-Item "$Out.zip"
"zip: $($z.FullName)"; "size: $($z.Length)"; "sha256: $((Get-FileHash $z).Hash.ToLower())"
