# One-shot dependency install for tarot-astrology (Windows).
#
#   double-click install-deps.cmd
#   or:  powershell -NoProfile -ExecutionPolicy Bypass -File .\install-deps.ps1
#
# (Plain `.\install-deps.ps1` fails on a default Windows setup, because scripts
#  are unsigned by default. The .cmd wrapper handles that.)
#
# Installs the optional ephemeris packages into .deps/ next to this repo, so it
# never touches your system Python. Delete the folder to undo. The skill works
# without this script; it only sharpens the numbers.

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$deps = Join-Path $root '.deps'
$chart = Join-Path $root 'scripts\chart.py'

$exe = $null
$prefix = @()
foreach ($cand in @('py', 'python', 'python3')) {
    try {
        if ($cand -eq 'py') {
            & py -3 --version *> $null
            if ($LASTEXITCODE -eq 0) { $exe = 'py'; $prefix = @('-3'); break }
        } else {
            & $cand --version *> $null
            if ($LASTEXITCODE -eq 0) { $exe = $cand; break }
        }
    } catch { }
}

if (-not $exe) {
    Write-Host 'python not found. Install Python 3.8+ from python.org/downloads and run this again.'
    exit 1
}

$version = & $exe @prefix --version
Write-Host "python: $version"

Write-Host ''
Write-Host 'baseline, no extras installed:'
& $exe @prefix $chart --selftest
if ($LASTEXITCODE -ne 0) {
    Write-Host ''
    Write-Host 'the builtin selftest failed, so stop here and fix that first.'
    exit 1
}

Write-Host ''
Write-Host "installing optional packages into $deps"
New-Item -ItemType Directory -Force -Path $deps | Out-Null
& $exe @prefix -m pip install --target $deps --upgrade pymeeus
$ok = ($LASTEXITCODE -eq 0)

if ($ok) {
    Write-Host ''
    Write-Host 'selftest again, now that a sharper backend is available:'
    & $exe @prefix $chart --selftest
} else {
    Write-Host ''
    Write-Host 'pip failed. Nothing is broken: the skill still runs on the builtin backend.'
    Write-Host 'If it was a permissions problem, try:  pip install --user pymeeus'
}

Write-Host ''
Write-Host 'pyswisseph (Swiss Ephemeris, the sharpest option) needs Python 3.13 or older,'
Write-Host 'or a C compiler; there is no wheel for 3.14 yet. With an older interpreter:'
Write-Host '    py -3.12 -m pip install --target .deps pyswisseph'
