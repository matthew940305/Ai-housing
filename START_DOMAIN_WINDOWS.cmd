@echo off
setlocal
call "%~dp0START_PUBLIC_WINDOWS.cmd" --domain %*
exit /b %errorlevel%
