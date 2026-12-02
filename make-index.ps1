<#
.SYNOPSIS
    Point index.json at the current commit.

.DESCRIPTION
    The market index is a plain JSON file that names one version of dsh-plugin/
    and the exact commit that version lives at. Only two fields move: the commit
    and the publish timestamp. This script rewrites those two in place.

    Run it after a push that changed dsh-plugin/, then commit and push index.json.
    The commit recorded is HEAD at the time you run it, so the index commit ends
    up a child of the commit it points at. That is deliberate - a commit cannot
    name itself.

.EXAMPLE
    .\make-index.ps1
    .\make-index.ps1 -Commit 7a551fc9e1b6330315da130ad3c9d04690585529
#>
[CmdletBinding()]
param(
    [string]$Commit,
    [long]$Timestamp
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

$path = Join-Path $PSScriptRoot 'index.json'
if (-not (Test-Path -LiteralPath $path)) {
    throw 'index.json is missing. Restore it first: git checkout -- index.json'
}

if (-not $Commit) { $Commit = (git rev-parse HEAD).Trim() }
if ($Commit -notmatch '^[0-9a-f]{40}$') {
    throw "commit must be 40 lowercase hex digits, got '$Commit'"
}
if (-not $Timestamp) { $Timestamp = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() }

$json = [IO.File]::ReadAllText($path, [Text.Encoding]::UTF8)

$commitPattern = '"commit":\s*"[0-9a-f]{40}"'
if ([regex]::Matches($json, $commitPattern).Count -ne 1) {
    throw 'expected exactly one "commit" field in index.json'
}
$json = [regex]::Replace($json, '("commit":\s*")[0-9a-f]{40}(")', {
    param($m) $m.Groups[1].Value + $Commit + $m.Groups[2].Value
})

$stampPattern = '"publishTimestamp":\s*\d+'
if ([regex]::Matches($json, $stampPattern).Count -ne 1) {
    throw 'expected exactly one "publishTimestamp" field in index.json'
}
$json = [regex]::Replace($json, '("publishTimestamp":\s*)\d+', {
    param($m) $m.Groups[1].Value + $Timestamp
})

[IO.File]::WriteAllText($path, $json, (New-Object Text.UTF8Encoding($false)))

Write-Host "index.json -> $($Commit.Substring(0, 7))"
Write-Host 'next: git add index.json; git commit -m "market: point the index at this commit"; git push'
