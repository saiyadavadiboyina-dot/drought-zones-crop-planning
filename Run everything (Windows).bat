@echo off
title Drought zones - full run
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\windows.ps1" run
set CODE=%errorlevel%
if not %CODE%==0 if not defined NO_PAUSE pause
exit /b %CODE%
