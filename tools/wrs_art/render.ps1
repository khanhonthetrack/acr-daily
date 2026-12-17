# World Rally Series '27 art (art.html) as images, by headless Microsoft Edge, then Pillow:
#   brand/wrs/logo.png (600 x 340, transparent), logo-light.png, banner.jpg (1200 x 630), hero.jpg (1920 x 640),
#   <round id>.jpg (1600 x 900: s0r01, s1r01 ...), and the app's client/acr_daily/series/wrs.png (640 x 360) + wrs-logo.png.
# Run from this folder after make_data.mjs: .\render.ps1 [round ids or names: logo tile banner hero s1r03 ...]
param([string[]]$Only)
$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") |
  Where-Object { Test-Path $_ } | Select-Object -First 1
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
$brand = Join-Path $root 'brand\wrs'; New-Item -ItemType Directory -Force $brand | Out-Null
$tmp = Join-Path $PSScriptRoot 'out'; New-Item -ItemType Directory -Force $tmp | Out-Null
$page = 'file:///' + ((Join-Path $PSScriptRoot 'art.html') -replace '\\', '/')
$rounds = (Get-Content (Join-Path $PSScriptRoot 'data.js') -Raw | Select-String -Pattern '"id":"(s\dr\d\d)"' -AllMatches).Matches | ForEach-Object { $_.Groups[1].Value } | Select-Object -Unique
$jobs = @(@('logo', 'only=logo', 600, 340), @('logo-light', 'only=logo-light', 600, 340), @('tile', 'only=tile', 640, 360),
  @('banner', 'only=banner', 1200, 630), @('hero', 'only=hero', 1920, 640)) + ($rounds | ForEach-Object { , @($_, "r=$_", 1600, 900) })
foreach ($j in $jobs) {
  if ($Only -and -not ($Only -contains $j[0])) { continue }
  $png = Join-Path $tmp ($j[0] + '.png')
  Remove-Item $png -ErrorAction SilentlyContinue
  # (its own profile: a running Edge would otherwise take the job and return at once)
  $args = @('--headless=new', '--disable-gpu', '--hide-scrollbars', '--default-background-color=00000000', '--virtual-time-budget=10000',
    "--user-data-dir=$tmp\profile", "--window-size=$($j[2]),$($j[3])", "--screenshot=$png", "$page`?$($j[1])")
  Start-Process -FilePath $edge -ArgumentList $args -Wait -WindowStyle Hidden
  Write-Output "$($j[0]) $(if (Test-Path $png) { (Get-Item $png).Length } else { 'MISSING' })"
}
python (Join-Path $PSScriptRoot 'finish.py') $tmp $brand (Join-Path $root 'client\acr_daily\series')
