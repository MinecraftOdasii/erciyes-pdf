@echo off
REM Windows'ta çalıştırın (Python 3.10+ kurulu olmalı).
REM Çıktı: dist\ErciyesPDF.exe
cd /d "%~dp0\..\.."
python -m pip install --upgrade PySide6 PyMuPDF pyinstaller
python -m PyInstaller --noconsole --onefile --name ErciyesPDF ^
  --icon app\assets\erciyes-pdf.ico ^
  --add-data "app\assets;assets" ^
  app\main.py
echo.
echo Hazir: dist\ErciyesPDF.exe
pause
