<#
.SYNOPSIS
    引擎万局压测封装（F-145 / FP-004 / ESC-001）。
.DESCRIPTION
    跑 `examples/wanju_stress`（release），解析单局均值、P50/P95 与 I1~I6 逐项 µs，
    并原样打印，供 Q-006「单局均值是否 <2ms」判断。
.PARAMETER Games
    局数（默认 10000，与澄清件 Q-006「引擎层万局 0 失败」一致；小样本仅作排查用）。
#>
[CmdletBinding()]
param(
    [int]$Games = 10000
)

$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'lib.ps1')
. (Join-Path $PSScriptRoot 'env.ps1')

$RepoRoot = $env:RIMJ_REPO_ROOT
$RustTarget = $env:RIMJ_RUST_TARGET
$Cargo = $env:RIMJ_CARGO

Write-Log '===== engine stress ====='
Write-Log "games            = $Games"

$manifest = Sync-BridgeMirror -RepoRoot $RepoRoot -TmpRoot $env:TMP
$code = Invoke-Step -Label 'wanju-stress' -Command $Cargo -Arguments @(
    $RustTarget, 'run', '--release', '--offline', '--all-features',
    '--manifest-path', $manifest, '--example', 'wanju_stress', '--', '--games', "$Games"
)
if ($code -ne 0) {
    Write-Log "RESULT: FAIL (wanju_stress exit=$code)"
    exit $code
}
Write-Log 'RESULT: OK'
exit 0
