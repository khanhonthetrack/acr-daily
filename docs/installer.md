# The installer, signing and antivirus false alarms

Unknown programs from small projects get flagged by heuristic antivirus engines and by browsers' download checks. The
release is shaped to look like an ordinary Windows program.

## What players get

The website's download is a zip holding `ACR-Daily-Setup.exe` and a README. The installer (Inno Setup,
`client/installer.iss`) installs for the current user only, into `%LOCALAPPDATA%\Programs\ACR Daily`: no administrator
rights, no UAC prompt. It adds a Start menu entry, a desktop shortcut if the player ticks it, and an uninstaller in
Windows' Apps list. Installed apps update by running the next version's installer silently.

An update puts the old version aside (`_internal.old`), and deletes it only once the new one is in. It waits up to 30 seconds for files in
use. If the update can't go in, the old version comes back and opens again with a message, and the installer's log is kept as
`%APPDATA%\ACR Daily\logs\update.log`. `.github/workflows/updatetest.yml` tries all of this on a real Windows whenever `installer.iss` changes.

## Why it's built this way

- **No self-extracting one-file exe.** PyInstaller's `--onefile` unpacks a Python runtime into `%TEMP%` at every start,
  which is the most-flagged pattern of all. The installed app is a `--onedir` build (`client/build_folder.bat`), so
  nothing is unpacked at start. The one-file exe is still published for apps that update by swapping it.
- **No packer.** UPX is off (`--noupx`).
- **Our own bootloader.** PyInstaller's ready-made start-up program is in every PyInstaller program, malware included. The release builds it from source
  (`tools/avcheck/own_bootloader.ps1`), as PyInstaller's own documentation advises against false alarms.
- **Version information.** The exe and the installer both carry it (`client/make_version_info.py`).
- **A known installer.** Inno Setup is one of the most common installers on Windows, and engines know it.
- **The same file for everyone.** SmartScreen and Chrome build reputation per file, from downloads.

## Signing

The release workflow signs the app, the installed exe and the installer with Authenticode (SHA-256, timestamped)
when the repository has the secrets `SIGN_PFX_BASE64` and `SIGN_PFX_PASSWORD` (`tools/signing/sign.ps1`); without them
it builds unsigned. `tools/signing/new-certificate.ps1` makes a self-signed code-signing certificate and prints the
secrets.

A self-signed signature proves a file hasn't been changed, but Windows doesn't trust it: SmartScreen's "Windows
protected your PC" stays until the program has a reputation, and the publisher still reads "Unknown". Only a
certificate from a trusted authority changes that: an OV certificate, Certum's open-source certificate, Azure Trusted
Signing, or SignPath Foundation's free plan for open-source projects. `sign.ps1` takes any `.pfx`, so only the secret
would change.

Until then, players see SmartScreen the first time and click **More info › Run anyway**. The website's guide says so.

## Checked before players tell us

`tools/avcheck/scan.ps1` asks Microsoft Defender, with that day's definitions: each build on the release workflow (a warning on the run's page), and every
morning the files players download now (`.github/workflows/avcheck.yml`, which fails on a find). It covers Defender only, and not its cloud's opinion of a
new file, so it can miss an alarm players get.

## When a release gets flagged

Report false positives the day a release is out; it's free and usually cleared in one to three days.

- Microsoft Defender: <https://www.microsoft.com/wdsi/filesubmission> (as a software developer, "incorrectly
  detected").
- VirusTotal: upload the zip, then use each flagging vendor's false-positive form (VirusTotal links them).
