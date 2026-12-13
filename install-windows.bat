@echo off
rem Adds a "Weekly Devlog" shortcut to the Desktop and the Start Menu. Run it once.
rem Masaustune ve Baslat menusune "Weekly Devlog" kisayolu ekler. Bir kez calistirman yeterli.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$s = New-Object -ComObject WScript.Shell;" ^
  "$dirs = @([Environment]::GetFolderPath('Desktop'), (Join-Path ([Environment]::GetFolderPath('Programs')) ''));" ^
  "foreach ($d in $dirs) { $l = $s.CreateShortcut((Join-Path $d 'Weekly Devlog.lnk'));" ^
  "  $l.TargetPath = (Join-Path '%~dp0' 'start.bat'); $l.WorkingDirectory = '%~dp0';" ^
  "  $l.IconLocation = $env:SystemRoot + '\System32\imageres.dll,111';" ^
  "  $l.Description = 'Weekly progress texts from your git commits'; $l.Save() };" ^
  "Write-Host 'Kisayol eklendi / Shortcut added: Desktop + Start Menu'"
pause
