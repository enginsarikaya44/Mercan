@echo off
setlocal
cd /d "%~dp0"
call :getpy || (pause & exit /b 1)
"%PY%" -m pip install -r requirements.txt pyinstaller || (echo Paket kurulumu basarisiz. & pause & exit /b 1)
"%PY%" -m PyInstaller --noconfirm --windowed --name Mercan --icon assets\mercan.ico ^
  --collect-submodules winrt ^
  --collect-submodules pycaw ^
  --collect-submodules screen_brightness_control ^
  --hidden-import win32pdh --hidden-import pythoncom ^
  main.py || (echo PyInstaller basarisiz. & pause & exit /b 1)
"%PY%" -c "import mercan;print(mercan.__version__)" > dist\Mercan\VERSION.txt
echo.
echo Hazir: dist\Mercan\Mercan.exe
pause
exit /b 0

:getpy
rem Sanal ortamin Python'unu dogrudan kullan (activate.bat klasor tasininca bozuluyor)
set "PY=%~dp0.venv\Scripts\python.exe"
if exist "%PY%" (
  "%PY%" -c "import sys" >nul 2>&1 && exit /b 0
)
echo Sanal ortam yok ya da bozuk, yeniden olusturuluyor...
if exist .venv rmdir /s /q .venv
call :findbase || exit /b 1
echo Python: %BASE%
"%BASE%" -m venv .venv || (echo Sanal ortam olusturulamadi. & exit /b 1)
set "PY=%~dp0.venv\Scripts\python.exe"
exit /b 0

:findbase
set "BASE="
py -3 -c "import sys" >nul 2>&1
if not errorlevel 1 (
  py -3 -c "import sys;print(sys.executable)" > "%TEMP%\mercan_py.txt"
  set /p BASE=<"%TEMP%\mercan_py.txt"
)
if defined BASE exit /b 0
for /d %%D in ("%LOCALAPPDATA%\Python\pythoncore-3*") do if exist "%%D\python.exe" set "BASE=%%D\python.exe"
if defined BASE exit /b 0
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "BASE=%%D\python.exe"
if defined BASE exit /b 0
for /d %%D in ("%ProgramFiles%\Python3*") do if exist "%%D\python.exe" set "BASE=%%D\python.exe"
if defined BASE exit /b 0
echo Python bulunamadi. https://www.python.org/downloads/ adresinden kur ve tekrar dene.
exit /b 1
