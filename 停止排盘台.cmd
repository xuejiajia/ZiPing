@echo off
setlocal
title Ziping Paipan Stopper
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0paipan-launcher.ps1" -Stop %*
if errorlevel 1 (
  echo.
  echo [ERROR] Stopper failed. See messages above.
  echo.
  pause
)
endlocal
