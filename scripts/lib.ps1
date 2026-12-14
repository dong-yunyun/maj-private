<#
.SYNOPSIS
    脚本公共库：日志、子进程调用、TMP 镜像同步（被 build.ps1 / test.ps1 / stress_*.ps1 复用）。
.DESCRIPTION
    宿主 shell 受限沙箱的两条硬约束（批次 1 实测 EV-007/EV-008/EV-012）：
      1) 禁止用**命名管道**捕获子进程输出 → 用 .NET `Process` 继承 stdio；
      2) 被赋值接收的函数会吞掉其 `Write-Output` → 日志一律 `[Console]::Out` 直写。
#>

function Write-Log {
    param([AllowEmptyString()][string]$Text)
    [Console]::Out.WriteLine($Text)
}

# 启动子进程并返回其退出码；stdout/stderr 继承到当前控制台。
# -TimeoutMs > 0 时到点强制结束并返回 124（防止单步吃满整槽时间预算、丢失后续步骤证据）。
function Invoke-Step {
    param(
        [Parameter(Mandatory)][string]$Label,
        [Parameter(Mandatory)][string]$Command,
        [string[]]$Arguments = @(),
        [string]$WorkDir,
        [int]$TimeoutMs = 0
    )
    $quoted = foreach ($a in $Arguments) {
        if ($a -match '[\s"]') { '"' + ($a -replace '"', '\"') + '"' } else { $a }
    }
    Write-Log "----- [$Label] $Command $($quoted -join ' ') -----"
    $code = 900
    try {
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = $Command
        $psi.Arguments = ($quoted -join ' ')
        $psi.UseShellExecute = $false
        $psi.RedirectStandardOutput = $false
        $psi.RedirectStandardError = $false
        if ($WorkDir) { $psi.WorkingDirectory = $WorkDir }
        $proc = [System.Diagnostics.Process]::Start($psi)
        if ($TimeoutMs -gt 0) {
            if (-not $proc.WaitForExit($TimeoutMs)) {
                Write-Log "STEP-TIMEOUT: [$Label] exceeded ${TimeoutMs}ms, killing (退出码按 124 记)"
                try { $proc.Kill() } catch { }
                $code = 124
            }
            else {
                $code = $proc.ExitCode
            }
        }
        else {
            $proc.WaitForExit()
            $code = $proc.ExitCode
        }
    }
    catch {
        Write-Log "STEP-ERROR: $($_.Exception.Message)"
        $code = 900
    }
    Write-Log "----- [$Label] exit=$code -----"
    return $code
}

<#
.SYNOPSIS
    把 `engine-bridge/` 同步到 TMP 镜像并返回镜像内 manifest 路径。
.DESCRIPTION
    门禁宿主 shell 对 D:\majiang 只读（EV-007），而 cargo 必须为新 crate 写出
    `engine-bridge/Cargo.lock`。镜像与原仓库同构（`vendor` 为目录联接、失败则复制），
    因此 `path = "../vendor/riichi-mahjong"` 原样成立，且仓库内 vendor 保持零写入。
#>
function Sync-BridgeMirror {
    param(
        [Parameter(Mandatory)][string]$RepoRoot,
        [Parameter(Mandatory)][string]$TmpRoot
    )
    $mirror = Join-Path $TmpRoot 'rimj-mirror'
    New-Item -ItemType Directory -Force -Path $mirror -ErrorAction SilentlyContinue | Out-Null
    $mirrorVendor = Join-Path $mirror 'vendor'
    if (-not (Test-Path -LiteralPath $mirrorVendor)) {
        try {
            New-Item -ItemType Junction -Path $mirrorVendor -Target (Join-Path $RepoRoot 'vendor') -ErrorAction Stop | Out-Null
            Write-Log "mirror_vendor       = junction -> $RepoRoot\vendor"
        }
        catch {
            Write-Log "mirror_vendor       = junction denied ($($_.Exception.Message)); copying"
            Copy-Item -LiteralPath (Join-Path $RepoRoot 'vendor') -Destination $mirrorVendor -Recurse -Force
        }
    }
    else {
        Write-Log "mirror_vendor       = junction -> $RepoRoot\vendor"
    }

    $mirrorBridge = Join-Path $mirror 'engine-bridge'
    if (Test-Path -LiteralPath $mirrorBridge) { Remove-Item -LiteralPath $mirrorBridge -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $mirrorBridge | Out-Null
    foreach ($item in @('Cargo.toml', 'src', 'tests', 'examples', 'contracts')) {
        $source = Join-Path $RepoRoot "engine-bridge\$item"
        if (Test-Path -LiteralPath $source) {
            Copy-Item -LiteralPath $source -Destination $mirrorBridge -Recurse -Force
        }
    }
    Write-Log "mirror_bridge       = $mirrorBridge"
    return (Join-Path $mirrorBridge 'Cargo.toml')
}
