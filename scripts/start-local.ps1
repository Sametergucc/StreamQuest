#requires -Version 7.0
# Start local services as hidden background processes with persistent development data.
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$runtimeRoot = Join-Path $repoRoot 'blockchain/var/private-local'
New-Item -ItemType Directory -Force -Path $runtimeRoot | Out-Null

function Test-LocalEndpoint([string]$Url) {
    try {
        $null = Invoke-WebRequest -Uri $Url -NoProxy -UseBasicParsing -TimeoutSec 3
        return $true
    } catch {
        return $false
    }
}

if (-not (Test-LocalEndpoint 'http://localhost:8001/ready')) {
    if (Get-NetTCPConnection -State Listen -LocalPort 8001 -ErrorAction SilentlyContinue) {
        throw 'Port 8001 is occupied by an unready service; inspect it before starting another backend.'
    }
    $wslScript = ($repoRoot -replace '\\', '/') -replace '^C:', '/mnt/c'
    $backend = Start-Process -FilePath 'wsl.exe' -ArgumentList @(
        '-d', 'Ubuntu', '--', 'bash', "$wslScript/apps/api/scripts/run_local_app.sh"
    ) -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $runtimeRoot 'backend-output.log') `
        -RedirectStandardError (Join-Path $runtimeRoot 'backend-errors.log')
    Write-Output "Started local backend supervisor (Windows PID $($backend.Id))."
}

if (-not (Test-LocalEndpoint 'http://localhost:3000')) {
    if (Get-NetTCPConnection -State Listen -LocalPort 3000 -ErrorAction SilentlyContinue) {
        throw 'Port 3000 is occupied by an unready service; inspect it before starting another frontend.'
    }
    $frontend = Start-Process -FilePath (Get-Command node.exe).Source `
        -WorkingDirectory (Join-Path $repoRoot 'apps/web') `
        -ArgumentList @('node_modules/next/dist/bin/next', 'dev', '--hostname', '127.0.0.1', '--port', '3000') `
        -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $runtimeRoot 'frontend-output.log') `
        -RedirectStandardError (Join-Path $runtimeRoot 'frontend-errors.log')
    Write-Output "Started local frontend (Windows PID $($frontend.Id))."
}
Write-Output 'Local startup requested: http://localhost:3000. Check /ready on port 8001 before use.'
