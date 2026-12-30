# An update as the app does it (client/acr_daily/updater.py run_setup), on a real Windows: is ACR Daily open afterwards?
#   powershell -File tools\updatetest\run.ps1 -Old <old Setup.exe> -New <new Setup.exe> [-Shots <folder>]
# (-Old: not one older than the version the site asks for, unless the site can't be reached: it would update itself meanwhile)
param([Parameter(Mandatory)][string]$Old, [Parameter(Mandatory)][string]$New, [string]$Shots = '.', [switch]$Report)
$app = "$env:LOCALAPPDATA\Programs\ACR Daily"; $exe = "$app\ACR-Daily.exe"; $bad = 0
function Apps { @(Get-Process -Name 'ACR-Daily' -ErrorAction SilentlyContinue) }
function StopAll { Get-Process -Name 'ACR-Daily*', 'setup-*' -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep 2 }
function Files { @(Get-ChildItem "$app\_internal" -Recurse -File -ErrorAction SilentlyContinue).Count }
function Ver { if (Test-Path $exe) { (Get-Item $exe).VersionInfo.ProductVersion } else { 'no exe' } }
function Shot($n) { try { Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    $b = [Windows.Forms.Screen]::PrimaryScreen.Bounds; $i = New-Object Drawing.Bitmap $b.Width, $b.Height
    ([Drawing.Graphics]::FromImage($i)).CopyFromScreen(0, 0, 0, 0, $i.Size); $i.Save("$Shots\$n.png") } catch { "no picture: $_" } }
Add-Type 'using System; using System.Runtime.InteropServices; public class K { [DllImport("kernel32", CharSet = CharSet.Unicode)] public static extern IntPtr LoadLibraryW(string p); [DllImport("kernel32")] public static extern bool FreeLibrary(IntPtr h); }'
function Case($name, [scriptblock]$before, [scriptblock]$during, [bool]$quits = $true, [bool]$updates = $false) {
    "", "=== $name"
    StopAll
    if (Test-Path $app) { Remove-Item $app -Recurse -Force -ErrorAction SilentlyContinue }
    Start-Process $Old '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -Wait
    Start-Process $exe; Start-Sleep 10
    "before: version $(Ver), $(Files) files, $((Apps).Count) running"
    $held = & $before
    $log = "$Shots\$($name -replace '\W+', '-').log"
    $was = (Apps | Select-Object -First 1)
    $s = Start-Process $New "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /UPDATE=1 `"/DIR=$app`" `"/LOG=$log`"" -PassThru
    if ($quits -and $was) { Start-Sleep -Milliseconds 700; $was | Stop-Process -Force -ErrorAction SilentlyContinue }   # (the app quits by itself then)
    & $during $held
    # (how long the player is without the app; the installer's own message, when it couldn't, stays open)
    $w = [Diagnostics.Stopwatch]::StartNew(); $seen = $null
    while ($w.Elapsed.TotalSeconds -lt 87 -and -not $s.HasExited) {
        if ($null -eq $seen -and @(Apps | Where-Object Id -ne $was.Id).Count) { $seen = $w.Elapsed.TotalSeconds }
        if (-not $updates -and $null -ne $seen -and $w.Elapsed.TotalSeconds -gt $seen + 8) { break }
        Start-Sleep -Milliseconds 500 }
    $took = [int]$w.Elapsed.TotalSeconds; if ($null -ne $seen) { $took = [int]$seen }
    $done = $s.HasExited; Start-Sleep 5
    if ($held) { $held | ForEach-Object { $_.Close() } }
    $r = Apps; $ok = $r.Count -gt 0 -and $r[0].Id -ne $was.Id
    # (by the installer's own word: the new one is made around the old one's files, so the version stays the same)
    if ($updates -and $s.ExitCode -ne 0) { 'NOT UPDATED'; $ok = $false }
    "after: installer done $done, code $($s.ExitCode), version $(Ver), $(Files) files, $($r.Count) running -> $(if ($ok) { 'OPEN' } else { 'NOT OPEN' })"
    # (on GitHub: a note of the run, which can be read without signing in, as its log can't)
    if ($env:GITHUB_ACTIONS) { "::$(if ($ok) { 'notice' } else { 'error' }) title=${name}::$(if ($ok) { 'open' } else { 'NOT OPEN' }) after $took s, installer done $done, code $($s.ExitCode), version $(Ver), $($r.Count) running" }
    "left over: $(@(Get-ChildItem $app -Filter '*.old' -ErrorAction SilentlyContinue).Name -join ', ')"
    Shot ($name -replace '\W+', '-')
    if (-not $ok) { StopAll; Start-Process $exe -ErrorAction SilentlyContinue; Start-Sleep 10; $a = Apps
        "opened by hand: $($a.Count) running, window '$(($a | ForEach-Object MainWindowTitle) -join '|')'"; Shot (($name -replace '\W+', '-') + '-by-hand')
        if (Test-Path $log) { Select-String -Path $log -Pattern 'error|abort|in use|fail|retry|RestartManager|rolling|Deleting' | Select-Object -First 14 | ForEach-Object { '   ' + $_.Line.Substring(0, [Math]::Min(190, $_.Line.Length)) } } }
    if (-not $ok) { $script:bad++ }
}
$lock = { $f = Get-ChildItem "$app\_internal" -Recurse -Filter '*.pyd' | Select-Object -First 1; ,@([IO.File]::Open($f.FullName, 'Open', 'Read', 'Read')) }
Case 'plain' { $null } { }
Case 'a file in use for 8 s' $lock { param($h) Start-Sleep 8; $h | ForEach-Object { $_.Close() } }
Case 'a file in use all along' $lock { }
# (a program that loaded one of our DLLs, as the game did: issue #224. The update goes through all the same, twice in a row)
$loaded = { $h = [K]::LoadLibraryW("$app\_internal\VCRUNTIME140.dll"); if ($h -eq [IntPtr]::Zero) { throw 'the DLL was not loaded' }
    $o = [pscustomobject]@{ H = $h }; $o | Add-Member ScriptMethod Close { [void][K]::FreeLibrary($this.H) }; ,@($o) }
Case 'a program has one of our DLLs' $loaded { } $true $true
Case 'the old app does not quit' { $null } { } $false
# (its exe in use: found only as the new one is written, the old version put aside by then and brought back)
Case 'the exe in use' { ,@([IO.File]::Open($exe, 'Open', 'Read', 'Read')) } { }
"", "$bad of 6 left without ACR Daily open"
if (Test-Path "$env:APPDATA\ACR Daily\logs") { Get-ChildItem "$env:APPDATA\ACR Daily\logs"; Get-Content "$env:APPDATA\ACR Daily\logs\crash.txt" -Tail 30 -ErrorAction SilentlyContinue }
if ($bad -and -not $Report) { exit 1 }
exit 0
