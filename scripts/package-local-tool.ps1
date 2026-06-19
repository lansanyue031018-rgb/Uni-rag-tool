param(
    [string]$OutputDirectory = (Join-Path $HOME "Downloads"),
    [string]$PackageName = ("UniRAG-local-tool-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$StageRoot = Join-Path ([System.IO.Path]::GetTempPath()) $PackageName
$StageApp = Join-Path $StageRoot "workspace4-unirag"
$ZipPath = Join-Path $OutputDirectory "$PackageName.zip"

if (Test-Path -LiteralPath $StageRoot) {
    Remove-Item -LiteralPath $StageRoot -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $StageApp | Out-Null
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null

function Copy-ProjectItem {
    param(
        [string]$RelativePath,
        [string[]]$Exclude = @()
    )
    $Source = Join-Path $Root $RelativePath
    $Target = Join-Path $StageApp $RelativePath
    if (Test-Path -LiteralPath $Source -PathType Container) {
        New-Item -ItemType Directory -Force -Path (Split-Path $Target) | Out-Null
        Copy-Item -LiteralPath $Source -Destination $Target -Recurse -Force -Exclude $Exclude
    } elseif (Test-Path -LiteralPath $Source -PathType Leaf) {
        New-Item -ItemType Directory -Force -Path (Split-Path $Target) | Out-Null
        Copy-Item -LiteralPath $Source -Destination $Target -Force
    } else {
        throw "Missing package item: $RelativePath"
    }
}

Copy-ProjectItem "README_LOCAL_TOOL.md"
Copy-ProjectItem "README.md"
Copy-ProjectItem ".env.example"
Copy-ProjectItem "migrations"
Copy-ProjectItem "docs"
Copy-ProjectItem "scripts"
Copy-ProjectItem "vecmem\requirements.txt"
Copy-ProjectItem "vecmem\__init__.py"
Copy-ProjectItem "vecmem\console_api"
Copy-ProjectItem "vecmem\core"
Copy-ProjectItem "vecmem\chunking"
Copy-ProjectItem "vecmem\embedding"
Copy-ProjectItem "vecmem\interface_gateway"
Copy-ProjectItem "vecmem\rag"
Copy-ProjectItem "vecmem\retrieval"
Copy-ProjectItem "vecmem\vectorstores"
Copy-ProjectItem "apps\console-web\package.json"
Copy-ProjectItem "apps\console-web\package-lock.json"
Copy-ProjectItem "apps\console-web\index.html"
Copy-ProjectItem "apps\console-web\vite.config.ts"
Copy-ProjectItem "apps\console-web\tsconfig.json"
Copy-ProjectItem "apps\console-web\tsconfig.app.json"
Copy-ProjectItem "apps\console-web\tsconfig.node.json"
Copy-ProjectItem "apps\console-web\.env.example"
Copy-ProjectItem "apps\console-web\README.md"
Copy-ProjectItem "apps\console-web\src"

Get-ChildItem -Path $StageApp -Recurse -Force -Directory |
    Where-Object { $_.Name -in @("node_modules", "dist", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".venv", "venv", "data", "test") } |
    Sort-Object FullName -Descending |
    Remove-Item -Recurse -Force

Get-ChildItem -Path $StageApp -Recurse -Force -Include "*.test.ts","test_*.py" |
    Remove-Item -Force

Get-ChildItem -Path $StageApp -Recurse -Force -Include "*.db","*.db-wal","*.db-shm",".env",".env.*" |
    Where-Object { $_.Name -ne ".env.example" } |
    Remove-Item -Force

if (Test-Path -LiteralPath $ZipPath) {
    Remove-Item -LiteralPath $ZipPath -Force
}
Compress-Archive -Path (Join-Path $StageRoot "*") -DestinationPath $ZipPath -Force
Remove-Item -LiteralPath $StageRoot -Recurse -Force

Write-Host $ZipPath
