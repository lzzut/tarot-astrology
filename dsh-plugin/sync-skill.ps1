# 把 ../tarot-astrology 的当前内容同步进本包。
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\sync-skill.ps1
#
# 只在发版前跑。包里的 skills/tarot-astrology/ 是副本，改源目录才是改源。

$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$src = Join-Path (Split-Path -Parent $here) 'tarot-astrology'
$dst = Join-Path $here 'skills\tarot-astrology'

if (-not (Test-Path $src)) {
    Write-Host "not found: $src"
    exit 1
}

Write-Host "sync $src"
Write-Host "  ->  $dst"

$items = @(
    'SKILL.md',
    'README.md',
    'LICENSE',
    'requirements.txt',
    'install-deps.cmd',
    'install-deps.ps1',
    'install-deps.sh',
    'assets',
    'references',
    'scripts'
)

foreach ($it in $items) {
    $s = Join-Path $src $it
    $t = Join-Path $dst $it
    if (-not (Test-Path $s)) { Write-Host "skip (missing in source): $it"; continue }
    if (Test-Path $t) { Remove-Item $t -Recurse -Force }
    Copy-Item $s $t -Recurse -Force
    Write-Host "  $it"
}

Write-Host ''
Write-Host 'selftest from the copy:'
$env:PYTHONIOENCODING = 'utf-8'
& python (Join-Path $dst 'scripts\tarot.py') --state (Join-Path $env:TEMP 'pkg-sync-state.json') selftest | Select-Object -Last 2
& python (Join-Path $dst 'scripts\chart.py') --selftest | Select-Object -Last 2
