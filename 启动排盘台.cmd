@echo off
setlocal
title Ziping Paipan Launcher
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0paipan-launcher.ps1" %*
if errorlevel 1 (
  echo.
  echo [ERROR] Launcher failed. See messages above.
  echo.
  pause
)
endlocal
