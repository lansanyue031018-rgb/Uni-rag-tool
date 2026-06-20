param(
    [string]$HostAddress = "127.0.0.1",
    [int]$ApiPort = 8765,
    [int]$WebPort = 5173,
    [switch]$SkipInstall
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$WebRoot = Join-Path $Root "apps\console-web"
$DefaultDbPath = Join-Path $Root "data\sqlite\rag-demo.db"

. (Join-Path $PSScriptRoot "load-env.ps1") -Root $Root

function Require-Command {
    param([string]$Name)
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Missing required command: $Name"
    }
}

Require-Command python
Require-Command npm

if (-not $env:VECMEM_RAG_DB_PATH) {
    $env:VECMEM_RAG_DB_PATH = $DefaultDbPath
}
if (-not $env:VECMEM_RAW_MD_DIR) {
    $env:VECMEM_RAW_MD_DIR = (Join-Path $Root "data\raw-md")
}
if (-not $env:VECMEM_CHUNK_SIZE) {
    $env:VECMEM_CHUNK_SIZE = "1200"
}
if (-not $env:VECMEM_CHUNK_OVERLAP) {
    $env:VECMEM_CHUNK_OVERLAP = "120"
}

New-Item -ItemType Directory -Force -Path (Split-Path $env:VECMEM_RAG_DB_PATH) | Out-Null
New-Item -ItemType Directory -Force -Path $env:VECMEM_RAW_MD_DIR | Out-Null

if (-not $SkipInstall) {
    python -m pip install -r (Join-Path $Root "vecmem\requirements.txt")
    if (-not (Test-Path (Join-Path $WebRoot "node_modules"))) {
        Push-Location $WebRoot
        try {
            npm ci
        } finally {
            Pop-Location
        }
    }
}

if (-not ($env:VECMEM_EMBEDDING_API_BASE -and $env:VECMEM_EMBEDDING_API_KEY -and $env:VECMEM_EMBEDDING_MODEL)) {
    Write-Host "Embedding env vars are incomplete; semantic retrieval will fall back to keyword search." -ForegroundColor Yellow
}

$ApiBase = "http://${HostAddress}:$ApiPort"
$WebBase = "http://${HostAddress}:$WebPort"

$BackendJob = Start-Job -Name "unirag-api" -ScriptBlock {
    param($RootPath, $HostAddressValue, $ApiPortValue, $DbPathValue, $RawMdDirValue, $ChunkSizeValue, $ChunkOverlapValue, $EmbeddingApiBase, $EmbeddingApiKey, $EmbeddingModel, $EmbeddingTimeoutSeconds)
    Set-Location $RootPath
    $env:VECMEM_RAG_DB_PATH = $DbPathValue
    $env:VECMEM_RAW_MD_DIR = $RawMdDirValue
    $env:VECMEM_CHUNK_SIZE = $ChunkSizeValue
    $env:VECMEM_CHUNK_OVERLAP = $ChunkOverlapValue
    $env:VECMEM_EMBEDDING_API_BASE = $EmbeddingApiBase
    $env:VECMEM_EMBEDDING_API_KEY = $EmbeddingApiKey
    $env:VECMEM_EMBEDDING_MODEL = $EmbeddingModel
    $env:VECMEM_EMBEDDING_TIMEOUT_SECONDS = $EmbeddingTimeoutSeconds
    python -m uvicorn vecmem.console_api.app:app --host $HostAddressValue --port $ApiPortValue
} -ArgumentList $Root, $HostAddress, $ApiPort, $env:VECMEM_RAG_DB_PATH, $env:VECMEM_RAW_MD_DIR, $env:VECMEM_CHUNK_SIZE, $env:VECMEM_CHUNK_OVERLAP, $env:VECMEM_EMBEDDING_API_BASE, $env:VECMEM_EMBEDDING_API_KEY, $env:VECMEM_EMBEDDING_MODEL, $env:VECMEM_EMBEDDING_TIMEOUT_SECONDS

try {
    $Ready = $false
    for ($i = 0; $i -lt 60; $i++) {
        try {
            Invoke-RestMethod -Uri "$ApiBase/health" -Method Get | Out-Null
            $Ready = $true
            break
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    if (-not $Ready) {
        throw "FastAPI did not become ready at $ApiBase"
    }

    $FrontendJob = Start-Job -Name "unirag-web" -ScriptBlock {
        param($WebRootPath, $HostAddressValue, $WebPortValue, $ApiBaseValue)
        Set-Location $WebRootPath
        $env:VITE_API_PROXY_TARGET = $ApiBaseValue
        npm run dev -- --host $HostAddressValue --port $WebPortValue
    } -ArgumentList $WebRoot, $HostAddress, $WebPort, $ApiBase

    Write-Host ""
    Write-Host "UniRAG local tool is running:"
    Write-Host "  API: $ApiBase"
    Write-Host "  Web: $WebBase"
    Write-Host "  DB : $env:VECMEM_RAG_DB_PATH"
    Write-Host ""
    Start-Process $WebBase
    Read-Host "Press Enter to stop UniRAG"
} finally {
    Get-Job -Name "unirag-api","unirag-web" -ErrorAction SilentlyContinue | Stop-Job
    Get-Job -Name "unirag-api","unirag-web" -ErrorAction SilentlyContinue | Remove-Job -Force
}
