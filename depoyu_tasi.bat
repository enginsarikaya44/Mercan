@echo off
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0depoyu_tasi.ps1"
echo.
echo Bitti. Bu pencereyi kapatabilirsin.
pause
