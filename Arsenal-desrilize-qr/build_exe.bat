@echo off
REM Builds dist\ArsenalKiosk\ArsenalKiosk.exe from qr_scanner_gui.py.
REM Needs Python 3.9+ (py launcher). Run from any folder.
setlocal
cd /d "%~dp0"

if not exist .build-venv\Scripts\python.exe (
    echo Creating build environment...
    py -3 -m venv .build-venv || goto :error
)
.build-venv\Scripts\python.exe -m pip install --quiet --upgrade pip
.build-venv\Scripts\python.exe -m pip install --quiet -r requirements.txt pyinstaller || goto :error

REM pyzbar loads its zbar DLLs at runtime, so they are bundled explicitly.
.build-venv\Scripts\pyinstaller.exe --noconfirm --clean --windowed --name ArsenalKiosk ^
    --collect-binaries pyzbar ^
    qr_scanner_gui.py || goto :error

if exist kiosk.env copy /y kiosk.env dist\ArsenalKiosk\kiosk.env >nul
if not exist dist\ArsenalKiosk\kiosk.env copy /y kiosk.env.example dist\ArsenalKiosk\kiosk.env >nul

echo.
echo Built: %CD%\dist\ArsenalKiosk\ArsenalKiosk.exe
echo Copy the whole dist\ArsenalKiosk folder to the kiosk PC and edit kiosk.env there.
exit /b 0

:error
echo.
echo Build FAILED.
exit /b 1
