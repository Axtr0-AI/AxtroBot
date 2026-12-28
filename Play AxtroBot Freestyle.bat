@echo off
setlocal
cd /d "%~dp0"
title AxtroBot Freestyle - Offline and LAN
if not exist "runtime\python.exe" (
    echo Extract the whole AxtroBot zip before playing.
    pause
    exit /b 1
)
"runtime\python.exe" -B -u "app_freestyle\play.py" %*
set "rc=%errorlevel%"
if not "%rc%"=="0" pause
exit /b %rc%
