@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Thin Aptm - Tao Video Google Flow

echo Dang tat cac tien trinh ThinAPTM cu (khong dung toi SeedVis/AutoSeedvis/Chrome ca nhan)...
set "TA_DIR=%~dp0"
if not defined TA_PATTERN set "TA_PATTERN=thin_aptm\.py"
rem Chi diet: (1) python/pythonw chay thin_aptm.py, (2) Chrome mo tu _profiles hoac chrome_for_testing CUA THU MUC NAY.
powershell -NoProfile -Command "$d=$env:TA_DIR.TrimEnd([char]92); Get-CimInstance Win32_Process | Where-Object { ($_.Name -match '^pythonw?\.exe$' -and $_.CommandLine -match $env:TA_PATTERN) -or ($_.Name -eq 'chrome.exe' -and ($_.CommandLine -like ('*'+$d+'\_profiles*') -or $_.CommandLine -like ('*'+$d+'\chrome_for_testing*'))) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
ping -n 3 127.0.0.1 >nul

echo Dang kiem tra cap nhat tu GitHub (thincole/thinaptm)...
pythonw update.py
start "" pythonw thin_aptm.py
