@echo off
rem Builds dist\ACR-Daily-Server.exe: the community server app (live\acrserver.py with live\relay.py; acrdaily.com/servers).
rem One file, no Python needed. The one people download is built by GitHub Actions with the app (release.yml).
cd /d "%~dp0"
if not exist acr_daily\icon.ico python make_icon.py
python -m PyInstaller --noconfirm --clean --onefile --windowed --name ACR-Daily-Server ^
  --icon acr_daily\icon.ico --noupx --paths ..\live --hidden-import relay ^
  ..\live\acrserver.py
if errorlevel 1 exit /b 1
echo.
echo Built dist\ACR-Daily-Server.exe
