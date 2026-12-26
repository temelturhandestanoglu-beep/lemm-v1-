@echo off
setlocal DisableDelayedExpansion
title Lemmylevni 2.1.20
if not exist "%~dp0kurulum\Kur.ps1" (
  echo Eksik dosya. ZIP'in tamamini ayri bir klasore cikarin.
  pause
  exit /b 1
)
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -STA -File "%~dp0kurulum\Kur.ps1" %*
exit /b %ERRORLEVEL%
