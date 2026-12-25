@echo off
setlocal
title FM27 Kadro ve Taktik Analizi
cd /d "%~dp0"

if not exist "requirements.txt" goto :zip
if not exist "app.py" goto :zip

set "PY="
py -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1 && set "PY=py"
if defined PY goto :python_ok
python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1 && set "PY=python"
if not defined PY goto :python_yok

:python_ok
if exist ".venv\Scripts\python.exe" goto :paketler
echo.
echo  Ilk kurulum yapiliyor. Birkac dakika surebilir, pencereyi kapatma.
echo.
%PY% -m venv .venv
if errorlevel 1 goto :hata

:paketler
fc /b requirements.txt ".venv\kurulu.txt" >nul 2>&1
if not errorlevel 1 goto :calistir
echo  Gerekli parcalar indiriliyor...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :hata
copy /y requirements.txt ".venv\kurulu.txt" >nul

:calistir
echo.
echo  Uygulama aciliyor. Tarayicida yeni bir sekme acilacak.
echo  Kapatmak icin bu pencereyi kapat.
echo.
".venv\Scripts\python.exe" -m streamlit run app.py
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
