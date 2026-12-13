<#
.SYNOPSIS
    规则服务器启动（F-142 / FP-016）：`-Port/-Seed/-Preset/-Players` → `python -X utf8 -m rimj.main`。
.DESCRIPTION
    **批次 1 占位**：Python 侧 `src/rimj/main.py` 在批次 3 实现。本脚本参数签名按设计定死，
    未就绪时打印 SKIP 并以 0 退出（明确标注 SKIP，不伪装成功）。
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

$code = Invoke-Step -Label 'serve' -Command 'python' -Arguments @(
    '-X', 'utf8', '-m', 'rimj.main',
    '--port', "$Port", '--seed', "$Seed", '--preset', $Preset, '--players', $Players
) -WorkDir (Join-Path $RepoRoot 'src')
if ($code -ne 0) {
    Write-Log "RESULT: FAIL (serve exit=$code)"
    exit $code
}
Write-Log 'RESULT: OK'
exit 0
