<#
.SYNOPSIS
    停止正在运行的麻将服务：按监听端口定位进程，终止整个进程树并清理残留桥接子进程。
.DESCRIPTION
    用于在任意 PowerShell 窗口关闭用 scripts\serve.ps1 启动的服务（前台 Ctrl+C 之外的后备方式）。
      * 只按端口定位：Get-NetTCPConnection -LocalPort <Port> -State Listen → OwningProcess 去重；
      * 进程树终止优先用 .NET `Process.Kill($true)`（PowerShell 7），失败回退 Stop-Process -Force；
      * 仅当确实找到监听该端口的服务进程时，才兜底清理残留的 `riichi-bridge` 进程。
        判断依据：本仓库是唯一使用 `riichi-bridge` 进程名的项目，且该进程只应作为本服务
        （或其派生的重放桥接）存在；没有服务监听时不清理，避免在端口空闲时误杀无关进程。
#>
[CmdletBinding()]
param(
    [int]$Port = 8765
)

$ErrorActionPreference = 'Stop'

Write-Host "===== stop (port=$Port) ====="

# 监听该端口的进程（OwningProcess 去重；排除 System Idle 的 0）
$listeners = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess -Unique |
    Where-Object { $_ -gt 0 })

if ($listeners.Count -eq 0) {
    Write-Host "端口 $Port 上没有服务在运行。"
    exit 0
}

$failed = @()
foreach ($targetPid in $listeners) {
    $proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
    if ($null -eq $proc) {
        Write-Host "PID $targetPid 已不存在（可能刚退出），跳过。"
        continue
    }
    $name = $proc.ProcessName
    try {
        # PowerShell 7 / .NET Core：Kill(true) 终止整个进程树，一并带走 riichi-bridge.exe 子进程。
        $proc.Kill($true)
    }
    catch {
        Write-Host "PID $targetPid ($name) 进程树终止失败：$($_.Exception.Message)；回退 Stop-Process -Force"
        try {
            Stop-Process -Id $targetPid -Force -ErrorAction Stop
        }
        catch {
            if ($null -ne (Get-Process -Id $targetPid -ErrorAction SilentlyContinue)) {
                $failed += "PID $targetPid ($name)：$($_.Exception.Message)"
                continue
            }
        }
    }
    try { $proc.WaitForExit(3000) | Out-Null } catch { }

    # 终止后仍存活（例如进程树终止未生效）：最后回退 Stop-Process 并复核。
    if ($null -ne (Get-Process -Id $targetPid -ErrorAction SilentlyContinue)) {
        try {
            Stop-Process -Id $targetPid -Force -ErrorAction Stop
            try { $proc.WaitForExit(1000) | Out-Null } catch { }
        }
        catch {
            $failed += "PID $targetPid ($name)：$($_.Exception.Message)"
            continue
        }
        if ($null -ne (Get-Process -Id $targetPid -ErrorAction SilentlyContinue)) {
            $failed += "PID $targetPid ($name)：终止后进程仍存在"
            continue
        }
    }
    Write-Host "已停止服务：PID $targetPid ($name)，端口 $Port"
}

# 兜底清理可能残留的桥接子进程（仅在本端口确实有服务进程时执行，见文件头说明）。
$bridges = @(Get-Process -Name 'riichi-bridge' -ErrorAction SilentlyContinue)
foreach ($bridge in $bridges) {
    try {
        Stop-Process -Id $bridge.Id -Force -ErrorAction Stop
        Write-Host "已清理残留桥接子进程：PID $($bridge.Id) ($($bridge.ProcessName))"
    }
    catch {
        $failed += "桥接子进程 PID $($bridge.Id)：$($_.Exception.Message)"
    }
}

if ($failed.Count -gt 0) {
    foreach ($item in $failed) {
        Write-Host "停止失败：$item"
    }
    exit 1
}

Write-Host "端口 $Port 已无服务监听，停止完成。"
exit 0
