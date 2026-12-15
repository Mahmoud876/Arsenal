@echo off
REM Saves the database and all user photos into the backups folder.
REM Restore with: restore.bat <timestamp>   (e.g. restore.bat 20261215-233000)
setlocal
cd /d "%~dp0"

for /f %%t in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"') do set TS=%%t
if not exist backups mkdir backups

echo Backing up the database...
docker compose exec -T db pg_dump -U inventory_user -d inventory_db --clean --if-exists > "backups\db-%TS%.sql"
if errorlevel 1 goto :error

echo Backing up photos...
set MINIO_ID=
for /f %%i in ('docker compose ps -q minio') do set MINIO_ID=%%i
if "%MINIO_ID%"=="" ( echo   MinIO is not running. & goto :error )
docker run --rm --volumes-from %MINIO_ID% -v "%CD%\backups:/backup" alpine tar czf /backup/photos-%TS%.tar.gz -C /data .
if errorlevel 1 goto :error

echo.
echo Backup done: backups\db-%TS%.sql and backups\photos-%TS%.tar.gz
echo Copy the backups folder somewhere safe (another disk or PC).
exit /b 0

:error
echo.
echo Backup FAILED - see the message above.
exit /b 1
