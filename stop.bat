@echo off
REM Stops a Story Engine started with start-silent.vbs (or run.bat) from this folder.
powershell -NoProfile -Command "$d = '%~dp0'.TrimEnd('\'); Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe' OR Name='python.exe'\" | Where-Object { $_.CommandLine -like ('*' + $d + '*app.py*') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
echo Story Engine stopped.
timeout /t 2 >nul
