@echo off
REM ============================================================================
REM  Arsenal system - one click install and run (Windows)
REM
REM  First run: creates passwords, builds everything (10-20 min, needs internet),
REM             installs the kiosk app, then starts it all.
REM  Later runs: just starts everything (about a minute). Data is always kept.
REM
REM  Needs: Docker Desktop and Python 3.9+ (from python.org, with tkinter).
REM  Optional: set NO_KIOSK=1 or NO_BROWSER=1 before running to skip those steps.
REM ============================================================================
setlocal
cd /d "%~dp0"
title Arsenal system

echo.
echo ==================================================
echo   Arsenal system - install and run
echo ==================================================
echo.

REM ---------------------------------------------------------------- 1. Docker
echo [1/6] Checking Docker...
docker info >nul 2>&1
if not errorlevel 1 goto :docker_ok
echo   Docker is not running. Trying to start Docker Desktop...
if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
powershell -NoProfile -Command "$t=(Get-Date).AddMinutes(3); while((Get-Date) -lt $t){ docker info *> $null; if($LASTEXITCODE -eq 0){ exit 0 }; Start-Sleep 5 }; exit 1"
if errorlevel 1 (
    echo   Docker did not start. Open Docker Desktop, wait until it says "running", then run this again.
    goto :fail
)
:docker_ok
echo   OK
echo.

REM -------------------------------------------------------------- 2. Settings
echo [2/6] Settings and passwords (created only on the first run)...
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\make-env.ps1
if errorlevel 1 goto :fail
echo.

REM ---------------------------------------------------- 3. Backend and web UI
echo [3/6] Building and starting the backend and web UI...
echo   First run downloads about 3 GB and takes 10-20 minutes. Later runs are quick.
docker compose up -d --build --remove-orphans
if errorlevel 1 goto :fail
echo.

REM ------------------------------------------------------------------ 4. Wait
echo [4/6] Waiting for the system to be ready...
if not defined ARSENAL_API_PORT (
    for /f "tokens=2 delims==" %%p in ('findstr /b "ARSENAL_API_PORT=" .env') do set "ARSENAL_API_PORT=%%p"
)
if not defined ARSENAL_API_PORT set "ARSENAL_API_PORT=8000"
if not defined ARSENAL_UI_PORT (
    for /f "tokens=2 delims==" %%p in ('findstr /b "ARSENAL_UI_PORT=" .env') do set "ARSENAL_UI_PORT=%%p"
)
if not defined ARSENAL_UI_PORT set "ARSENAL_UI_PORT=8080"
powershell -NoProfile -Command "$t=(Get-Date).AddMinutes(5); foreach($u in ('http://localhost:' + $env:ARSENAL_API_PORT + '/health'),('http://localhost:' + $env:ARSENAL_UI_PORT + '/')){ while($true){ try { Invoke-WebRequest $u -UseBasicParsing -TimeoutSec 3 | Out-Null; break } catch { if((Get-Date) -gt $t){ exit 1 }; Start-Sleep 3 } } }; exit 0"
if errorlevel 1 (
    echo   The system did not start in time. Details: docker compose logs web
    goto :fail
)
echo   Web UI:  http://localhost:%ARSENAL_UI_PORT%
echo   API:     http://localhost:%ARSENAL_API_PORT%/docs
echo.

REM ------------------------------------------------------------- 5. Kiosk app
echo [5/6] Kiosk app (camera)...
if not exist ".kiosk-venv\Scripts\python.exe" call :find_python
if exist ".kiosk-venv\Scripts\python.exe" goto :kiosk_install
if not defined PY (
    echo   Python 3.9+ with tkinter was not found, so the kiosk app was skipped.
    echo   Install Python from python.org ^(tick "Add python.exe to PATH"^), then run this again.
    goto :browser
)
if not exist ".kiosk-venv\Scripts\python.exe" (
    echo   Creating the kiosk's Python environment...
    %PY% -m venv .kiosk-venv
    if errorlevel 1 goto :kiosk_fail
)
REM Install packages when requirements.txt changed since the last install.
:kiosk_install
fc /b "Arsenal-desrilize-qr\requirements.txt" ".kiosk-venv\installed-requirements.txt" >nul 2>&1
if not errorlevel 1 goto :kiosk_ready
echo   Installing kiosk packages...
".kiosk-venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r "Arsenal-desrilize-qr\requirements.txt"
if errorlevel 1 goto :kiosk_fail
copy /y "Arsenal-desrilize-qr\requirements.txt" ".kiosk-venv\installed-requirements.txt" >nul
:kiosk_ready
if defined NO_KIOSK (
    echo   Skipped ^(NO_KIOSK is set^).
    goto :browser
)
start "Arsenal kiosk" "%CD%\.kiosk-venv\Scripts\pythonw.exe" "%CD%\Arsenal-desrilize-qr\qr_scanner_gui.py"
echo   Kiosk window started. Settings: Arsenal-desrilize-qr\kiosk.env ^(CAMERA_INDEX=1 if the wrong camera opens^)
echo.
goto :browser

:kiosk_fail
echo   The kiosk app could not be installed - see the message above. The web UI still works.
echo.

REM --------------------------------------------------------------- 6. Browser
:browser
echo [6/6] Opening the web UI...
if not defined NO_BROWSER start "" http://localhost:%ARSENAL_UI_PORT%
echo.
echo ==================================================
echo   Running. To stop everything: STOP.bat
echo ==================================================
echo.
if not defined NO_PAUSE pause
exit /b 0

:fail
echo.
echo FAILED - see the message above. Fix it, then run INSTALL_AND_RUN.bat again.
if not defined NO_PAUSE pause
exit /b 1

REM ------------------------------------------------------------------ helpers
REM Sets PY to a Python 3.9+ command that has tkinter (needed by the kiosk window).
REM The Microsoft Store "python" placeholder fails this check and is skipped.
:find_python
set "PY="
py -3 -c "import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1
if not errorlevel 1 ( set "PY=py -3" & exit /b 0 )
python -c "import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1
if not errorlevel 1 ( set "PY=python" & exit /b 0 )
exit /b 0
