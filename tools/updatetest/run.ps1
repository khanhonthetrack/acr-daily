# An update as the app does it (client/acr_daily/updater.py run_setup), on a real Windows: is ACR Daily open afterwards?
#   powershell -File tools\updatetest\run.ps1 -Old <old Setup.exe> -New <new Setup.exe> [-Shots <folder>]
param([Parameter(Mandatory)][string]$Old, [Parameter(Mandatory)][string]$New, [string]$Shots = '.', [switch]$Report)
$app = "$env:LOCALAPPDATA\Programs\ACR Daily"; $exe = "$app\ACR-Daily.exe"; $bad = 0
function Apps { @(Get-Process -Name 'ACR-Daily' -ErrorAction SilentlyContinue) }
function StopAll { Get-Process -Name 'ACR-Daily*', 'setup-*' -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep 2 }
function Files { @(Get-ChildItem "$app\_internal" -Recurse -File -ErrorAction SilentlyContinue).Count }
function Ver { if (Test-Path $exe) { (Get-Item $exe).VersionInfo.ProductVersion } else { 'no exe' } }
function Shot($n) { try { Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    $b = [Windows.Forms.Screen]::PrimaryScreen.Bounds; $i = New-Object Drawing.Bitmap $b.Width, $b.Height
    ([Drawing.Graphics]::FromImage($i)).CopyFromScreen(0, 0, 0, 0, $i.Size); $i.Save("$Shots\$n.png") } catch { "no picture: $_" } }
function Case($name, [scriptblock]$before, [scriptblock]$during, [bool]$quits = $true) {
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
    $done = $s.WaitForExit(150000); Start-Sleep 12
    if ($held) { $held | ForEach-Object { $_.Close() } }
    $r = Apps; $ok = $r.Count -gt 0 -and $r[0].Id -ne $was.Id
    "after: installer done $done, code $($s.ExitCode), version $(Ver), $(Files) files, $($r.Count) running -> $(if ($ok) { 'OPEN' } else { 'NOT OPEN' })"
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
Case 'the old app does not quit' { $null } { } $false
# (a file that comes to be in use only once the new version is being written)
Case 'a new file in use' { $null } { $until = (Get-Date).AddSeconds(60); $p = "$app\_internal\base_library.zip"; while ((Get-Date) -lt $until -and -not (Test-Path "$app\_internal.old")) { Start-Sleep -Milliseconds 20 }
    while ((Get-Date) -lt $until) { try { $x = [IO.File]::Open($p, 'Open', 'Read', 'None'); Start-Sleep 15; $x.Close(); break } catch { Start-Sleep -Milliseconds 5 } } }
"", "$bad of 5 left without ACR Daily open"
if (Test-Path "$env:APPDATA\ACR Daily\logs") { Get-ChildItem "$env:APPDATA\ACR Daily\logs"; Get-Content "$env:APPDATA\ACR Daily\logs\crash.txt" -Tail 30 -ErrorAction SilentlyContinue }
if ($bad -and -not $Report) { exit 1 }
exit 0
