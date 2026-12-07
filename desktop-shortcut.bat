@echo off
REM Puts a "Story Engine" icon on your desktop that starts the app silently.
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $l = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\Story Engine.lnk'); $l.TargetPath = '%~dp0start-silent.vbs'; $l.WorkingDirectory = '%~dp0'; $l.IconLocation = '%~dp0assets\app.ico'; $l.Save()"
echo Done. Look for "Story Engine" on your desktop.
pause
