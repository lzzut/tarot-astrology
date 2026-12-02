@echo off
rem Double-click entry point: Windows PowerShell refuses to run an unsigned
rem script under the default execution policy, so ask for a one-off bypass.
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0make-index.ps1" %*
echo.
pause
