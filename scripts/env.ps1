<#
.SYNOPSIS
    环境固化（F-140 / FP-001）。

.DESCRIPTION
    把工具链、临时目录与构建产物目录钉死，保证构建不依赖用户目录、不污染 vendor/。

    **可写性事实（批次 1 实测，EV-007）**：门禁宿主 shell（`DESKTOP-RA59GDS\PC`）
    对 `D:\majiang` 全树只读——`scripts/`、`.tmp`、`data/`、`.build` 一律 `Access denied`；
    唯一可写的是平台临时目录。因此：
      * TMP/TEMP 走三级探测，本环境落到第 3 级（平台临时目录）；
      * CARGO_TARGET_DIR 优先 `.build`，不可写则落到 `$TMP/rimj-build`；
      * `RIMJ_REPO_WRITABLE` 暴露仓库是否可写，供 build.ps1 决定是否使用 TMP 镜像。

    本文件既可 dot-source（`. .\scripts\env.ps1`）也可 -File 执行。
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'

$RepoRoot = Split-Path -Parent -Path $PSScriptRoot

$env:RIMJ_REPO_ROOT = $RepoRoot
$env:RIMJ_RUST_TARGET = '+stable-x86_64-pc-windows-gnu'
$env:RIMJ_CARGO = Join-Path $RepoRoot '.rust\cargo\bin\cargo.exe'

# 只读环境下不强行创建目录（会抛 Access denied），先探测再决定。
function Test-WritableDirectory {
    param([Parameter(Mandatory)][string]$Directory, [switch]$Create)
    try {
        if (-not (Test-Path -LiteralPath $Directory)) {
            if (-not $Create) { return $false }
            New-Item -ItemType Directory -Force -Path $Directory -ErrorAction Stop | Out-Null
        }
        $probe = Join-Path $Directory ('rimj-probe-' + [guid]::NewGuid().ToString('N') + '.tmp')
        Set-Content -LiteralPath $probe -Value 'ok' -Encoding ascii -ErrorAction Stop
        Remove-Item -LiteralPath $probe -Force -ErrorAction Stop
        return $true
    }
    catch {
        return $false
    }
}

# ---- 1) 仓库可写性 -------------------------------------------------
$env:RIMJ_REPO_WRITABLE = if (Test-WritableDirectory -Directory $RepoRoot) { '1' } else { '0' }

# ---- 2) TMP/TEMP 三级探测（C2） -------------------------------------
$TmpChosen = $null
$TmpTier = 'none'
foreach ($candidate in @(
        @{ Path = (Join-Path $RepoRoot '.tmp'); Tier = '1:.tmp' },
        @{ Path = (Join-Path $RepoRoot 'data\tmp'); Tier = '2:data/tmp' },
        @{ Path = $env:TEMP; Tier = '3:platform-temp' }
    )) {
    if ([string]::IsNullOrWhiteSpace($candidate.Path)) { continue }
    if (Test-WritableDirectory -Directory $candidate.Path -Create) {
        $TmpChosen = $candidate.Path
        $TmpTier = $candidate.Tier
        break
    }
}
if ($null -eq $TmpChosen) {
    throw 'TMP 三级探测全部失败（.tmp / data/tmp / 平台临时目录均不可写）：feasibility C2 不可回退项，需人工介入。'
}
$env:TMP = $TmpChosen
$env:TEMP = $TmpChosen
$env:RIMJ_TMP_TIER = $TmpTier

# ---- 3) 工具链根 ---------------------------------------------------
$env:CARGO_HOME = Join-Path $RepoRoot '.rust\cargo'
$env:RUSTUP_HOME = Join-Path $RepoRoot '.rust\rustup'
if (-not (Test-Path -LiteralPath $env:RIMJ_CARGO)) {
    $env:RIMJ_CARGO = 'cargo'
}

# ---- 4) PATH：本地 cargo/bin 优先，其次 GNU 链接器 -------------------
$CargoBin = Join-Path $env:CARGO_HOME 'bin'
$pathParts = @($CargoBin, 'C:\mingw64\bin') + ($env:PATH -split ';' | Where-Object { $_ -ne '' })
$env:PATH = (($pathParts | Where-Object { $_ -ne '' }) | Select-Object -Unique) -join ';'

# ---- 5) 构建产物目录：优先 .build，不可写则落 TMP -------------------
$buildDir = Join-Path $RepoRoot '.build'
if (-not (Test-WritableDirectory -Directory $buildDir -Create)) {
    $buildDir = Join-Path $TmpChosen 'rimj-build'
    New-Item -ItemType Directory -Force -Path $buildDir -ErrorAction SilentlyContinue | Out-Null
}
$env:CARGO_TARGET_DIR = $buildDir
