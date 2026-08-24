[CmdletBinding()]
param(
    [string]$Target = (Join-Path $env:USERPROFILE '.codex\skills\video-director-agent'),
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$source = [System.IO.Path]::GetFullPath($PSScriptRoot)
$targetPath = [System.IO.Path]::GetFullPath($Target)

if ($source -eq $targetPath) {
    Write-Host "Video Director Agent is already installed at $targetPath"
    exit 0
}

if (Test-Path -LiteralPath $targetPath) {
    if (-not $Force) {
        throw "Target already exists: $targetPath. Re-run with -Force to preserve it as a timestamped backup and install this version."
    }
    $parent = Split-Path -Parent $targetPath
    $backup = Join-Path $parent ("video-director-agent.backup." + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Move-Item -LiteralPath $targetPath -Destination $backup -ErrorAction Stop
    Write-Host "Existing installation moved to $backup"
}

$targetParent = Split-Path -Parent $targetPath
New-Item -ItemType Directory -Path $targetParent -Force | Out-Null
New-Item -ItemType Directory -Path $targetPath -Force | Out-Null

$exclude = @('.git', '.video-director', 'dist', '__pycache__')
Get-ChildItem -LiteralPath $source -Force | Where-Object { $_.Name -notin $exclude } | ForEach-Object {
    Copy-Item -LiteralPath $_.FullName -Destination $targetPath -Recurse -Force -ErrorAction Stop
}

Write-Host "Installed Video Director Agent to $targetPath"
Write-Host 'Restart Codex so the available skills list is refreshed.'
