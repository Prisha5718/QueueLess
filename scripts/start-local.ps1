param(
    [ValidateSet('start', 'stop', 'issue')]
    [string]$Action = 'start',
    [string]$Email
)
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$python = Join-Path $backend '.venv\Scripts\python.exe'
$pgBin = 'C:\msys64\clangarm64\bin'
$state = Join-Path $env:LOCALAPPDATA 'QueueLess\product-local'
$data = Join-Path $state 'data'
$passwordFile = Join-Path $state 'postgres-password'
$pgLog = Join-Path $state 'postgres.log'
$port = 55438

function Run-Native {
    param([string]$File, [string[]]$Arguments)
    & $File @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed with exit code $LASTEXITCODE ($File)." }
}

foreach ($file in @($python, "$pgBin\initdb.exe", "$pgBin\pg_ctl.exe", "$pgBin\createdb.exe", "$pgBin\psql.exe")) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing prerequisite $file" }
}
if ($Action -eq 'stop') {
    Run-Native "$pgBin\pg_ctl.exe" @('-D', $data, '-m', 'fast', 'stop')
    return
}

$env:Path = "$pgBin;$env:Path"
$env:PSYCOPG_IMPL = 'python'
Run-Native $python @('-c', 'import psycopg, uvicorn')
$env:QLS_ENVIRONMENT = 'development'
$env:QLS_STORAGE_MODE = 'postgres'
$env:QLS_AUTH_MODE = 'disabled'
$env:QLS_SUPABASE_URL = ''
$env:QLS_AUTH_PUBLISHABLE_KEY = ''
$env:QLS_FRONTEND_ORIGINS = '["http://localhost:3000","http://127.0.0.1:3000"]'
$env:VITE_LOCAL_AUTH = 'true'
$env:VITE_API_BASE_URL = '/api/v1'
$env:QLS_API_PROXY_TARGET = 'http://127.0.0.1:8010'
Remove-Item Env:\PGSERVICE, Env:\PGHOSTADDR -ErrorAction SilentlyContinue
$env:QLS_LOCAL_AUTH_KEY = & $python -c 'import secrets; print(secrets.token_urlsafe(48))'
if ($LASTEXITCODE -ne 0 -or $env:QLS_LOCAL_AUTH_KEY.Length -lt 32) { throw 'Could not generate a local Auth key.' }

if (-not (Test-Path -LiteralPath "$data\PG_VERSION")) {
    if ($Action -eq 'issue') { throw 'Start QueueLess once before issuing an activation code.' }
    New-Item -ItemType Directory -Path $state -Force | Out-Null
    if (-not (Test-Path -LiteralPath $passwordFile)) {
        $password = & $python -c 'import secrets; print(secrets.token_urlsafe(48))'
        if ($LASTEXITCODE -ne 0 -or $password.Length -lt 32) { throw 'Could not generate a local database password.' }
        Set-Content -LiteralPath $passwordFile -Value $password -Encoding ASCII
    }
    Run-Native "$pgBin\initdb.exe" @('-D', $data, '-U', 'qls_local', '-A', 'scram-sha-256', '--pwfile', $passwordFile, '-E', 'UTF8')
}
$password = (Get-Content -LiteralPath $passwordFile -Raw).Trim()
if ($password -notmatch '^[A-Za-z0-9_-]{40,}$') { throw 'The local database password file is invalid.' }
$env:QLS_DATABASE_URL = "postgresql://qls_local:${password}@127.0.0.1:${port}/queueless_local"
$env:PGPASSWORD = $password
try {
    if ($Action -eq 'start') {
        Get-Command npm.cmd -ErrorAction Stop | Out-Null
        if (-not (Test-Path -LiteralPath (Join-Path $frontend 'node_modules'))) {
            throw 'Run npm.cmd ci inside the frontend directory first.'
        }
        & "$pgBin\pg_ctl.exe" -D $data status *> $null
        if ($LASTEXITCODE -ne 0) {
            Run-Native "$pgBin\pg_ctl.exe" @('-D', $data, '-l', $pgLog, '-o', "-h 127.0.0.1 -p $port", '-w', 'start')
        }
        $exists = & "$pgBin\psql.exe" -X -h 127.0.0.1 -p $port -U qls_local -d postgres -Atc "SELECT 1 FROM pg_database WHERE datname='queueless_local'"
        if ($LASTEXITCODE -ne 0) { throw 'Could not verify the dedicated local PostgreSQL cluster.' }
        if ($exists -ne '1') {
            Run-Native "$pgBin\createdb.exe" @('-h', '127.0.0.1', '-p', $port, '-U', 'qls_local', 'queueless_local')
        }
    }
} finally { Remove-Item Env:\PGPASSWORD -ErrorAction SilentlyContinue }

Push-Location $backend
try {
    if ($Action -eq 'issue') {
        $arguments = @('-m', 'app.db', 'issue-activation', '--hours', '24')
        if ($Email) { $arguments += @('--email', $Email) }
        Run-Native $python $arguments
        return
    }
    Run-Native $python @('-m', 'app.db', 'migrate')
    $api = Start-Process -FilePath $python -WorkingDirectory $backend -ArgumentList @(
        '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8010', '--no-access-log', '--no-proxy-headers'
    ) -PassThru -NoNewWindow
} finally { Pop-Location }
try {
    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        $api.Refresh()
        if ($api.HasExited) { throw 'The local backend stopped. Check the backend output and port 8010.' }
        try {
            $health = Invoke-RestMethod 'http://127.0.0.1:8010/api/v1/health' -TimeoutSec 2
            if ($health.database -eq 'connected' -and $health.environment -eq 'development') {
                $ready = $true
                break
            }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $ready) { throw 'The local backend did not become ready.' }
    Write-Host 'QueueLess local product http://127.0.0.1:3000/'
    Remove-Item Env:\QLS_LOCAL_AUTH_KEY, Env:\QLS_DATABASE_URL -ErrorAction SilentlyContinue
    $localBusinessCode = $env:QLS_LOCAL_BUSINESS_CODE
    Remove-Item Env:\QLS_LOCAL_BUSINESS_CODE -ErrorAction SilentlyContinue
    Push-Location $frontend
    try { Run-Native 'npm.cmd' @('run', 'dev', '--', '--host', '127.0.0.1') }
    finally {
        Pop-Location
        if ($localBusinessCode) { $env:QLS_LOCAL_BUSINESS_CODE = $localBusinessCode }
    }
} finally {
    $api.Refresh()
    if (-not $api.HasExited) { Stop-Process -Id $api.Id }
    Remove-Item Env:\QLS_LOCAL_AUTH_KEY, Env:\QLS_DATABASE_URL -ErrorAction SilentlyContinue
}
