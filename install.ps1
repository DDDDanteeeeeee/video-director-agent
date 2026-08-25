[CmdletBinding()]
param(
    [string]$Target = (Join-Path ([Environment]::GetFolderPath('UserProfile')) '.codex\skills\video-director-agent'),
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$source = [System.IO.Path]::GetFullPath($PSScriptRoot)
$targetPath = [System.IO.Path]::GetFullPath($Target)
$targetRoot = [System.IO.Path]::GetPathRoot($targetPath)
$targetHome = [System.IO.Path]::GetFullPath([Environment]::GetFolderPath('UserProfile'))

if ($source -eq $targetPath) {
    Write-Host "Video Director Agent is already installed at $targetPath"
    exit 0
}
if ($targetPath -eq $targetRoot -or $targetPath -eq $targetHome) {
    throw "Target must be an explicit skill directory, not a volume or user-profile root: $targetPath"
}

if (Test-Path -LiteralPath $targetPath) {
    if (-not $Force) {
        throw "Target already exists: $targetPath. Re-run with -Force to preserve it as a timestamped backup and install this version."
    }
    $existingSkill = Join-Path $targetPath 'SKILL.md'
    if (-not (Test-Path -LiteralPath $existingSkill -PathType Leaf)) {
        throw "Refusing to replace a directory that is not an installed Video Director Agent skill: $targetPath"
    }
    $existingText = Get-Content -LiteralPath $existingSkill -Raw -Encoding utf8
    if ($existingText -notmatch '(?m)^name:\s*video-director-agent\s*$') {
        throw "Refusing to replace a different skill or directory: $targetPath"
    }
    $parent = Split-Path -Parent $targetPath
    $backup = Join-Path $parent ("video-director-agent.backup." + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Move-Item -LiteralPath $targetPath -Destination $backup -ErrorAction Stop
    Write-Host "Existing installation moved to $backup"
}

$targetParent = Split-Path -Parent $targetPath
New-Item -ItemType Directory -Path $targetParent -Force | Out-Null
New-Item -ItemType Directory -Path $targetPath -Force | Out-Null

$packageEntries = @(
    '.github',
    'agents',
    'references',
    'scripts',
    'tests',
    'LICENSE',
    'README.md',
    'SKILL.md',
    'THIRD_PARTY_NOTICES.md',
    'VERSION',
    'requirements-core.txt',
    'requirements-asr.txt',
    'requirements-jianying.txt',
    'install.ps1'
)
foreach ($entry in $packageEntries) {
    $entryPath = Join-Path $source $entry
    if (-not (Test-Path -LiteralPath $entryPath)) {
        throw "Required package entry is missing: $entry"
    }
    if (Test-Path -LiteralPath $entryPath -PathType Leaf) {
        Copy-Item -LiteralPath $entryPath -Destination $targetPath -Force -ErrorAction Stop
        continue
    }
    foreach ($file in Get-ChildItem -LiteralPath $entryPath -Recurse -File) {
        $relative = $file.FullName.Substring($source.Length).TrimStart([char[]]@(92, 47))
        $parts = $relative -split '[\\/]'
        if ($parts -contains '__pycache__' -or $parts -contains '.pytest_cache' -or $file.Extension -in @('.pyc', '.pyo', '.zip')) {
            continue
        }
        $destination = Join-Path $targetPath $relative
        New-Item -ItemType Directory -Path (Split-Path -Parent $destination) -Force | Out-Null
        Copy-Item -LiteralPath $file.FullName -Destination $destination -Force -ErrorAction Stop
    }
}

$leaked = @(Get-ChildItem -LiteralPath $targetPath -Recurse -File | Where-Object {
    $_.Extension -in @('.pyc', '.pyo', '.zip') -or $_.FullName -match '[\\/]__pycache__[\\/]'
})
if ($leaked.Count -gt 0) {
    throw "Installed skill contains excluded cache/package files: $($leaked.FullName -join ', ')"
}

Write-Host "Installed Video Director Agent to $targetPath"
Write-Host 'Restart Codex so the available skills list is refreshed.'
