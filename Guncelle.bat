@echo off
setlocal
title FM27 Analiz - Guncelle
cd /d "%~dp0"

if not exist ".git" goto :zip
where git >nul 2>&1
if errorlevel 1 goto :git_yok

rem Klasorde bu projeye bagli olmayan bir git deposu varsa ona dokunma.
git remote get-url origin 2>nul | findstr /i "fm27analyzer" >nul
if errorlevel 1 goto :zip
git rev-parse --abbrev-ref "@{u}" >nul 2>&1
if errorlevel 1 goto :zip

rem Tek satir: guncelleme bu dosyayi degistirse bile sorun cikmaz.
git pull --ff-only && (echo. & echo  Uygulama guncel. Simdi Baslat dosyasini acabilirsin.) || (echo. & echo  Guncellenemedi. Bu yazilarin ekran goruntusunu al.) & echo. & pause & exit /b

:zip
echo.
echo  Bu klasor ZIP olarak indirilmis, git ile guncellenemez. GitHub sayfasindan
echo  ZIP dosyasini yeniden indirip ayikla, sonra yeni klasordeki Baslat dosyasini ac.
goto :bekle

:git_yok
echo.
echo  Git bulunamadi. GitHub sayfasindan ZIP dosyasini indirip ayikla.

:bekle
echo.
pause
