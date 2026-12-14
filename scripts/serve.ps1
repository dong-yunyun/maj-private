<#
.SYNOPSIS
    规则服务器启动（F-142 / FP-016）：`-Port/-Seed/-Preset/-Players` → `python -X utf8 -m rimj.main`。
.DESCRIPTION
    Python 侧 `src/rimj/main.py` 未就绪时打印 SKIP 并以 0 退出（明确标注 SKIP，不伪装成功）。
    启动后轮询等待子进程退出，按 Ctrl+C 可中断并终止整个进程树（含 `riichi-bridge.exe`）。
    若终端无响应，可另开窗口运行 `scripts\stop.ps1 -Port <端口>`。
#>
[CmdletBinding()]
param(
    [int]$Port = 8765,
    [long]$Seed = 20261214,
    [string]$Preset = 'majsoul',
    [string]$Players = 'human,random,random,random'
)

$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'lib.ps1')
. (Join-Path $PSScriptRoot 'env.ps1')

$RepoRoot = $env:RIMJ_REPO_ROOT
$entry = Join-Path $RepoRoot 'src\rimj\main.py'

Write-Log '===== serve ====='
Write-Log "port    = $Port"
Write-Log "seed    = $Seed"
Write-Log "preset  = $Preset"
Write-Log "players = $Players"

if (-not (Test-Path -LiteralPath $entry)) {
    Write-Log "SKIP: $entry 不存在（Python 侧批次 3 实现）；参数签名已按 F-142 定好"
    exit 0
}

Write-Log "按 Ctrl+C 停止；若终端无响应，可另开窗口运行 scripts\stop.ps1 -Port $Port"

# 不用 Invoke-Step 的无参 WaitForExit()：阻塞期间 PowerShell 的 Ctrl+C 不能可靠地终止
# 这个 .NET 子进程，也不会清理它派生的 riichi-bridge.exe。改为轮询 HasExited +
# Start-Sleep，让 Ctrl+C（PipelineStoppedException）能跳出循环并在 finally 中终止进程树。
$serveArgs = @(
    '-X', 'utf8', '-m', 'rimj.main',
    '--port', "$Port", '--seed', "$Seed", '--preset', $Preset, '--players', $Players
)
$quoted = foreach ($a in $serveArgs) {
    if ($a -match '[\s"]') { '"' + ($a -replace '"', '\"') + '"' } else { $a }
}
Write-Log "----- [serve] python $($quoted -join ' ') -----"

$code = 900
$proc = $null
try {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = 'python'
    $psi.Arguments = ($quoted -join ' ')
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $false
    $psi.RedirectStandardError = $false
    $psi.WorkingDirectory = Join-Path $RepoRoot 'src'
    $proc = [System.Diagnostics.Process]::Start($psi)
    while (-not $proc.HasExited) { Start-Sleep -Milliseconds 200 }
    $code = $proc.ExitCode
}
catch [System.Management.Automation.PipelineStoppedException] {
    throw
}
catch {
    Write-Log "STEP-ERROR: $($_.Exception.Message)"
    $code = 900
}
finally {
    if ($null -ne $proc) {
        # 容错：进程可能已自行退出（例如 python 也收到 Ctrl+C 走完自身清理）。
        $procExited = $true
        try { $procExited = $proc.HasExited } catch { $procExited = $true }
        if (-not $procExited) {
            Write-Log '收到中断，正在停止服务（含桥接子进程）...'
            try { $proc.Kill($true) } catch { try { $proc.Kill() } catch { } }
            try { $proc.WaitForExit(3000) | Out-Null } catch { }
        }
    }
}

Write-Log "----- [serve] exit=$code -----"
if ($code -ne 0) {
    Write-Log "RESULT: FAIL (serve exit=$code)"
    exit $code
}
Write-Log 'RESULT: OK'
exit 0
