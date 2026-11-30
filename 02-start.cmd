@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\manage.ps1" -Action Start
set "task_result=%ERRORLEVEL%"
if not "%task_result%"=="0" pause
exit /b %task_result%
