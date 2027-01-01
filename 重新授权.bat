@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
call .\start.bat --reauthorize
if errorlevel 1 goto failed
echo OK
pause
exit /b 0
:failed
echo Failed. See the message above and README.md.
pause
exit /b 1
