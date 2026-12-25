@echo off
setlocal
title FM27 Analiz - Guncelle
cd /d "%~dp0"

if not exist ".git" goto :zip
where git >nul 2>&1
if errorlevel 1 goto :git_yok

rem Tek satir: guncelleme bu dosyayi degistirse bile sorun cikmaz.
git pull --ff-only && (echo. & echo  Uygulama guncel. Simdi Baslat dosyasini acabilirsin.) || (echo. & echo  Guncellenemedi. Bu yazilarin ekran goruntusunu al.) & echo. & pause & exit /b

:zip
echo.
echo  Bu klasor ZIP olarak indirilmis. Guncellemek icin GitHub sayfasindan
echo  ZIP dosyasini yeniden indirip ayikla.
goto :bekle

:git_yok
echo.
echo  Git bulunamadi. GitHub sayfasindan ZIP dosyasini indirip ayikla.

:bekle
echo.
pause
