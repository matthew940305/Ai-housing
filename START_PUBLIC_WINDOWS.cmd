@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto ready
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if not errorlevel 1 goto use_py
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if errorlevel 1 goto no_python
python -m venv .venv
goto check_venv
:use_py
py -3 -m venv .venv
:check_venv
if errorlevel 1 goto failed
:ready
".venv\Scripts\python.exe" -X utf8 -m scripts.temporary_host %*
if errorlevel 1 goto failed
exit /b 0
:no_python
echo Please install Python 3.10 or newer from https://www.python.org/downloads/windows/
echo Enable "Add python.exe to PATH", then run this file again.
goto failed
:failed
echo.
echo Startup failed. Read the message above and check .runtime\tunnel.log.
echo Keep the data folder. Fixed domain: START_DOMAIN_WINDOWS.cmd
pause
exit /b 1
