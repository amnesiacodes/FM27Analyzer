@echo off
setlocal
title FM27 Analiz - Guncelle
cd /d "%~dp0"

if not exist ".git" goto :zip
where git >nul 2>&1
if errorlevel 1 goto :zip

rem Tek satir: guncelleme bu dosyayi degistirse bile sorun cikmaz.
git pull --ff-only && (echo. & echo  Uygulama guncel. Simdi Baslat dosyasini acabilirsin.) || (echo. & echo  Guncellenemedi. Bu yazilarin ekran goruntusunu al.) & echo. & pause & exit /b

:zip
where git >nul 2>&1
if errorlevel 1 goto :zip

git pull --ff-only
if errorlevel 1 goto :hata
echo.
echo  Uygulama guncel. Simdi Baslat dosyasini acabilirsin.

:hata
echo.
echo  Guncellenemedi. Yukaridaki yazilarin ekran goruntusunu al.

:bekle
echo.
pause
