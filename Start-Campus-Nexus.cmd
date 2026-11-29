@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start_campus_nexus.ps1" -OpenBrowser -KeepRunning
if errorlevel 1 pause
