<#
.SYNOPSIS
    测试聚合入口（F-143 / FP-001）。

.PARAMETER Suite
    static      职责级单源门禁 R1~R7（tests/isolation/check_static.py）+ Python 语法自检
    unit        engine-bridge 单元/集成测试
    functional  真实执行 b01_majsoul / determinism_check / speed_probe
    isolation   隔离/视图白名单测试（待批次 3）
    consistency REQ-804 一致性用例（待批次 3）
    all         static + unit + functional（其余套件待批次 3）
#>
[CmdletBinding()]
param(
    [ValidateSet('static', 'unit', 'functional', 'isolation', 'consistency', 'all')]
    [string]$Suite = 'unit'
)

$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'lib.ps1')
. (Join-Path $PSScriptRoot 'env.ps1')

$RepoRoot = $env:RIMJ_REPO_ROOT
$RustTarget = $env:RIMJ_RUST_TARGET
$Cargo = $env:RIMJ_CARGO

Write-Log "===== test suite=$Suite ====="
Write-Log "repo_writable    = $env:RIMJ_REPO_WRITABLE"
Write-Log "CARGO_TARGET_DIR = $env:CARGO_TARGET_DIR"
Write-Log "TMP              = $env:TMP"

$failed = 0

# ---- static：R1~R7 静态可核查规则（任一违例即非 0） ------------------
if ($Suite -in @('static', 'all')) {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($null -eq $python) {
        Write-Log '----- [static] -----'
        Write-Log '  FAIL: 未找到 python，无法执行 R1~R7 断言（不得以 SKIP 放行）'
        $failed += 1
    }
    else {
        $checker = Join-Path $RepoRoot 'tests\isolation\check_static.py'
        $code = Invoke-Step -Label 'static-r1-r7' -Command 'python' -Arguments @(
            '-X', 'utf8', '-B', $checker
        )
        if ($code -ne 0) { $failed += 1 }

        # F-043：design-p2 §9 的隔离断言（V1~V5 / U1~U6，13 个文件逐条真断言）。
        $isolation = Join-Path $RepoRoot 'tests\isolation\run_isolation.py'
        $code = Invoke-Step -Label 'isolation-v1-v5-u1-u6' -Command 'python' -Arguments @(
            '-X', 'utf8', '-B', $isolation
        )
        if ($code -ne 0) { $failed += 1 }
    }
}

# ---- unit：engine-bridge 测试（TMP 镜像内执行） ---------------------
if ($Suite -in @('unit', 'all')) {
    $manifest = Sync-BridgeMirror -RepoRoot $RepoRoot -TmpRoot $env:TMP
    $code = Invoke-Step -Label 'bridge-test' -Command $Cargo -Arguments @(
        $RustTarget, 'test', '--offline', '--all-features', '--manifest-path', $manifest
    )
    if ($code -ne 0) { $failed += 1 }
}

# ---- functional：真实执行可执行示例（不再 SKIP） ---------------------
if ($Suite -in @('functional', 'all')) {
    $manifest = Sync-BridgeMirror -RepoRoot $RepoRoot -TmpRoot $env:TMP
    foreach ($example in @('b01_majsoul', 'determinism_check', 'speed_probe')) {
        $code = Invoke-Step -Label "example-$example" -Command $Cargo -Arguments @(
            $RustTarget, 'run', '--release', '--offline', '--all-features',
            '--manifest-path', $manifest, '--example', $example
        )
        if ($code -ne 0) { $failed += 1 }
    }

    # 端到端：1 真人（脚本模拟）+ 3 机器打完一整局（含断线重连 / 过期窗口用例）。
    $code = Invoke-Step -Label 'bridge-bin' -Command $Cargo -Arguments @(
        $RustTarget, 'build', '--release', '--offline', '--all-features',
        '--bin', 'riichi-bridge', '--manifest-path', $manifest
    )
    if ($code -ne 0) {
        $failed += 1
    }
    else {
        $env:RIMJ_BRIDGE_BIN = Join-Path $env:CARGO_TARGET_DIR 'release\riichi-bridge.exe'
        # 记录目录由 pwsh 预建：受沙箱限制，Python 侧不能自行创建目录，只能写文件。
        $seedBase = 20261214
        $env:RIMJ_E2E_SEED = "$seedBase"
        $recordsRoot = Join-Path $env:TMP 'rimj-records'
        foreach ($offset in @(0, 1, 2)) {
            New-Item -ItemType Directory -Force -Path (Join-Path $recordsRoot "$($seedBase + $offset)") -ErrorAction SilentlyContinue | Out-Null
        }
        $env:RIMJ_RECORDS_DIR = $recordsRoot
        $code = Invoke-Step -Label 'e2e-full-game' -Command 'python' -Arguments @(
            '-X', 'utf8', '-B', (Join-Path $RepoRoot 'tests\integration\e2e_full_game.py')
        ) -TimeoutMs 180000
        if ($code -ne 0) { $failed += 1 }

        # 服务层 / 视图层检查（WS 六项 + HTTP 五路由 + 观战隔离 + 定时器）。
        # 注意：记录目录必须由 pwsh 预建——沙箱下 Python 不能创建目录（环境绕行，非设计选择）。
        $checkData = Join-Path $env:TMP 'rimj-checks'
        New-Item -ItemType Directory -Force -Path (Join-Path $checkData 'replays\20261214') -ErrorAction SilentlyContinue | Out-Null
        $env:RIMJ_CHECK_DATA = $checkData
        $code = Invoke-Step -Label 'server-checks' -Command 'python' -Arguments @(
            '-X', 'utf8', '-B', (Join-Path $RepoRoot 'tests\server_checks.py')
        ) -TimeoutMs 180000
        if ($code -ne 0) { $failed += 1 }

        # 批次 5：ws_server 连接隔离 / external 崩溃隔离 / heuristic 批量 / 前端静态。
        # 预算 300s：启发式 500 局实测 ≈145s（3.5 games/s）+ 其余检查。
        $code = Invoke-Step -Label 'batch5-checks' -Command 'python' -Arguments @(
            '-X', 'utf8', '-B', (Join-Path $RepoRoot 'tests\batch5_checks.py')
        ) -TimeoutMs 300000
        if ($code -ne 0) { $failed += 1 }

        # 测试角色独立补盲（REQ-20261214-001 test_design）：目录一律由 pwsh 预建
        # （受沙箱限制 Python 不能建目录），种子目录与探针目录见 tests/independent/ 各脚本头注释。
        foreach ($offset in @(10, 11, 12, 13)) {
            New-Item -ItemType Directory -Force -Path (Join-Path $recordsRoot "$($seedBase + $offset)") -ErrorAction SilentlyContinue | Out-Null
        }
        $probeRoot = Join-Path $checkData 'probe'
        foreach ($name in @('424242', '515151', 'records')) {
            New-Item -ItemType Directory -Force -Path (Join-Path $probeRoot $name) -ErrorAction SilentlyContinue | Out-Null
        }
        $env:RIMJ_PROBE_DIR = $probeRoot
        # 独立补盲用例的逐条结论落 TMP，末尾统一回显——门禁日志按尾部截断，
        # 前几个脚本的 FAIL 明细会被 cargo/产品日志挤掉（EV-137/139/140 实测）。
        $resultDir = Join-Path $checkData 'indep-results'
        New-Item -ItemType Directory -Force -Path $resultDir -ErrorAction SilentlyContinue | Out-Null
        $env:RIMJ_RESULT_DIR = $resultDir

        # 批次 6：真实监听 + 真实 socket 的 WS Upgrade 串联（含 /healthz 的 invariant_seq）。
        $env:RIMJ_RECORDS_DIR = $recordsRoot
        $code = Invoke-Step -Label 'serve-smoke' -Command 'python' -Arguments @(
            '-X', 'utf8', '-B', (Join-Path $RepoRoot 'tests\serve_smoke.py')
        ) -TimeoutMs 180000
        if ($code -ne 0) { $failed += 1 }

        # F-036：真实 socket 的真人端到端（收 welcome/options → 发 choose → 打到 end）。
        $code = Invoke-Step -Label 'ws-e2e' -Command 'python' -Arguments @(
            '-X', 'utf8', '-B', (Join-Path $RepoRoot 'tests\integration\ws_e2e.py')
        ) -TimeoutMs 180000
        if ($code -ne 0) { $failed += 1 }

        # F-037：快照恢复（杀进程 → restore → 续打终局）+ 复盘三跳转点对账。
        $code = Invoke-Step -Label 'snapshot-replay' -Command 'python' -Arguments @(
            '-X', 'utf8', '-B', (Join-Path $RepoRoot 'tests\integration\snapshot_replay_case.py')
        ) -TimeoutMs 240000
        if ($code -ne 0) { $failed += 1 }

        # 测试角色独立补盲（test_design）：桥接字段语义 / 视图契约互认 / WS 边界用例 /
        # 复盘 HTTP 逐字段与越界 / 会话流与座位类型接线 / 前端观战条接线 / 可观测性与隐私。
        # 每个脚本内部逐条用例独立留证；一条失败不遮蔽其余用例。单脚本 150s 硬上限：
        # 任一步挂死只判该步失败（退出码 124），不会吃满整槽预算而丢掉后续证据（EV-137 教训）。
        foreach ($script in @(
            'independent\bridge_contract_checks.py',
            'independent\ws_e2e_checks.py',
            'independent\replay_http_checks.py',
            'independent\session_flow_checks.py',
            'independent\web_wiring_checks.py',
            'independent\artifact_gap_checks.py',
            'independent\observability_checks.py'
        )) {
            $label = 'indep-' + [System.IO.Path]::GetFileNameWithoutExtension($script)
            Write-Log ("[ts] " + (Get-Date -Format 'HH:mm:ss') + " start " + $label)
            $code = Invoke-Step -Label $label -Command 'python' -Arguments @(
                '-X', 'utf8', '-B', (Join-Path $RepoRoot ('tests\' + $script))
            ) -TimeoutMs 150000
            Write-Log ("[ts] " + (Get-Date -Format 'HH:mm:ss') + " end " + $label + " exit=" + $code)
            if ($code -ne 0) { $failed += 1 }
        }

        # REQ-801/802 基准回归：golden 复算 0 偏差 + 抽样（≥200 例）双向比对 100% 一致。
        $code = Invoke-Step -Label 'golden-compare' -Command 'python' -Arguments @(
            '-X', 'utf8', '-B', (Join-Path $RepoRoot 'scripts\golden_gen.py'),
            '--compare', (Join-Path $RepoRoot 'data\golden')
        ) -TimeoutMs 120000
        if ($code -ne 0) { $failed += 1 }

        $sampleOut = Join-Path $env:TMP 'rimj-sample-compare.jsonl'
        $code = Invoke-Step -Label 'sample-compare' -Command $Cargo -Arguments @(
            $RustTarget, 'run', '--release', '--offline', '--all-features',
            '--manifest-path', $manifest, '--example', 'sample_compare', '--', '--out', $sampleOut
        ) -TimeoutMs 180000
        if ($code -ne 0) { $failed += 1 }
        else {
            $code = Invoke-Step -Label 'sample-compare-baseline' -Command 'python' -Arguments @(
                '-X', 'utf8', '-B', (Join-Path $RepoRoot 'scripts\golden_gen.py'),
                '--compare', (Join-Path $RepoRoot 'data\golden'), '--sample-jsonl', $sampleOut
            ) -TimeoutMs 120000
            if ($code -ne 0) { $failed += 1 }
        }

        # REQ-804 一致性用例（脱离 HTTP/WS 服务端，只经桥接 stdio）。
        $code = Invoke-Step -Label 'consistency' -Command 'python' -Arguments @(
            '-X', 'utf8', '-B', '-m', 'tests.consistency', '--cases', (Join-Path $RepoRoot 'data\cases')
        ) -WorkDir $RepoRoot -TimeoutMs 120000
        if ($code -ne 0) { $failed += 1 }

        # 独立补盲用例汇总（放最后 → 一定落在日志尾部，不会被截断掉）。
        Write-Log '===== independent case results ====='
        foreach ($file in (Get-ChildItem -LiteralPath $resultDir -Filter '*.txt' -ErrorAction SilentlyContinue | Sort-Object Name)) {
            Write-Log "----- $($file.Name) -----"
            foreach ($line in (Get-Content -LiteralPath $file.FullName -Encoding utf8)) {
                Write-Log $line
            }
        }
    }
}

# ---- consistency：REQ-804 一致性用例（独立于 HTTP/WS 服务端） ----------
if ($Suite -eq 'consistency') {
    $manifest = Sync-BridgeMirror -RepoRoot $RepoRoot -TmpRoot $env:TMP
    $code = Invoke-Step -Label 'bridge-bin' -Command $Cargo -Arguments @(
        $RustTarget, 'build', '--release', '--offline', '--all-features',
        '--bin', 'riichi-bridge', '--manifest-path', $manifest
    )
    if ($code -ne 0) {
        $failed += 1
    }
    else {
        $env:RIMJ_BRIDGE_BIN = Join-Path $env:CARGO_TARGET_DIR 'release\riichi-bridge.exe'
        $code = Invoke-Step -Label 'consistency' -Command 'python' -Arguments @(
            '-X', 'utf8', '-B', '-m', 'tests.consistency', '--cases', (Join-Path $RepoRoot 'data\cases')
        ) -WorkDir $RepoRoot -TimeoutMs 120000
        if ($code -ne 0) { $failed += 1 }
    }
}

if ($Suite -eq 'isolation') {
    Write-Log '----- [isolation] -----'
    Write-Log '  SKIP: isolation 套件由 lint 槽的 run_isolation.py 承担；本入口不重复执行'
}

if ($failed -ne 0) {
    Write-Log "RESULT: FAIL ($failed failing step(s))"
    exit 1
}
Write-Log 'RESULT: OK'
exit 0
