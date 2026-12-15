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
set TS=%~1
if not exist "backups\db-%TS%.sql" ( echo backups\db-%TS%.sql not found. & exit /b 1 )

echo This REPLACES all current data with the backup from %TS%.
set /p ANSWER=Type YES to continue:
if /i not "%ANSWER%"=="YES" ( echo Cancelled. & exit /b 1 )

echo Restoring the database...
docker compose exec -T db psql -q -U inventory_user -d inventory_db < "backups\db-%TS%.sql"
if errorlevel 1 goto :error

if not exist "backups\photos-%TS%.tar.gz" goto :restart

echo Restoring photos...
set MINIO_ID=
for /f %%i in ('docker compose ps -q minio') do set MINIO_ID=%%i
if "%MINIO_ID%"=="" ( echo   MinIO is not running. & goto :error )
docker compose stop minio
docker run --rm --volumes-from %MINIO_ID% -v "%CD%\backups:/backup" alpine sh -c "find /data -mindepth 1 -delete && tar xzf /backup/photos-%TS%.tar.gz -C /data"
if errorlevel 1 ( docker compose start minio & goto :error )
docker compose start minio

:restart
docker compose restart web
echo.
echo Restore done.
exit /b 0

:error
echo.
echo Restore FAILED - see the message above.
exit /b 1
