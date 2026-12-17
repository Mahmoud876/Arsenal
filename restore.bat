@echo off
REM Restores a backup made by backup.bat. REPLACES all current data.
REM Usage: restore.bat <timestamp>     e.g. restore.bat 20261215-233000
setlocal
cd /d "%~dp0"

if "%~1"=="" (
    echo Usage: restore.bat ^<timestamp^>
    echo Available backups:
    dir /b backups\db-*.sql 2>nul
    exit /b 1
)
set "TS=%~1"
powershell -NoProfile -Command "if ($env:TS -notmatch '^\d{8}-\d{6}$') { exit 1 }"
if errorlevel 1 ( echo Invalid backup timestamp. & exit /b 1 )
if not exist "backups\db-%TS%.sql" ( echo backups\db-%TS%.sql not found. & exit /b 1 )
if not exist "backups\photos-%TS%.tar.gz" ( echo backups\photos-%TS%.tar.gz not found. & exit /b 1 )

echo This REPLACES all current data with the backup from %TS%.
set "ANSWER="
set /p ANSWER=Type YES to continue:
if /i not "%ANSWER%"=="YES" ( echo Cancelled. & exit /b 1 )

set "STAGE=backups\restore-%TS%-%RANDOM%"
mkdir "%STAGE%\new"
if errorlevel 1 goto :error
tar -xzf "backups\photos-%TS%.tar.gz" -C "%STAGE%\new"
if errorlevel 1 goto :error
for /f "delims=" %%p in ('dir /b /a "%STAGE%\new" 2^>nul') do (
    if not "%%p"=="users" (
        echo This photo archive uses an older layout. See Backup and restore in README.md.
        goto :error
    )
)

docker compose stop web
if errorlevel 1 goto :error
if exist photos (
    move photos "%STAGE%\previous" >nul
    if errorlevel 1 goto :restart_after_error
)
move "%STAGE%\new" photos >nul
if errorlevel 1 goto :rollback_photos

echo Restoring the database...
docker compose exec -T db psql -q --single-transaction -v ON_ERROR_STOP=1 -U inventory_user -d inventory_db -f - < "backups\db-%TS%.sql"
if errorlevel 1 (
    move photos "%STAGE%\new" >nul
    if errorlevel 1 goto :error
    goto :rollback_photos
)

docker compose start web
if errorlevel 1 goto :error
rmdir /s /q "%STAGE%"
echo.
echo Restore done.
exit /b 0

:rollback_photos
if exist "%STAGE%\previous" (
    move "%STAGE%\previous" photos >nul
    if errorlevel 1 goto :error
)
:restart_after_error
docker compose start web

:error
echo.
echo Restore FAILED - see the message above.
if defined STAGE if exist "%STAGE%" echo Staged files are in "%STAGE%".
exit /b 1
