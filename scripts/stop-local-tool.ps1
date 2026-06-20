param(
    [int]$ApiPort = 8765,
    [int]$WebPort = 5173,
    [switch]$WhatIfOnly
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Ports = @($ApiPort, $WebPort)

function Get-ListenerProcess {
    param([int]$Port)

    $connections = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    foreach ($connection in $connections) {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId = $($connection.OwningProcess)" -ErrorAction SilentlyContinue
        if ($null -eq $process) {
            continue
        }
        [pscustomobject]@{
            Port = $Port
            ProcessId = [int]$process.ProcessId
            Name = $process.Name
            CommandLine = [string]$process.CommandLine
        }
    }
}

function Test-UniRagProcess {
    param([pscustomobject]$ProcessInfo)

    $command = $ProcessInfo.CommandLine
    if (-not $command) {
        return $false
    }
    $normalizedRoot = $Root.Replace("\", "\\")
    return (
        $command -like "*$Root*" -or
        $command -like "*$normalizedRoot*" -or
        $command -like "*veccore.console_api.app*" -or
        $command -like "*veccore.console_api*" -or
        ($ProcessInfo.Port -eq $WebPort -and $command -like "*vite*")
    )
}

$targets = @()
foreach ($port in $Ports) {
    $listeners = @(Get-ListenerProcess -Port $port)
    if ($listeners.Count -eq 0) {
        Write-Host "No listener on port $port."
        continue
    }
    foreach ($listener in $listeners) {
        if (Test-UniRagProcess -ProcessInfo $listener) {
            $targets += $listener
        } else {
            Write-Host "Skip port $($listener.Port) PID $($listener.ProcessId): command line does not look like UniRAG." -ForegroundColor Yellow
        }
    }
}

$targets = $targets | Sort-Object ProcessId -Unique
if ($targets.Count -eq 0) {
    Write-Host "No UniRAG local tool processes found on ports $($Ports -join ', ')."
    exit 0
}

foreach ($target in $targets) {
    Write-Host "Stopping UniRAG process on port $($target.Port): PID $($target.ProcessId) $($target.Name)"
    if (-not $WhatIfOnly) {
        Stop-Process -Id $target.ProcessId -Force -ErrorAction Stop
    }
}

if ($WhatIfOnly) {
    Write-Host "WhatIfOnly enabled; no process was stopped."
} else {
    Write-Host "UniRAG local tool stop command finished."
}
