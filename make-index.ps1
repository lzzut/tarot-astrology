<#
.SYNOPSIS
    Refresh index.json after a release.

.DESCRIPTION
    The market index is a plain JSON file that names exactly one version of the
    plugin and when it was published. This script rewrites those fields in place:

      - "version"          read from dsh-plugin/package.json, then written into
                           every version entry in index.json
      - "publishTimestamp"  current time in Unix seconds, unless -Timestamp
      - "commit"           only for a git source; the npm source does not use it

    Run it after publishing, then commit and push index.json.

.EXAMPLE
    .\make-index.ps1
    .\make-index.ps1 -Version 0.1.1
#>
[CmdletBinding()]
param(
    [string]$Version,
    [string]$Commit,
    [long]$Timestamp
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

$path = Join-Path $PSScriptRoot 'index.json'
if (-not (Test-Path -LiteralPath $path)) {
    throw 'index.json is missing. Restore it first: git checkout -- index.json'
}

if (-not $Version) {
    $manifest = Join-Path $PSScriptRoot 'dsh-plugin/package.json'
    if (-not (Test-Path -LiteralPath $manifest)) { throw 'dsh-plugin/package.json is missing' }
    $raw = [IO.File]::ReadAllText($manifest, [Text.Encoding]::UTF8)
    $m = [regex]::Match($raw, '"version"\s*:\s*"([^"]+)"')
    if (-not $m.Success) { throw 'no "version" field in dsh-plugin/package.json' }
    $Version = $m.Groups[1].Value
}
if ($Version -notmatch '^\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?$') {
    throw "version must be semver, got '$Version'"
}
if (-not $Timestamp) { $Timestamp = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() }

$json = [IO.File]::ReadAllText($path, [Text.Encoding]::UTF8)

$mode = 'npm'
if ($json -match '"type"\s*:\s*"git"') { $mode = 'git' }

if ($mode -eq 'git') {
    if (-not $Commit) { $Commit = (git rev-parse HEAD).Trim() }
    if ($Commit -notmatch '^[0-9a-f]{40}$') {
        throw "commit must be 40 lowercase hex digits, got '$Commit'"
    }
    if ([regex]::Matches($json, '"commit":\s*"[0-9a-f]{40}"').Count -ne 1) {
        throw 'expected exactly one "commit" field in index.json'
    }
    $json = [regex]::Replace($json, '("commit":\s*")[0-9a-f]{40}(")', {
        param($m) $m.Groups[1].Value + $Commit + $m.Groups[2].Value
    })
}

if ([regex]::Matches($json, '"version":\s*"[^"]+"').Count -ne 1) {
    throw 'expected exactly one "version" field in index.json'
}
$json = [regex]::Replace($json, '("version":\s*")[^"]+(")', {
    param($m) $m.Groups[1].Value + $Version + $m.Groups[2].Value
})

if ([regex]::Matches($json, '"publishTimestamp":\s*\d+').Count -ne 1) {
    throw 'expected exactly one "publishTimestamp" field in index.json'
}
$json = [regex]::Replace($json, '("publishTimestamp":\s*)\d+', {
    param($m) $m.Groups[1].Value + $Timestamp
})

[IO.File]::WriteAllText($path, $json, (New-Object Text.UTF8Encoding($false)))

Write-Host "index.json -> $Version ($mode source)"
Write-Host 'next: git add index.json; git commit -m "market: point the index at this release"; git push'
