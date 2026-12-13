<#
.SYNOPSIS
    源码提交封装（开发收尾：把实现提交到需求分支，并跑一次 nfr 压测留证）。

.DESCRIPTION
    顺序固定，不得调整：
      1) 复用 lib.ps1 / env.ps1：子进程一律用 .NET `Process` 继承 stdio，
         退出码从同一个 Process 对象读（`Start-Process -PassThru` 的 ExitCode 恒 null）；
      2) 在 `<repo>\.build` 下真建真删一个探针文件（复用 env.ps1 的 `Test-WritableDirectory`），
         打印与 build.ps1 同一措辞的 `repo_write_probe = OK|DENIED`；
      3) DENIED → 打印只读诊断（HEAD / status 行数 / `.git` 可写性 / ACL）+ 修复建议，
         **仍然**执行第 5 步（保证 nfr 证据有效），最终退出码 1；
         不尝试任何绕过写权限的手段（诊断只用只读命令）；
      4) OK → `git add -A` + `git commit`（无变更 / nothing to commit 视为成功），
         打印 HEAD 与 `git status --porcelain` 行数；
      5) 无论上面结果，最后执行 `scripts/stress_engine.ps1` 并透传其退出码。

    宿主 shell 不能建命名管道（lib.ps1 约束 1），所以子命令的 stdout/stderr 由 `cmd /c`
    重定向落盘再 `Get-Content` 读回，不经过管道；进程本身仍由 lib.ps1 的 `Invoke-Step` 起。

.PARAMETER Message
    提交信息。经 `-F <UTF-8 文件>` 传递，避免 cmd 控制台代码页把中文打成乱码。
#>
[CmdletBinding()]
param(
    [string]$Message = 'feat(riichi-engine): S0~S9 实现与五槽门禁接线'
)

$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'lib.ps1')
. (Join-Path $PSScriptRoot 'env.ps1')

$RepoRoot = $env:RIMJ_REPO_ROOT
$TmpRoot = $env:TMP

$who = 'PC'
try { $who = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name } catch { }

Write-Log '===== repo commit ====='
Write-Log "repo_root            = $RepoRoot"
Write-Log "repo_writable_env    = $env:RIMJ_REPO_WRITABLE"
Write-Log "tmp                  = $TmpRoot"
Write-Log "user                 = $who"

function Show-Lines {
    param([string[]]$Lines, [int]$Max = 200)
    $shown = 0
    foreach ($l in $Lines) {
        if ($shown -ge $Max) { Write-Log "  ... (truncated, total $($Lines.Count) line(s))"; break }
        Write-Log "  $l"
        $shown++
    }
}

# 起一条任意命令，stdout/stderr 由 cmd 重定向到 TMP 文件（不经管道），回读后返回退出码与输出行。
# `-Quiet` 只取退出码/行数不打印；`-Encoding oem` 用于 cmd 内建命令的本地代码页输出。
function Invoke-CaptureToFile {
    param(
        [Parameter(Mandatory)][string]$Label,
        [Parameter(Mandatory)][string]$CommandLine,
        [string]$Encoding = 'utf8',
        [int]$MaxShow = 200,
        [switch]$Quiet
    )
    $stamp = [guid]::NewGuid().ToString('N')
    $outFile = Join-Path $TmpRoot "cap-$stamp.out"
    $batFile = Join-Path $TmpRoot "cap-$stamp.bat"
    Set-Content -LiteralPath $batFile -Encoding ascii -Value @(
        '@echo off',
        "$CommandLine > `"$outFile`" 2>&1"
    )
    $code = Invoke-Step -Label $Label -Command 'cmd.exe' -Arguments @('/c', $batFile)
    $lines = @()
    if (Test-Path -LiteralPath $outFile) {
        try { $lines = @(Get-Content -LiteralPath $outFile -Encoding $Encoding) }
        catch { $lines = @(Get-Content -LiteralPath $outFile) }
    }
    Remove-Item -LiteralPath $outFile -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $batFile -Force -ErrorAction SilentlyContinue
    if (-not $Quiet) { Show-Lines -Lines $lines -Max $MaxShow }
    return [pscustomobject]@{ Code = $code; Lines = $lines }
}

function Invoke-GitCapture {
    param(
        [Parameter(Mandatory)][string]$Label,
        [Parameter(Mandatory)][string[]]$Arguments,
        [int]$MaxShow = 200,
        [switch]$Quiet
    )
    $line = "git -C `"$RepoRoot`" $($Arguments -join ' ')"
    return Invoke-CaptureToFile -Label $Label -CommandLine $line -MaxShow $MaxShow -Quiet:$Quiet
}

# ---- 1) 写权限探针（确定性判据；措辞同 build.ps1）------------------------
$probeDir = Join-Path $RepoRoot '.build'
$probeOk = Test-WritableDirectory -Directory $probeDir -Create
if ($probeOk) {
    Write-Log "repo_write_probe     = OK ($probeDir)"
}
else {
    Write-Log "repo_write_probe     = DENIED ($probeDir not writable for $who)"
}
$rootOk = Test-WritableDirectory -Directory $RepoRoot
$gitDirOk = Test-WritableDirectory -Directory (Join-Path $RepoRoot '.git')
Write-Log "probe_repo_root      = $(if ($rootOk) { 'OK' } else { 'DENIED' })"
Write-Log "probe_git_dir        = $(if ($gitDirOk) { 'OK' } else { 'DENIED' })"

# ---- 2) .gitignore 覆盖检查（运行时产物不得入库）--------------------------
$ignorePath = Join-Path $RepoRoot '.gitignore'
$requiredIgnores = @('.build/', '.tmp/', 'data/records/', 'data/golden/', '__pycache__/',
    'rimj-records/', 'rimj-checks/', '.rust/')
if (Test-Path -LiteralPath $ignorePath) {
    $ignoreLines = @(Get-Content -LiteralPath $ignorePath)
    $missing = @()
    foreach ($pattern in $requiredIgnores) {
        $hit = $false
        foreach ($l in $ignoreLines) {
            if ($l.Trim() -eq $pattern) { $hit = $true; break }
        }
        if (-not $hit) { $missing += $pattern }
    }
    if ($missing.Count -eq 0) {
        Write-Log "gitignore_covered    = all ($($requiredIgnores.Count) patterns)"
    }
    else {
        Write-Log "gitignore_covered    = MISSING ($($missing -join ', '))"
    }
}
else {
    Write-Log 'gitignore_covered    = MISSING (.gitignore absent)'
}

# ---- 3) 工作区 / 忽略规则只读诊断（两种情况都打印，不写入）------------------
$statusBefore = Invoke-GitCapture -Label 'git-status' -Arguments @('status', '--porcelain') -MaxShow 40
Write-Log "git_status_pending   = $($statusBefore.Lines.Count) line(s)"
$trackedRust = Invoke-GitCapture -Label 'git-ls-files-rust' -Arguments @('ls-files', '.rust') -Quiet
Write-Log "git_tracked_rust     = $($trackedRust.Lines.Count) file(s)"
$checkIgnore = Invoke-GitCapture -Label 'git-check-ignore' -Arguments @(
    'check-ignore', '-v', '.rust/cargo/registry', '.build/probe', 'data/records/x',
    'data/golden/x', '__pycache__/x.pyc', 'rimj-records/x', 'rimj-checks/x'
) -MaxShow 20 -Quiet
Write-Log "git_ignore_verified  = $($checkIgnore.Lines.Count)/7 runtime path(s) matched by rules"
Show-Lines -Lines $checkIgnore.Lines -Max 20

# ---- 4) 提交（DENIED 时只做只读诊断，明确失败，不绕过）--------------------
$commitCode = 0
if ($probeOk) {
    if ($statusBefore.Lines.Count -eq 0) {
        Write-Log 'git_commit           = skipped (working tree already clean)'
    }
    else {
        $addResult = Invoke-GitCapture -Label 'git-add' -Arguments @('add', '-A') -Quiet
        $commitCode = $addResult.Code
        if ($addResult.Code -eq 0) {
            $msgFile = Join-Path $TmpRoot 'git-commit-msg.txt'
            Set-Content -LiteralPath $msgFile -Value $Message -Encoding utf8 -ErrorAction Stop
            $commitResult = Invoke-GitCapture -Label 'git-commit' -Arguments @('commit', '-F', "`"$msgFile`"") -MaxShow 60
            $commitCode = $commitResult.Code
            if ($commitCode -ne 0) {
                $joined = ($commitResult.Lines -join ' ')
                if ($joined -match 'nothing to commit' -or $joined -match 'nothing added to commit') {
                    Write-Log 'git_commit           = nothing to commit -> treated as success'
                    $commitCode = 0
                }
            }
        }
    }
    Invoke-GitCapture -Label 'git-log-1' -Arguments @('log', '-1', '--oneline') | Out-Null
    $statusAfter = Invoke-GitCapture -Label 'git-status-after' -Arguments @('status', '--porcelain') -Quiet
    Write-Log "git_status_after     = $($statusAfter.Lines.Count) line(s)"
    if ($statusAfter.Lines.Count -gt 0) { Show-Lines -Lines $statusAfter.Lines -Max 40 }
}
else {
    Invoke-GitCapture -Label 'git-log-1' -Arguments @('log', '-1', '--oneline')
    Invoke-CaptureToFile -Label 'icacls' -CommandLine "icacls `"$RepoRoot`"" -Encoding oem -MaxShow 40
    Write-Log 'COMMIT: DENIED — 仓库当前对宿主账户只读，无法 git add/commit。'
    Write-Log 'COMMIT: 这是 ACL 问题，不是代码问题；本脚本只用只读命令做诊断，不绕过写权限。'
    Write-Log 'COMMIT: 修复（以仓库提出人身份在宿主账户上执行）：'
    Write-Log "COMMIT:   icacls `"$RepoRoot`" /grant `"${who}:(OI)(CI)F`" /T"
    Write-Log 'COMMIT: 授权生效后重跑本脚本即可。'
    $commitCode = 1
}

# ---- 5) 压测（无论提交结果如何都跑，保证 nfr 证据是真实 per_round 数值）------
$stressScript = Join-Path $PSScriptRoot 'stress_engine.ps1'
$pwshExe = Join-Path $PSHOME 'pwsh.exe'
if (-not (Test-Path -LiteralPath $pwshExe)) { $pwshExe = 'pwsh' }
$stressCode = Invoke-Step -Label 'stress-engine' -Command $pwshExe -Arguments @(
    '-NoProfile', '-File', $stressScript
)

$exitCode = $stressCode
if ($commitCode -ne 0 -and $exitCode -eq 0) { $exitCode = $commitCode }
if ($exitCode -eq 0) {
    Write-Log 'RESULT: OK'
}
else {
    Write-Log "RESULT: FAIL (commit=$commitCode stress=$stressCode exit=$exitCode)"
}
exit $exitCode
