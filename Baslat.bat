@echo off
setlocal
title FM27 Kadro ve Taktik Analizi
cd /d "%~dp0"

if not exist "requirements.txt" goto :zip
if not exist "src\launcher.pyw" goto :zip

rem Bu pencere yalnizca Python'u bulur ve kapanir. Kurulum ve calisma src\launcher.pyw icinde.
set "CHECK=import sys, tkinter; sys.exit(sys.version_info < (3, 11))"
set "PY="
py -c "%CHECK%" >nul 2>&1 && set "PY=pyw"
if defined PY goto :ac
python -c "%CHECK%" >nul 2>&1 && set "PY=pythonw"
if not defined PY goto :python_yok

:ac
start "" %PY% "src\launcher.pyw"
if errorlevel 1 goto :hata
exit /b 0

:zip
echo.
echo  Uygulama dosyalari bulunamadi. ZIP dosyasina sag tiklayip "Tumunu Ayikla" de,
echo  sonra ayiklanan klasordeki Baslat dosyasini ac.
goto :bekle

:python_yok
echo.
echo  Python bulunamadi ya da surumu eski. 3.11 veya ustu gerekiyor.
echo  https://www.python.org/downloads/ adresinden kur, sonra bu dosyayi yeniden ac.
goto :bekle

:hata
echo.
echo  Bir sorun cikti. Yukaridaki yazilarin ekran goruntusunu al.

:bekle
echo.
pause
exit /b 1
