param(
    [string]$DbPath,
    [string]$UserDataDir
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$DefaultUserDataDir = Join-Path ([Environment]::GetFolderPath("ApplicationData")) "UniRAG Local Tool"
if (-not $UserDataDir) {
    $UserDataDir = if ($env:UNIRAG_USER_DATA_DIR) { $env:UNIRAG_USER_DATA_DIR } else { $DefaultUserDataDir }
}
$UserDataDir = [System.IO.Path]::GetFullPath($UserDataDir)
$ConfigDir = Join-Path $UserDataDir "config"
$DataDir = Join-Path $UserDataDir "data"
$SqliteDir = Join-Path $DataDir "sqlite"
$RawMdDir = Join-Path $DataDir "raw-md"
$LogDir = Join-Path $UserDataDir "logs"
$RuntimeEnvPath = Join-Path $ConfigDir "runtime.env"

New-Item -ItemType Directory -Force -Path $ConfigDir, $SqliteDir, $RawMdDir, $LogDir | Out-Null

if (-not (Test-Path -LiteralPath $RuntimeEnvPath -PathType Leaf)) {
    $ExamplePath = Join-Path $Root ".env.example"
    if (Test-Path -LiteralPath $ExamplePath -PathType Leaf) {
        Copy-Item -LiteralPath $ExamplePath -Destination $RuntimeEnvPath
    } else {
        New-Item -ItemType File -Force -Path $RuntimeEnvPath | Out-Null
    }
    Add-Content -LiteralPath $RuntimeEnvPath -Value ""
    Add-Content -LiteralPath $RuntimeEnvPath -Value "# User runtime paths shared by Electron console and MCP stdio."
    Add-Content -LiteralPath $RuntimeEnvPath -Value "VECCORE_RAG_DB_PATH=$((Join-Path $SqliteDir "rag-demo.db").Replace('\', '/'))"
    Add-Content -LiteralPath $RuntimeEnvPath -Value "VECCORE_GRAPH_RAG_DB_PATH=$((Join-Path $SqliteDir "graph-rag.db").Replace('\', '/'))"
    Add-Content -LiteralPath $RuntimeEnvPath -Value "VECCORE_RAW_MD_DIR=$($RawMdDir.Replace('\', '/'))"
}

. (Join-Path $PSScriptRoot "load-env.ps1") -Root $Root -RuntimeEnvPath $RuntimeEnvPath -PathRoot $UserDataDir

if ($DbPath) {
    $env:VECCORE_RAG_DB_PATH = $DbPath
} elseif (-not $env:VECCORE_RAG_DB_PATH) {
    $env:VECCORE_RAG_DB_PATH = Join-Path $SqliteDir "rag-demo.db"
}
if (-not $env:VECCORE_GRAPH_RAG_DB_PATH) {
    $env:VECCORE_GRAPH_RAG_DB_PATH = Join-Path $SqliteDir "graph-rag.db"
}
if (-not $env:VECCORE_RAW_MD_DIR) {
    $env:VECCORE_RAW_MD_DIR = $RawMdDir
}
if (-not $env:VECCORE_CHUNK_SIZE) {
    $env:VECCORE_CHUNK_SIZE = "1200"
}
if (-not $env:VECCORE_CHUNK_OVERLAP) {
    $env:VECCORE_CHUNK_OVERLAP = "120"
}

$env:VECCORE_RUNTIME_CONFIG_PATH = $RuntimeEnvPath
$env:UNIRAG_USER_DATA_DIR = $UserDataDir
$env:UNIRAG_DATA_DIR = $DataDir
$env:UNIRAG_LOG_DIR = $LogDir

New-Item -ItemType Directory -Force -Path (Split-Path $env:VECCORE_RAG_DB_PATH) | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path $env:VECCORE_GRAPH_RAG_DB_PATH) | Out-Null
New-Item -ItemType Directory -Force -Path $env:VECCORE_RAW_MD_DIR | Out-Null
Set-Location $Root
python -m veccore.interface_gateway.mcp_stdio_server
