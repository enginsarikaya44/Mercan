@echo off
chcp 65001 >nul
cd /d "%~dp0"
call .venv\Scripts\activate.bat || (echo Once kur_ve_calistir.bat calistir. & pause & exit /b)
python -m pip install pyinstaller
pyinstaller --noconfirm --windowed --name Mercan --icon assets\mercan.ico ^
  --collect-submodules winrt ^
  --collect-submodules pycaw ^
  --collect-submodules screen_brightness_control ^
  main.py
echo.
echo Hazir: dist\Mercan\Mercan.exe
pause
