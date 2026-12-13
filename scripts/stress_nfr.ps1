<#
.SYNOPSIS
    Q-006 三档 NFR 串跑（测试角色新增；REQ-805 / TP-058 / TP-059）。

.DESCRIPTION
    第一档 引擎层：调用 `scripts/stress_engine.ps1`（万局，判据 per_round mean < 2ms）。
    第二档 会话层：`tests/nfr/session_stress.py`（千局，判据 per_round P95 < 50ms 且 0 失败；
                    per_game 同列打印但**不作判据**——口径见脚本头注释与 ESC-005）。
    第三档 WS 链路：`tests/nfr/link_stress.py`（百局真实 socket，判据 0 失败）。

    任一档非 0 即整体非 0；每档都把自己的真值打到 stderr（`req_verify` 证据只保留 stdout 尾部）。

.PARAMETER SessionGames
    第二档局数（默认 1000，与 Q-006 一致；小样本仅作排查用）。
.PARAMETER LinkGames
    第三档局数（默认 100，与 Q-006 一致）。
#>
[CmdletBinding()]
param(
    [int]$SessionGames = 1000,
    [int]$LinkGames = 100
)

$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'lib.ps1')
. (Join-Path $PSScriptRoot 'env.ps1')

$RepoRoot = $env:RIMJ_REPO_ROOT
$RustTarget = $env:RIMJ_RUST_TARGET
$Cargo = $env:RIMJ_CARGO

$failed = 0

# ---- 第一档：引擎层万局 ------------------------------------------------
Write-Log '===== NFR tier 1: engine 10000 games ====='
$code = Invoke-Step -Label 'nfr-tier1-engine' -Command 'pwsh' -Arguments @(
    '-NoProfile', '-File', (Join-Path $PSScriptRoot 'stress_engine.ps1')
)
if ($code -ne 0) { $failed += 1 }

# ---- 第二/三档需要桥接可执行文件（镜像内 release 构建） ----------------
$manifest = Sync-BridgeMirror -RepoRoot $RepoRoot -TmpRoot $env:TMP
$code = Invoke-Step -Label 'nfr-bridge-bin' -Command $Cargo -Arguments @(
    $RustTarget, 'build', '--release', '--offline', '--all-features',
    '--bin', 'riichi-bridge', '--manifest-path', $manifest
)
if ($code -ne 0) {
    Write-Log "RESULT: FAIL (bridge build exit=$code)"
    exit $code
}
$env:RIMJ_BRIDGE_BIN = Join-Path $env:CARGO_TARGET_DIR 'release\riichi-bridge.exe'
Write-Log "bridge_bin = $env:RIMJ_BRIDGE_BIN"

# ---- 第二档：会话层千局 ------------------------------------------------
Write-Log '===== NFR tier 2: session ====='
$code = Invoke-Step -Label 'nfr-tier2-session' -Command 'python' -Arguments @(
    '-X', 'utf8', '-B', (Join-Path $RepoRoot 'tests\nfr\session_stress.py'),
    '--games', "$SessionGames"
)
if ($code -ne 0) { $failed += 1 }

# ---- 第三档：WS 链路百局 ----------------------------------------------
Write-Log '===== NFR tier 3: link ====='
$code = Invoke-Step -Label 'nfr-tier3-link' -Command 'python' -Arguments @(
    '-X', 'utf8', '-B', (Join-Path $RepoRoot 'tests\nfr\link_stress.py'),
    '--games', "$LinkGames"
)
if ($code -ne 0) { $failed += 1 }

if ($failed -ne 0) {
    Write-Log "RESULT: FAIL ($failed failing tier(s))"
    exit 1
}
Write-Log 'RESULT: OK'
exit 0
