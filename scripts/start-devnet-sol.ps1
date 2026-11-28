#requires -Version 7.0
param([switch]$PrepareOnly)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$webRoot = Join-Path $repoRoot 'apps/web'
$preview = Join-Path $repoRoot 'build/devnet-sol-web'
$private = Join-Path $repoRoot 'blockchain/var/private-devnet-sol'
if (-not (Test-Path -LiteralPath $private -PathType Container)) {
    throw 'Prepare the separate Devnet SOL deployment first.'
}

if (-not (Test-Path -LiteralPath (Join-Path $preview '.next/BUILD_ID'))) {
    New-Item -ItemType Directory -Force -Path $preview | Out-Null
    Copy-Item -LiteralPath (Join-Path $webRoot 'src'),(Join-Path $webRoot 'public') -Destination $preview -Recurse -Force
    foreach ($file in 'package.json','tsconfig.json','next.config.ts','next-env.d.ts','eslint.config.mjs') {
        Copy-Item -LiteralPath (Join-Path $webRoot $file) -Destination $preview
    }
    $modules = Join-Path $preview 'node_modules'
    if (-not (Test-Path -LiteralPath $modules)) {
        New-Item -ItemType Junction -Path $modules -Target (Join-Path $webRoot 'node_modules') | Out-Null
    }
    @'
NEXT_PUBLIC_API_URL=http://localhost:18078/api/v1
NEXT_PUBLIC_SOLANA_NETWORK=devnet
NEXT_PUBLIC_SOLANA_RPC_URL=https://api.devnet.solana.com
NEXT_PUBLIC_LOCAL_STREAMER_SIGNUP=false
'@ | Set-Content -LiteralPath (Join-Path $preview '.env.local')
    Push-Location -LiteralPath $preview
    try {
        pnpm build
        if ($LASTEXITCODE -ne 0) { throw 'Devnet SOL preview build failed.' }
    } finally {
        Pop-Location
    }
}
if ($PrepareOnly) { return }

$report = Join-Path $repoRoot 'docs/DEVNET_SOL_BOOTSTRAP.json'
if (-not (Test-Path -LiteralPath $report -PathType Leaf)) {
    throw 'The separate on-chain SOL Devnet configuration must exist before the preview starts.'
}
$bootstrap = Get-Content -LiteralPath $report -Raw | ConvertFrom-Json
$api = 'http://localhost:18078'
$web = 'http://localhost:3001'

function Test-Endpoint([string]$Url) {
    try {
        $null = Invoke-WebRequest -Uri $Url -NoProxy -TimeoutSec 3
        return $true
    } catch {
        return $false
    }
}

function Wait-Endpoint([string]$Url, [string]$LogFile) {
    $deadline = [DateTimeOffset]::UtcNow.AddSeconds(45)
    do {
        if (Test-Endpoint $Url) { return }
        Start-Sleep -Seconds 1
    } while ([DateTimeOffset]::UtcNow -lt $deadline)
    throw "The preview did not become ready at $Url. Inspect $LogFile."
}

if (-not (Test-Endpoint "$api/ready")) {
    if (Get-NetTCPConnection -State Listen -LocalPort 18078 -ErrorAction SilentlyContinue) {
        throw 'Port 18078 is occupied by an unready service.'
    }
    $wsl = ($repoRoot -replace '\\', '/') -replace '^C:', '/mnt/c'
    $apiOptions = @{
        FilePath = 'wsl.exe'
        ArgumentList = @('-d', 'Ubuntu', '--', 'bash', "$wsl/blockchain/scripts/devnet-sol.sh", 'api')
        WindowStyle = 'Hidden'
        RedirectStandardOutput = Join-Path $private 'preview-api.log'
        RedirectStandardError = Join-Path $private 'preview-api-errors.log'
    }
    Start-Process @apiOptions
    Wait-Endpoint "$api/ready" $apiOptions.RedirectStandardError
}
$config = (Invoke-RestMethod -Uri "$api/api/v1/blockchain/config" -NoProxy -TimeoutSec 5).data
if ($config.cluster -ne 'devnet' -or $config.program_id -cne $bootstrap.program_id -or
    $config.reward_mint -cne $bootstrap.reward_mint -or $config.reward_asset -cne 'SOL' -or
    $config.reward_decimals -ne 9) {
    throw 'Port 18078 is serving a different blockchain configuration.'
}
if (-not (Test-Endpoint $web)) {
    if (Get-NetTCPConnection -State Listen -LocalPort 3001 -ErrorAction SilentlyContinue) {
        throw 'Port 3001 is occupied by an unready service.'
    }
    $webOptions = @{
        FilePath = (Get-Command node.exe).Source
        WorkingDirectory = $preview
        ArgumentList = @('node_modules/next/dist/bin/next', 'start', '--hostname', '127.0.0.1', '--port', '3001')
        WindowStyle = 'Hidden'
        RedirectStandardOutput = Join-Path $private 'preview-web.log'
        RedirectStandardError = Join-Path $private 'preview-web-errors.log'
    }
    Start-Process @webOptions
    Wait-Endpoint $web $webOptions.RedirectStandardError
}
Write-Output "Devnet SOL preview: $web/enter"
