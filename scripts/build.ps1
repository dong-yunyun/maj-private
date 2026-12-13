<#
.SYNOPSIS
    构建封装（F-141 / FP-001）。不带参数执行 = 门禁 `req_config.build` 的默认行为。

.PARAMETER Task
    env      仅打印环境事实
    probe    env + 在 TMP 内真实编译并运行最小 crate（C2）
    lock     env + 计算 vendor 快照哈希（C5）
    baseline env + 跑引擎自带测试基线（C7，vendor 零写入）
    bridge   env + 在 TMP 镜像内编译 engine-bridge（默认）
    all      env + probe + lock + baseline + bridge
#>
[CmdletBinding()]
param(
    [ValidateSet('env', 'probe', 'lock', 'baseline', 'bridge', 'all')]
    [string]$Task = 'bridge'
)

$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'lib.ps1')
. (Join-Path $PSScriptRoot 'env.ps1')

$RepoRoot = $env:RIMJ_REPO_ROOT
$RustTarget = $env:RIMJ_RUST_TARGET
$Cargo = $env:RIMJ_CARGO
$CargoBin = Join-Path $env:CARGO_HOME 'bin'
$Vendor = Join-Path $RepoRoot 'vendor\riichi-mahjong'

Write-Log '===== environment ====='
Write-Log "repo_root           = $RepoRoot"
Write-Log "repo_writable       = $env:RIMJ_REPO_WRITABLE"
Write-Log "CARGO_HOME          = $env:CARGO_HOME"
Write-Log "RUSTUP_HOME         = $env:RUSTUP_HOME"
Write-Log "CARGO_TARGET_DIR    = $env:CARGO_TARGET_DIR"
Write-Log "TMP                 = $env:TMP"
Write-Log "tmp_tier            = $env:RIMJ_TMP_TIER"
Write-Log "rust_target         = $RustTarget"
Write-Log "cargo               = $Cargo"
Write-Log "task                = $Task"

$staleProbe = Join-Path $RepoRoot '.tmp\probe-fs.txt'
if (Test-Path -LiteralPath $staleProbe) {
    Remove-Item -LiteralPath $staleProbe -Force -ErrorAction SilentlyContinue
    Write-Log 'cleanup             = attempted .tmp/probe-fs.txt'
}

# ---- 写权限探针（ESC-004）：仓库是否已授予当前用户写权限 --------------
# 结论决定 CARGO_TARGET_DIR 走仓库内 `.build` 还是 TMP 回退（见 env.ps1）。
$writeProbeDir = Join-Path $RepoRoot '.build\probe'
try {
    New-Item -ItemType Directory -Force -Path $writeProbeDir -ErrorAction Stop | Out-Null
    $writeProbeFile = Join-Path $writeProbeDir 'probe.txt'
    Set-Content -LiteralPath $writeProbeFile -Value 'ok' -Encoding ascii -ErrorAction Stop
    Remove-Item -LiteralPath $writeProbeFile -Force -ErrorAction Stop
    Write-Log "repo_write_probe     = OK ($writeProbeDir)"
}
catch {
    Write-Log "repo_write_probe     = DENIED ($($_.Exception.Message))"
}

# 临时诊断脚本已由本文件的写权限探针取代；仓库可写时顺手移除（ESC-004 清理项）。
$staleDiag = Join-Path $RepoRoot 'scripts\diag.ps1'
if (Test-Path -LiteralPath $staleDiag) {
    Remove-Item -LiteralPath $staleDiag -Force -ErrorAction SilentlyContinue
    Write-Log "cleanup             = diag.ps1 removed=$(-not (Test-Path -LiteralPath $staleDiag))"
}

if ($Task -eq 'env') {
    Write-Log 'RESULT: OK (env only)'
    exit 0
}

$fail = 0
$fail += Invoke-Step -Label 'cargo-version' -Command $Cargo -Arguments @($RustTarget, '--version')
$fail += Invoke-Step -Label 'rustc-version' -Command (Join-Path $CargoBin 'rustc.exe') -Arguments @($RustTarget, '--version')
$fail += Invoke-Step -Label 'rustup-show' -Command (Join-Path $CargoBin 'rustup.exe') -Arguments @('show')
if ($fail -ne 0) {
    Write-Log "RESULT: FAIL (toolchain probe exit=$fail)"
    exit $fail
}

if ($Task -in @('probe', 'all')) {
    $probeDir = Join-Path $env:TMP 'rimj-probe-crate'
    New-Item -ItemType Directory -Force -Path (Join-Path $probeDir 'src') | Out-Null
    Set-Content -LiteralPath (Join-Path $probeDir 'Cargo.toml') -Encoding utf8 -Value @(
        '[package]', 'name = "probe-crate"', 'version = "0.1.0"', 'edition = "2021"', '', '[dependencies]'
    )
    Set-Content -LiteralPath (Join-Path $probeDir 'src\main.rs') -Encoding utf8 -Value @(
        'fn main() { println!("probe-crate-ok"); }'
    )
    $code = Invoke-Step -Label 'probe-build' -Command $Cargo -Arguments @(
        $RustTarget, 'build', '--offline', '--manifest-path', (Join-Path $probeDir 'Cargo.toml')
    )
    if ($code -ne 0) { Write-Log "RESULT: FAIL (C2 temp-dir exit=$code)"; exit $code }
    $code = Invoke-Step -Label 'probe-run' -Command $Cargo -Arguments @(
        $RustTarget, 'run', '--offline', '--quiet', '--manifest-path', (Join-Path $probeDir 'Cargo.toml')
    )
    if ($code -ne 0) { Write-Log "RESULT: FAIL (C2 temp-dir run exit=$code)"; exit $code }
}

if ($Task -in @('lock', 'all')) {
    Write-Log '----- [lock] vendor snapshot hashes -----'
    $tarball = Join-Path $RepoRoot 'vendor\riichi-mahjong.tar.gz'
    if (Test-Path -LiteralPath $tarball) {
        Write-Log "tarball_sha256    = $((Get-FileHash -LiteralPath $tarball -Algorithm SHA256).Hash.ToLower())"
    }
    else {
        Write-Log 'tarball_sha256    = MISSING'
    }
    $files = @()
    $lockFile = Join-Path $Vendor 'Cargo.lock'
    if (Test-Path -LiteralPath $lockFile) { $files += Get-Item -LiteralPath $lockFile }
    $files += Get-ChildItem -LiteralPath (Join-Path $Vendor 'src') -Recurse -File -Filter *.rs
    $lines = foreach ($f in ($files | Sort-Object FullName)) {
        $rel = $f.FullName.Substring($Vendor.Length).TrimStart('\')
        "$rel $((Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToLower())"
    }
    foreach ($line in $lines) { Write-Log "  $line" }
    $manifestFile = Join-Path $env:TMP 'vendor-manifest.txt'
    Set-Content -LiteralPath $manifestFile -Encoding utf8 -Value $lines
    Write-Log "vendor_files      = $($files.Count)"
    Write-Log "vendor_agg_sha256 = $((Get-FileHash -LiteralPath $manifestFile -Algorithm SHA256).Hash.ToLower())"
}

if ($Task -in @('baseline', 'all')) {
    $code = Invoke-Step -Label 'vendor-test' -Command $Cargo -Arguments @(
        $RustTarget, 'test', '--offline', '--all-features', '--manifest-path', (Join-Path $Vendor 'Cargo.toml')
    )
    if ($code -ne 0) { Write-Log "RESULT: FAIL (C7 baseline exit=$code)"; exit $code }
}

if ($Task -in @('bridge', 'all')) {
    $manifest = Sync-BridgeMirror -RepoRoot $RepoRoot -TmpRoot $env:TMP
    $code = Invoke-Step -Label 'bridge-build' -Command $Cargo -Arguments @(
        $RustTarget, 'build', '--offline', '--all-features', '--manifest-path', $manifest
    )
    if ($code -ne 0) { Write-Log "RESULT: FAIL (engine-bridge build exit=$code)"; exit $code }
    $lockPath = Join-Path (Split-Path -Parent $manifest) 'Cargo.lock'
    if (Test-Path -LiteralPath $lockPath) {
        Write-Log "bridge_lock_sha256  = $((Get-FileHash -LiteralPath $lockPath -Algorithm SHA256).Hash.ToLower())"
        Write-Log "bridge_lock_lines   = $((Get-Content -LiteralPath $lockPath).Count)"
    }
}

Write-Log 'RESULT: OK'
exit 0
