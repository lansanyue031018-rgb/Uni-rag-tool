param(
    [string]$DbPath
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

. (Join-Path $PSScriptRoot "load-env.ps1") -Root $Root

if ($DbPath) {
    $env:VECMEM_RAG_DB_PATH = $DbPath
} elseif (-not $env:VECMEM_RAG_DB_PATH) {
    $env:VECMEM_RAG_DB_PATH = Join-Path $Root "data\sqlite\rag-demo.db"
}

New-Item -ItemType Directory -Force -Path (Split-Path $env:VECMEM_RAG_DB_PATH) | Out-Null
Set-Location $Root
python -m vecmem.interface_gateway.mcp_stdio_server
