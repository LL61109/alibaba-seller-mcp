@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
if not defined LOCALAPPDATA exit /b 1
set "ENV_DIR=%LOCALAPPDATA%\AlibabaSellerMCP\runtime-1.1"
set "PY=%ENV_DIR%\Scripts\python.exe"
if /i "%~1"=="--install" goto setup
if not exist "%PY%" goto missing
if /i "%~1"=="--config" goto config
if /i "%~1"=="--selftest" goto test
if /i "%~1"=="--authorize" goto auth
if /i "%~1"=="--reauthorize" goto reauth
if not "%~1"=="" exit /b 2
"%PY%" -E -s -B -X utf8 "%~dp0launch.py"
exit /b %errorlevel%

:setup
where.exe uv.exe >nul 2>&1
if not errorlevel 1 goto environment
where.exe winget.exe >nul 2>&1
if errorlevel 1 goto needuv
echo Installing uv from WinGet. Follow the prompts if required.
winget.exe install --id=astral-sh.uv -e --source winget
set "PATH=%LOCALAPPDATA%\Microsoft\WinGet\Links;%USERPROFILE%\.local\bin;%PATH%"
where.exe uv.exe >nul 2>&1
if errorlevel 1 goto needuv
:environment
uv.exe venv --allow-existing --python 3.12 "%ENV_DIR%" || exit /b 1
uv.exe pip install --python "%PY%" -r "%~dp0requirements.txt" || exit /b 1
"%PY%" -E -s -B -X utf8 "%~dp0selftest.py" || exit /b 1
:config
"%PY%" -I -B -X utf8 "%~dp0generate_config.py" || exit /b 1
"%PY%" -E -s -B -X utf8 "%~dp0check_clients.py"
exit /b %errorlevel%
:test
"%PY%" -E -s -B -X utf8 "%~dp0selftest.py"
exit /b %errorlevel%
:auth
"%PY%" -E -s -B -X utf8 "%~dp0launch.py" --authorize
exit /b %errorlevel%
:reauth
"%PY%" -E -s -B -X utf8 "%~dp0launch.py" --reauthorize
exit /b %errorlevel%
:needuv
echo Install uv from https://docs.astral.sh/uv/getting-started/installation/ and reopen the installer.
exit /b 1
:missing
echo Run the installer first or use start.bat --install.
exit /b 1
