# Creates .env (backend secrets) and Arsenal-desrilize-qr\kiosk.env if they do not exist yet.
# Existing files are never overwritten. Prints the admin login.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $root '.env'
$kioskFile = Join-Path $root 'Arsenal-desrilize-qr\kiosk.env'
$utf8 = New-Object Text.UTF8Encoding $false

function New-Secret([int]$length) {
    $bytes = New-Object byte[] 64
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    ([Convert]::ToBase64String($bytes) -replace '[+/=]', '').Substring(0, $length)
}

if (-not (Test-Path $envFile)) {
    $content = (Get-Content (Join-Path $root '.env.example') -Raw) `
        -replace 'ADMIN_PASSWORD=change-me', ('ADMIN_PASSWORD=' + (New-Secret 12)) `
        -replace 'SECRET_KEY=change-me', ('SECRET_KEY=' + (New-Secret 40)) `
        -replace 'KIOSK_API_KEY=change-me', ('KIOSK_API_KEY=' + (New-Secret 32)) `
        -replace 'POSTGRES_PASSWORD=change-me', ('POSTGRES_PASSWORD=' + (New-Secret 24))
    [IO.File]::WriteAllText($envFile, $content, $utf8)
    Write-Host 'Created .env with new random passwords.'
}

function Get-EnvValue([string]$name) {
    $line = Get-Content $envFile | Where-Object { $_ -match "^$name=" } | Select-Object -First 1
    if ($line) { ($line -split '=', 2)[1] } else { '' }
}

if (-not (Test-Path $kioskFile)) {
    $apiPort = $env:ARSENAL_API_PORT
    if (-not $apiPort) { $apiPort = Get-EnvValue 'ARSENAL_API_PORT' }
    if (-not $apiPort) { $apiPort = '8000' }
    $kiosk = (Get-Content (Join-Path $root 'Arsenal-desrilize-qr\kiosk.env.example') -Raw) `
        -replace 'API_URL=http://localhost:8000', ('API_URL=http://localhost:' + $apiPort) `
        -replace 'KIOSK_API_KEY=change-me', ('KIOSK_API_KEY=' + (Get-EnvValue 'KIOSK_API_KEY'))
    [IO.File]::WriteAllText($kioskFile, $kiosk, $utf8)
    Write-Host 'Created Arsenal-desrilize-qr\kiosk.env.'
}

Write-Host ''
if ((Get-EnvValue 'AUTH_REQUIRED') -eq 'true') {
    Write-Host ('  Web UI login:  username ' + (Get-EnvValue 'ADMIN_USERNAME') + '   password ' + (Get-EnvValue 'ADMIN_PASSWORD'))
    Write-Host '  (stored in .env - keep that file private)'
} else {
    Write-Host '  Login is off (AUTH_REQUIRED=false in .env): the system is reachable from this PC only.'
}
