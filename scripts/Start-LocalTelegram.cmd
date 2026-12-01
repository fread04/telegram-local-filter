@echo off
setlocal
if not exist "%~dp0profile" mkdir "%~dp0profile"
start "" "%~dp0Telegram.exe" -workdir "%~dp0profile" -skip-url-scheme-register
