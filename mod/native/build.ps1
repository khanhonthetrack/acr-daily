# Builds mod\ACRDailyGhosts\Scripts\acrnative.dll from acrnative.c with Zig's C compiler (no Visual Studio needed:
# `winget install zig.zig`), against the official Lua 5.4.7 source (UE4SS 3's Lua: the same version, checked by hash).
# Run from anywhere: powershell -File mod\native\build.ps1
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$work = Join-Path $env:TEMP 'acrnative-build'
$tar = Join-Path $work 'lua-5.4.7.tar.gz'
$sha = '9FBF5E28EF86C69858F6D3D34ECCC32E911C1A28B4120FF3E84AAA70CFBF1E30'
New-Item -ItemType Directory -Force $work | Out-Null
if (-not (Test-Path $tar) -or (Get-FileHash $tar -Algorithm SHA256).Hash -ne $sha) {
  Invoke-WebRequest https://www.lua.org/ftp/lua-5.4.7.tar.gz -OutFile $tar
  if ((Get-FileHash $tar -Algorithm SHA256).Hash -ne $sha) { throw 'lua-5.4.7.tar.gz: not the expected file' }
}
tar -xzf $tar -C $work
$lua = Join-Path $work 'lua-5.4.7\src'
# Lua's core only (the stack calls acrnative.c makes): no libraries, no interpreter
$core = 'lapi lcode lctype ldebug ldo ldump lfunc lgc llex lmem lobject lopcodes lparser lstate lstring ltable ltm lundump lvm lzio'.Split(' ') |
  ForEach-Object { Join-Path $lua "$_.c" }
$out = Join-Path $here '..\ACRDailyGhosts\Scripts\acrnative.dll'
zig cc -shared -O2 -target x86_64-windows-gnu -I $lua (Join-Path $here 'acrnative.c') @core -lwinmm -o $out
if ($LASTEXITCODE) { throw "zig cc failed ($LASTEXITCODE)" }
Remove-Item -ErrorAction SilentlyContinue ($out -replace '\.dll$', '.pdb'), ($out -replace '\.dll$', '.lib')
Get-Item $out | Select-Object FullName, Length
