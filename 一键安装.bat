@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
call .\start.bat --install
if errorlevel 1 goto failed
start "" "%~dp0agent-config"
echo OK
pause
exit /b 0
:failed
echo Failed. See the message above and README.md.
pause
exit /b 1
