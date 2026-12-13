<#
.SYNOPSIS
    环境诊断（临时，批次 1 用于定位宿主 shell 的可写范围）。
#>
$ErrorActionPreference = 'Continue'

Write-Output "whoami  = $([System.Environment]::UserName)"
Write-Output "identity= $([System.Security.Principal.WindowsIdentity]::GetCurrent().Name)"
try {
    $p = Get-Location
    Write-Output "cwd     = $p"
} catch { Write-Output "cwd     = <error>" }

$paths = @(
    'D:\majiang',
    'D:\majiang\scripts',
    'D:\majiang\.build',
    'D:\majiang\.tmp',
    'D:\majiang\data\tmp',
    'D:\majiang\.rust\cargo',
    'D:\majiang\docs',
    $env:TEMP
)

foreach ($dir in $paths) {
    $exists = Test-Path -LiteralPath $dir
    $writeOk = 'n/a'
    $err = ''
    try {
        if (-not $exists) { New-Item -ItemType Directory -Force -Path $dir -ErrorAction Stop | Out-Null }
        $probe = Join-Path $dir ('diag-' + [guid]::NewGuid().ToString('N') + '.tmp')
        Set-Content -LiteralPath $probe -Value 'ok' -Encoding ascii -ErrorAction Stop
        Remove-Item -LiteralPath $probe -Force -ErrorAction Stop
        $writeOk = 'yes'
    }
    catch {
        $writeOk = 'NO'
        $err = $_.Exception.Message
    }
    Write-Output ("path={0,-28} exists={1,-5} writable={2,-4} {3}" -f $dir, $exists, $writeOk, $err)
}

# 工具链可达性
foreach ($exe in @('cargo', 'rustc', 'rustup')) {
    $cmd = Get-Command $exe -ErrorAction SilentlyContinue
    if ($cmd) { Write-Output "tool: $exe -> $($cmd.Source)" }
    else { Write-Output "tool: $exe -> NOT FOUND (PATH=$env:PATH)" }
}

Write-Output 'DIAG: DONE'
