@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto ready
python -m venv .venv
if errorlevel 1 goto failed
:ready
".venv\Scripts\python.exe" -X utf8 -m scripts.serve %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo.
echo Startup failed. Please check the error message above.
pause
exit /b 1
