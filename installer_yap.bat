@echo off
setlocal
cd /d "%~dp0"

echo [1/4] Python sanal ortami hazirlaniyor...
call :getpy || (pause & exit /b 1)
"%PY%" -m pip install --upgrade pip >nul 2>&1
"%PY%" -m pip install -r requirements.txt pyinstaller || (echo Paket kurulumu basarisiz. & pause & exit /b 1)

echo [2/4] Mercan.exe olusturuluyor...
if exist build rmdir /s /q build
if exist dist\Mercan rmdir /s /q dist\Mercan
"%PY%" -m PyInstaller --noconfirm --windowed --name Mercan --icon assets\mercan.ico ^
  --collect-submodules winrt ^
  --collect-submodules pycaw ^
  --collect-submodules screen_brightness_control ^
  --hidden-import win32pdh --hidden-import pythoncom ^
  main.py || (echo PyInstaller basarisiz. & pause & exit /b 1)
if not exist dist\Mercan\Mercan.exe (echo Mercan.exe olusmadi. & pause & exit /b 1)
"%PY%" -c "import mercan;print(mercan.__version__)" > dist\Mercan\VERSION.txt
set /p VER=<dist\Mercan\VERSION.txt
echo Surum: %VER%

echo [3/4] Inno Setup araniyor...
call :findiscc
if not defined ISCC (
  echo Inno Setup bulunamadi, winget ile kuruluyor...
  winget install -e --id JRSoftware.InnoSetup --accept-package-agreements --accept-source-agreements
  call :findiscc
)
if not defined ISCC (
  echo Inno Setup kurulamadi. https://jrsoftware.org/isdl.php adresinden kurup tekrar dene.
  pause & exit /b 1
)

echo [4/4] Kurulum dosyasi olusturuluyor...
"%ISCC%" /DAppVersion=%VER% installer\mercan.iss || (echo Inno Setup derlemesi basarisiz. & pause & exit /b 1)

echo.
echo Hazir: dist\Mercan-Setup-%VER%.exe
explorer dist
pause
exit /b 0

:findiscc
set "ISCC="
set "PF86=%ProgramFiles(x86)%"
if exist "%PF86%\Inno Setup 6\ISCC.exe" set "ISCC=%PF86%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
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
