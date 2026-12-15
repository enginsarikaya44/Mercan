@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv (
  echo Sanal ortam olusturuluyor...
  py -3 -m venv .venv || python -m venv .venv
)
call .venv\Scripts\activate.bat
echo Paketler kuruluyor...
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt
start "" .venv\Scripts\pythonw.exe main.py
echo Mercan basladi. Ekranin ust ortasina bak.
timeout /t 3 >nul
