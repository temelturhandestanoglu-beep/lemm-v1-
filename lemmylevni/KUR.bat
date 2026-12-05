@echo off
setlocal
title Lemmylevni 2.0 kurulumu
rem Cift tiklayin: oyun klasoru secilir. Istege bagli: KUR.bat "D:\Oyunlar\Oyun"
powershell -NoProfile -ExecutionPolicy Bypass -STA -File "%~dp0Kur.ps1" %*
exit /b %ERRORLEVEL%
