# PyInstaller with a bootloader made here, not the ready one that is in every PyInstaller program, malware too ("to avoid anti-virus false positives that
# result from the wide-spread use of pre-compiled bootloaders": pyinstaller.org, Building the Bootloader). Needs Visual C++ (GitHub's Windows has it).
#   own_bootloader.ps1 -Version 6.22.3
param([string]$Version = '')
$ErrorActionPreference = 'Stop'
$what = if ($Version) { "pyinstaller==$Version" } else { 'pyinstaller' }
python -m pip uninstall --yes --quiet pyinstaller
$env:PYINSTALLER_COMPILE_BOOTLOADER = '1'
python -m pip install --quiet --no-cache-dir --no-binary=pyinstaller $what
if ($LASTEXITCODE) { throw 'PyInstaller could not be built from its source' }
# ours indeed: not the bytes of the ready one
$dir = python -c "import os, PyInstaller; print(os.path.join(os.path.dirname(PyInstaller.__file__), 'bootloader', 'Windows-64bit-intel'))"
$have = python -c "import PyInstaller; print(PyInstaller.__version__)"
$w = Join-Path $env:RUNNER_TEMP 'pyi-ready'; New-Item -ItemType Directory -Force $w | Out-Null
python -m pip download --quiet --no-deps --only-binary=:all: --dest $w "pyinstaller==$have"
if ($LASTEXITCODE) { throw 'the ready bootloader could not be fetched to compare with' }
$whl = Get-ChildItem $w -Filter 'pyinstaller-*.whl' | Select-Object -First 1
Copy-Item $whl.FullName "$w/ready.zip"; Expand-Archive "$w/ready.zip" "$w/ready" -Force
foreach ($n in 'run.exe', 'runw.exe') {
    $a = (Get-FileHash (Join-Path $dir $n) -Algorithm SHA256).Hash
    $b = (Get-FileHash "$w/ready/PyInstaller/bootloader/Windows-64bit-intel/$n" -Algorithm SHA256).Hash
    if ($a -eq $b) { throw "${n}: still the ready one" }
    Write-Output "PyInstaller $have, ${n}: made here ($($a.Substring(0, 12)), the ready one is $($b.Substring(0, 12)))"
}
