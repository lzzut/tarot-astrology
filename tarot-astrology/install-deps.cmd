@echo off
rem Double-click this on Windows. It bypasses the script execution policy for
rem this one run only, so nothing about your system changes.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-deps.ps1"
echo.
pause
