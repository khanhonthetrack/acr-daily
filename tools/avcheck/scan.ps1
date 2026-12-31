# Microsoft Defender's word on files we give to players, with today's definitions (issues #231, #245: false alarms nobody saw before the players).
#   scan.ps1 -Path a.exe, folder... [-NoUpdate] [-NoSelfTest] [-Fail]
# Nothing is deleted or quarantined (-DisableRemediation, which also looks past GitHub's exclusions of its own drives). A find is a warning on the run's
# page with the name Defender gives it (the name Microsoft's form asks for); -Fail: the step fails too. "Clean" is said only by a scanner that has just
# found the EICAR test file: a switched-off Defender finds nothing either.
param([Parameter(Mandatory)][string[]]$Path, [switch]$NoUpdate, [switch]$NoSelfTest, [switch]$Fail)
$exe = @(Get-ChildItem "$env:ProgramData\Microsoft\Windows Defender\Platform\*\MpCmdRun.exe", "$env:ProgramFiles\Windows Defender\MpCmdRun.exe" -ErrorAction SilentlyContinue |
    Sort-Object { $_.VersionInfo.FileVersionRaw } | Select-Object -Last 1 -ExpandProperty FullName)[0]
function Say($s) { Write-Output $s; if ($env:GITHUB_STEP_SUMMARY) { Add-Content -Encoding utf8 $env:GITHUB_STEP_SUMMARY "$s`n" } }
function Note($s) { if ($env:GITHUB_ACTIONS) { Write-Output "::warning title=Antivirus::$s" }; Say $s }
function Scan($p) {
    $out = & $exe -Scan -ScanType 3 -File $p -DisableRemediation | Out-String
    $names = @([regex]::Matches($out, '(?m)^\s*Threat\s*:\s*(.+?)\s*$') | ForEach-Object { $_.Groups[1].Value } | Select-Object -Unique)
    [pscustomobject]@{Code = $LASTEXITCODE; Names = $names; Text = $out.Trim()}
}
if (-not $exe) { Note 'NOT CHECKED: no Microsoft Defender on this machine.'; exit 0 }
if (-not $NoUpdate) { & $exe -SignatureUpdate | Out-Null; if ($LASTEXITCODE) { Note "Defender's definitions could not be updated ($LASTEXITCODE): an older set is used." } }
$defs = try { (Get-MpComputerStatus -ErrorAction Stop).AntivirusSignatureVersion } catch { 'unknown' }
if (-not $NoSelfTest) {
    # (in two parts: whole, this very script would be the find)
    $t = Join-Path ([IO.Path]::GetTempPath()) 'acr-eicar.txt'
    [IO.File]::WriteAllText($t, 'X5O!P%@AP[4\PZX54(P^)7CC)7}$EICAR-STANDARD-' + 'ANTIVIRUS-TEST-FILE!$H+H*')
    $r = Scan $t
    Remove-Item $t -Force -ErrorAction SilentlyContinue
    if ($r.Code -ne 2) { Note "NOT CHECKED: Defender does not find its own test file here (code $($r.Code)): $($r.Text)"; exit 0 }
}
$found = 0
foreach ($p in $Path) {
    $p = (Resolve-Path $p -ErrorAction Stop).Path
    $r = Scan $p
    $n = Split-Path $p -Leaf
    if ($r.Code -eq 0) { Say "Defender $($defs): $n is clean" }
    elseif ($r.Code -eq 2 -and $r.Text -match 'Threat') { $found++; Note "Defender $defs flags $n as $($r.Names -join ', '). Report it: https://www.microsoft.com/wdsi/filesubmission" }
    else { Note "NOT CHECKED: $n (code $($r.Code)): $($r.Text)" }
}
if ($found -and $Fail) { exit 1 }
exit 0
