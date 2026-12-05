@echo off
setlocal
title Lemmylevni 2.0 kaldirma
powershell -NoProfile -ExecutionPolicy Bypass -STA -File "%~dp0Kaldir.ps1" %*
exit /b %ERRORLEVEL%
