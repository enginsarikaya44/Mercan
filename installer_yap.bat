@echo off
chcp 65001 >nul
cd /d "%~dp0"
setlocal

echo [1/4] Python sanal ortami hazirlaniyor...
if not exist .venv (
  py -3 -m venv .venv || python -m venv .venv || (echo Python bulunamadi. python.org'dan kur. & pause & exit /b 1)
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt pyinstaller || (echo Paket kurulumu basarisiz. & pause & exit /b 1)

echo [2/4] Mercan.exe olusturuluyor...
if exist build rmdir /s /q build
if exist dist\Mercan rmdir /s /q dist\Mercan
pyinstaller --noconfirm --windowed --name Mercan --icon assets\mercan.ico ^
  --collect-submodules winrt ^
  --collect-submodules pycaw ^
  --collect-submodules screen_brightness_control ^
  --hidden-import win32pdh --hidden-import pythoncom ^
  main.py || (echo PyInstaller basarisiz. & pause & exit /b 1)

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
for /f "delims=" %%V in ('python -c "import mercan;print(mercan.__version__)"') do set VER=%%V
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
