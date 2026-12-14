<#
.SYNOPSIS
    Q-006 三档 NFR 串跑（测试角色新增；REQ-805 / TP-058 / TP-059）。

.DESCRIPTION
    第一档 引擎层：调用 `scripts/stress_engine.ps1`（万局，判据 per_round mean < 2ms）。
    第二档 会话层：`tests/nfr/session_stress.py`（千局，判据 per_round P95 < 50ms 且 0 失败；
                    per_game 同列打印但**不作判据**——口径见脚本头注释与 ESC-005）。
    第三档 WS 链路：`tests/nfr/link_stress.py`（百局真实 socket，判据 0 失败）。

    任一档非 0 即整体非 0；每档都把自己的真值打到 stderr（`req_verify` 证据只保留 stdout 尾部）。

.PARAMETER Tiers
    要跑的档，逗号分隔：engine / session / link（默认三档全跑）。
    **平台单次命令有 ~600s 时间上限**，三档全跑在实测机器上约 600~700s，
    因此运维上允许分两次采集（如 `-Tiers engine,session` 与 `-Tiers link`），
    报告里按「逐档证据 EV」汇总——判据与局数不因分批而改变。
.PARAMETER SessionGames
    第二档局数（默认 1000，与 Q-006 一致；小样本仅作排查用）。
.PARAMETER LinkGames
    第三档局数（默认 100，与 Q-006 一致）。
#>
[CmdletBinding()]
param(
    [string]$Tiers = 'engine,session,link',
    [int]$SessionGames = 1000,
    [int]$LinkGames = 100
)

$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'lib.ps1')
. (Join-Path $PSScriptRoot 'env.ps1')

$RepoRoot = $env:RIMJ_REPO_ROOT
$RustTarget = $env:RIMJ_RUST_TARGET
$Cargo = $env:RIMJ_CARGO
$Wanted = @($Tiers -split ',' | ForEach-Object { $_.Trim().ToLower() } | Where-Object { $_ })

$failed = 0

# ---- 第一档：引擎层万局 ------------------------------------------------
if ($Wanted -contains 'engine') {
    Write-Log '===== NFR tier 1: engine 10000 games ====='
    $code = Invoke-Step -Label 'nfr-tier1-engine' -Command 'pwsh' -Arguments @(
        '-NoProfile', '-File', (Join-Path $PSScriptRoot 'stress_engine.ps1')
    ) -TimeoutMs 240000
    if ($code -ne 0) { $failed += 1 }
}

# ---- 第二/三档需要桥接可执行文件（镜像内 release 构建） ----------------
if (($Wanted -contains 'session') -or ($Wanted -contains 'link')) {
    $manifest = Sync-BridgeMirror -RepoRoot $RepoRoot -TmpRoot $env:TMP
    $code = Invoke-Step -Label 'nfr-bridge-bin' -Command $Cargo -Arguments @(
        $RustTarget, 'build', '--release', '--offline', '--all-features',
        '--bin', 'riichi-bridge', '--manifest-path', $manifest
    ) -TimeoutMs 240000
    if ($code -ne 0) {
        Write-Log "RESULT: FAIL (bridge build exit=$code)"
        exit $code
    }
    $env:RIMJ_BRIDGE_BIN = Join-Path $env:CARGO_TARGET_DIR 'release\riichi-bridge.exe'
    Write-Log "bridge_bin = $env:RIMJ_BRIDGE_BIN"
}

# ---- 第二档：会话层千局 ------------------------------------------------
if ($Wanted -contains 'session') {
    Write-Log "===== NFR tier 2: session (games=$SessionGames) ====="
    $code = Invoke-Step -Label 'nfr-tier2-session' -Command 'python' -Arguments @(
        '-X', 'utf8', '-B', (Join-Path $RepoRoot 'tests\nfr\session_stress.py'),
        '--games', "$SessionGames"
    ) -TimeoutMs 420000
    if ($code -ne 0) { $failed += 1 }
}

# ---- 第三档：WS 链路百局 ----------------------------------------------
if ($Wanted -contains 'link') {
    Write-Log "===== NFR tier 3: link (games=$LinkGames) ====="
    $code = Invoke-Step -Label 'nfr-tier3-link' -Command 'python' -Arguments @(
        '-X', 'utf8', '-B', (Join-Path $RepoRoot 'tests\nfr\link_stress.py'),
        '--games', "$LinkGames"
    ) -TimeoutMs 520000
    if ($code -ne 0) { $failed += 1 }
}

if ($failed -ne 0) {
    Write-Log "RESULT: FAIL ($failed failing tier(s))"
    exit 1
}
Write-Log 'RESULT: OK'
exit 0
