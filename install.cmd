@echo off
rem Double-click: builds Enemy Territory Reborn from its source on this computer and installs it.
rem The same as build.ps1, without having to allow PowerShell scripts first.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0build.ps1" %*
set "RESULT=%ERRORLEVEL%"
echo.
if not defined CI pause
exit /b %RESULT%
