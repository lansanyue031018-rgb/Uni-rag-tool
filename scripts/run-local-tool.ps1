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
$DefaultGraphDbPath = Join-Path $Root "data\sqlite\graph-rag.db"
$DefaultRawMdDir = Join-Path $Root "data\raw-md"

. (Join-Path $PSScriptRoot "load-env.ps1") -Root $Root -SkipLocalEnv

function Require-Command {
    param([string]$Name)
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Missing required command: $Name"
    }
}

Require-Command python
Require-Command npm

$env:VECCORE_RAG_DB_PATH = $DefaultDbPath
$env:VECCORE_GRAPH_RAG_DB_PATH = $DefaultGraphDbPath
$env:VECCORE_RAW_MD_DIR = $DefaultRawMdDir
if (-not $env:VECCORE_CHUNK_SIZE) {
    $env:VECCORE_CHUNK_SIZE = "1200"
}
if (-not $env:VECCORE_CHUNK_OVERLAP) {
    $env:VECCORE_CHUNK_OVERLAP = "120"
}

New-Item -ItemType Directory -Force -Path (Split-Path $env:VECCORE_RAG_DB_PATH) | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path $env:VECCORE_GRAPH_RAG_DB_PATH) | Out-Null
New-Item -ItemType Directory -Force -Path $env:VECCORE_RAW_MD_DIR | Out-Null

if (-not $SkipInstall) {
    python -m pip install -r (Join-Path $Root "veccore\requirements.txt")
    if (-not (Test-Path (Join-Path $WebRoot "node_modules"))) {
        Push-Location $WebRoot
        try {
            npm ci
        } finally {
            Pop-Location
        }
    }
}

if (-not ($env:VECCORE_EMBEDDING_API_BASE -and $env:VECCORE_EMBEDDING_API_KEY -and $env:VECCORE_EMBEDDING_MODEL)) {
    Write-Host "Embedding env vars are incomplete; semantic retrieval will fall back to keyword search." -ForegroundColor Yellow
}

$ApiBase = "http://${HostAddress}:$ApiPort"
$WebBase = "http://${HostAddress}:$WebPort"

$BackendJob = Start-Job -Name "unirag-api" -ScriptBlock {
    param($RootPath, $HostAddressValue, $ApiPortValue, $DbPathValue, $GraphDbPathValue, $RawMdDirValue, $ChunkSizeValue, $ChunkOverlapValue, $EmbeddingApiBase, $EmbeddingApiKey, $EmbeddingModel, $EmbeddingTimeoutSeconds)
    Set-Location $RootPath
    $env:VECCORE_RAG_DB_PATH = $DbPathValue
    $env:VECCORE_GRAPH_RAG_DB_PATH = $GraphDbPathValue
    $env:VECCORE_RAW_MD_DIR = $RawMdDirValue
    $env:VECCORE_CHUNK_SIZE = $ChunkSizeValue
    $env:VECCORE_CHUNK_OVERLAP = $ChunkOverlapValue
    $env:VECCORE_EMBEDDING_API_BASE = $EmbeddingApiBase
    $env:VECCORE_EMBEDDING_API_KEY = $EmbeddingApiKey
    $env:VECCORE_EMBEDDING_MODEL = $EmbeddingModel
    $env:VECCORE_EMBEDDING_TIMEOUT_SECONDS = $EmbeddingTimeoutSeconds
    python -m uvicorn veccore.console_api.app:app --host $HostAddressValue --port $ApiPortValue
} -ArgumentList $Root, $HostAddress, $ApiPort, $env:VECCORE_RAG_DB_PATH, $env:VECCORE_GRAPH_RAG_DB_PATH, $env:VECCORE_RAW_MD_DIR, $env:VECCORE_CHUNK_SIZE, $env:VECCORE_CHUNK_OVERLAP, $env:VECCORE_EMBEDDING_API_BASE, $env:VECCORE_EMBEDDING_API_KEY, $env:VECCORE_EMBEDDING_MODEL, $env:VECCORE_EMBEDDING_TIMEOUT_SECONDS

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
    Write-Host "  DB : $env:VECCORE_RAG_DB_PATH"
    Write-Host "  Graph DB : $env:VECCORE_GRAPH_RAG_DB_PATH"
    Write-Host ""
    Start-Process $WebBase
    Read-Host "Press Enter to stop UniRAG"
} finally {
    Get-Job -Name "unirag-api","unirag-web" -ErrorAction SilentlyContinue | Stop-Job
    Get-Job -Name "unirag-api","unirag-web" -ErrorAction SilentlyContinue | Remove-Job -Force
}
