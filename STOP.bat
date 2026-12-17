@echo off
REM Stops the Arsenal system. All data is kept; INSTALL_AND_RUN.bat starts it again.
setlocal
cd /d "%~dp0"

echo Closing the kiosk app...
powershell -NoProfile -Command "$me = (Resolve-Path 'Arsenal-desrilize-qr\qr_scanner_gui.py').Path; Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe' OR Name='python.exe'\" | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($me) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"

echo Stopping the backend and web UI...
docker compose stop
if errorlevel 1 (
    echo Docker could not stop the backend and web UI.
    if not defined NO_PAUSE pause
    exit /b 1
)

echo.
echo Stopped. Data is kept. Start again with INSTALL_AND_RUN.bat
if not defined NO_PAUSE pause
exit /b 0
