@echo off
rem Builds dist\ACR-Daily.exe (one file, no Python needed on the player's PC). For testing on this PC;
rem the exe people download is built by GitHub Actions from a tagged commit (see .github\workflows\release.yml).
rem   build.bat https://acr-daily.YOURNAME.workers.dev
rem The URL is baked into the exe; run it again with the same URL for every new version.
cd /d "%~dp0"
if not "%~1"=="" (
  >acr_daily\_server.txt echo %~1
)
if not exist acr_daily\_server.txt (
  echo No server URL yet: give it as the first argument, e.g. build.bat https://acr-daily.you.workers.dev
  exit /b 1
)
python -m pip install --user --quiet pyinstaller pillow==12.3.0 truststore==0.10.4
python make_icon.py
python make_version_info.py
rem 7-Zip's 7z.exe and 7z.dll (acr_daily\7zip: the release build puts them there, pinned): the app unpacks .rar and .7z
rem liveries with them (liveries.to_zip); without them it falls back to Windows' own tar (no RAR5 on an older Windows 10)
set SEVENZIP=
if exist acr_daily\7zip\7z.exe set SEVENZIP=--add-binary "acr_daily\7zip\7z.exe;acr_daily\7zip" --add-binary "acr_daily\7zip\7z.dll;acr_daily\7zip" --add-data "acr_daily\7zip\License.txt;acr_daily\7zip"
python -m PyInstaller --noconfirm --clean --onefile --windowed --name ACR-Daily %SEVENZIP% ^
  --icon acr_daily\icon.ico --version-file version_info.txt --noupx --collect-submodules acr_daily ^
  --add-data "acr_daily\icon.ico;acr_daily" ^
  --add-data "acr_daily\acrlauncher.png;acr_daily" ^
  --add-data "acr_daily\steam-*.png;acr_daily" ^
  --add-data "acr_daily\logo-*.png;acr_daily" ^
  --add-data "acr_daily\dcar-*.png;acr_daily" ^
  --add-data "acr_daily\coin-*.png;acr_daily" ^
  --add-data "acr_daily\icons;acr_daily\icons" ^
  --add-data "acr_daily\photos;acr_daily\photos" ^
  --add-data "acr_daily\series;acr_daily\series" ^
  --add-data "acr_daily\careerart;acr_daily\careerart" ^
  --add-data "acr_daily\locales;acr_daily\locales" ^
  --add-data "acr_daily\_server.txt;acr_daily" ^
  --add-data "acr_daily\cameras.json;acr_daily" ^
  --add-data "acr_daily\mappings;acr_daily\mappings" ^
  --add-data "acr_daily\commentary;acr_daily\commentary" ^
  --add-data "acr_daily\story;acr_daily\story" ^
  --add-data "acr_daily\questions.json;acr_daily" ^
  --add-data "..\mod\ACRDailyGhosts\Scripts\*.lua;acr_daily\mod\ACRDailyGhosts\Scripts" ^
  --add-binary "..\mod\ACRDailyGhosts\Scripts\acrnative.dll;acr_daily\mod\ACRDailyGhosts\Scripts" ^
  run.py
if errorlevel 1 exit /b 1
rem Official releases are built by GitHub (.github\workflows\release.yml), not here: push a tag v<version>.
echo.
echo Built dist\ACR-Daily.exe for server:
type acr_daily\_server.txt
