# The Secret Santa Event's logos (santa.html) as PNGs, by headless Microsoft Edge, for each session (its time on the
# ribbon): <key>-logo.png (600 x 340, transparent), <key>.png (the tile, 640 x 360), <key>-banner.png (1200 x 630).
# Run from this folder: .\render-santa.ps1, then copy <key>-logo.png and <key>.png to client/acr_daily/series and run
# python tools/series_logos/to_webp.py santa12 santa20 from the repository's root.
$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") |
  Where-Object { Test-Path $_ } | Select-Object -First 1
$page = 'file:///' + ((Join-Path $PSScriptRoot 'santa.html') -replace '\\', '/')
$prof = Join-Path $env:TEMP 'acr-santa-edge'
foreach ($k in @(@('santa12', '12:00'), @('santa20', '20:00'))) {
  # (the tile, the home page's strip: Sweden and the day, no time; the user, 28 Nov 2026)
  foreach ($x in @(@('santa-logo', '-logo', 600, 340, ''), @('santa', '', 640, 360, '&ribbon=SWEDEN%20%C2%B7%205%20DEC'), @('santa-banner', '-banner', 1200, 630, ''))) {
    $out = Join-Path $PSScriptRoot ($k[0] + $x[1] + '.png')
    Start-Process -Wait $edge -ArgumentList '--headless=new', '--disable-gpu', '--hide-scrollbars', '--default-background-color=00000000',
      '--virtual-time-budget=8000', "--user-data-dir=$prof", "--window-size=$($x[2]),$($x[3])", "--screenshot=$out", "$page`?only=$($x[0])&slot=$($k[1])$($x[4])"
    Write-Output "$out $((Get-Item $out).Length)"
  }
}
