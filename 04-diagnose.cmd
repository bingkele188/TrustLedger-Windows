@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\manage.ps1" -Action Diagnose
set "task_result=%ERRORLEVEL%"
pause
exit /b %task_result%
