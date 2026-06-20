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

Copy-ProjectItem "README.md"
Copy-ProjectItem ".env.example"
Copy-ProjectItem "database\migrations"
Copy-ProjectItem "scripts"
Copy-ProjectItem "veccore\requirements.txt"
Copy-ProjectItem "veccore\__init__.py"
Copy-ProjectItem "veccore\console_api"
Copy-ProjectItem "veccore\core"
Copy-ProjectItem "veccore\chunking"
Copy-ProjectItem "veccore\embedding"
Copy-ProjectItem "veccore\interface_gateway"
Copy-ProjectItem "veccore\rag"
Copy-ProjectItem "veccore\retrieval"
Copy-ProjectItem "veccore\vectorstores"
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
