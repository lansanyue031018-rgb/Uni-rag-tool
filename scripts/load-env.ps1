param(
    [string]$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
    [string]$RuntimeEnvPath,
    [string]$PathRoot = $Root,
    [switch]$SkipLocalEnv
)

$EnvPath = Join-Path $Root ".env"
$ExamplePath = Join-Path $Root ".env.example"

$ProtectedNames = @{}
foreach ($Name in @(
    "VECCORE_EMBEDDING_API_BASE",
    "VECCORE_EMBEDDING_API_KEY",
    "VECCORE_EMBEDDING_MODEL",
    "VECCORE_EMBEDDING_TIMEOUT_SECONDS",
    "VECCORE_RAG_DB_PATH",
    "VECCORE_GRAPH_RAG_DB_PATH",
    "VECCORE_RAW_MD_DIR",
    "VECCORE_CHUNK_SIZE",
    "VECCORE_CHUNK_OVERLAP"
)) {
    if ([Environment]::GetEnvironmentVariable($Name, "Process")) {
        $ProtectedNames[$Name] = $true
    }
}

function Import-EnvFile {
    param(
        [string]$Path
    )

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        return
    }

    foreach ($RawLine in Get-Content -LiteralPath $Path) {
        $Line = $RawLine.Trim()
        if (-not $Line -or $Line.StartsWith("#")) {
            continue
        }
        if ($Line.StartsWith("export ")) {
            $Line = $Line.Substring(7).Trim()
        }

        $SeparatorIndex = $Line.IndexOf("=")
        if ($SeparatorIndex -le 0) {
            continue
        }

        $Name = $Line.Substring(0, $SeparatorIndex).Trim()
        $Value = $Line.Substring($SeparatorIndex + 1).Trim()
        if (-not ($Name -match "^[A-Za-z_][A-Za-z0-9_]*$")) {
            continue
        }

        if (
            ($Value.StartsWith('"') -and $Value.EndsWith('"')) -or
            ($Value.StartsWith("'") -and $Value.EndsWith("'"))
        ) {
            $Value = $Value.Substring(1, $Value.Length - 2)
        }

        if ($ProtectedNames.ContainsKey($Name)) {
            continue
        }
        [Environment]::SetEnvironmentVariable($Name, $Value, "Process")
    }
}

Import-EnvFile -Path $ExamplePath
if (-not $SkipLocalEnv) {
    Import-EnvFile -Path $EnvPath
}
if ($RuntimeEnvPath) {
    Import-EnvFile -Path $RuntimeEnvPath
}

$DbPath = [Environment]::GetEnvironmentVariable("VECCORE_RAG_DB_PATH", "Process")
if ($DbPath -and -not [System.IO.Path]::IsPathRooted($DbPath)) {
    [Environment]::SetEnvironmentVariable(
        "VECCORE_RAG_DB_PATH",
        (Join-Path $PathRoot $DbPath),
        "Process"
    )
}

$GraphDbPath = [Environment]::GetEnvironmentVariable("VECCORE_GRAPH_RAG_DB_PATH", "Process")
if ($GraphDbPath -and -not [System.IO.Path]::IsPathRooted($GraphDbPath)) {
    [Environment]::SetEnvironmentVariable(
        "VECCORE_GRAPH_RAG_DB_PATH",
        (Join-Path $PathRoot $GraphDbPath),
        "Process"
    )
}

$RawMdDir = [Environment]::GetEnvironmentVariable("VECCORE_RAW_MD_DIR", "Process")
if ($RawMdDir -and -not [System.IO.Path]::IsPathRooted($RawMdDir)) {
    [Environment]::SetEnvironmentVariable(
        "VECCORE_RAW_MD_DIR",
        (Join-Path $PathRoot $RawMdDir),
        "Process"
    )
}
