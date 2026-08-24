[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectRoot,
    [switch]$WithAsr,
    [switch]$WithJianying,
    [string]$ExistingShotcraftRoot,
    [string]$ShotcraftCommit = '0d6f0b57f0d4d6700761644c07f7ef03c3e50234'
)

$ErrorActionPreference = 'Stop'
$project = [System.IO.Path]::GetFullPath($ProjectRoot)
$userHome = [System.IO.Path]::GetFullPath($env:USERPROFILE)
$volumeRoot = [System.IO.Path]::GetPathRoot($project)
if ($project -eq $userHome -or $project -eq $volumeRoot) {
    throw "ProjectRoot must be an explicit video project directory, not a home or volume root: $project"
}

. (Join-Path $PSScriptRoot 'environment.ps1')
$environment = Get-VdaEnvironment -ProjectRoot $project
$missingCommands = @(@('python', 'ffmpeg', 'ffprobe', 'node', 'npm', 'npx', 'git') | Where-Object {
    -not $environment.commands[$_].available
})
if ($missingCommands.Count -gt 0) {
    throw "Required host environment is not ready: $($missingCommands -join ', '). Run preflight.ps1, report the missing items, and configure them outside the skill before project bootstrap."
}
$pythonCommand = $environment.commands['python'].path
$gitCommand = $environment.commands['git'].path

$runtime = Join-Path $project '.video-director'
$vendor = Join-Path $runtime 'vendor'
$shotcraft = if ($ExistingShotcraftRoot) { [System.IO.Path]::GetFullPath($ExistingShotcraftRoot) } else { Join-Path $vendor 'video-shotcraft' }
$venv = Join-Path $runtime '.venv'
New-Item -ItemType Directory -Path $vendor -Force | Out-Null

if ($ExistingShotcraftRoot) {
    if (-not (Test-Path -LiteralPath (Join-Path $shotcraft 'gallery\api\library.json') -PathType Leaf)) {
        throw "ExistingShotcraftRoot is not a valid Video Shotcraft checkout: $shotcraft"
    }
    $head = & $gitCommand -c "safe.directory=$($shotcraft.Replace('\','/'))" -C $shotcraft rev-parse HEAD
    if ($head.Trim() -ne $ShotcraftCommit) {
        throw "Existing Video Shotcraft revision $($head.Trim()) does not match required pin $ShotcraftCommit"
    }
} else {
    if (-not (Test-Path -LiteralPath $shotcraft -PathType Container)) {
        & $gitCommand clone https://github.com/Vincentwei1021/video-shotcraft.git $shotcraft
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to clone Video Shotcraft (exit $LASTEXITCODE)"
        }
    }
    $dirty = & $gitCommand -c "safe.directory=$($shotcraft.Replace('\','/'))" -C $shotcraft status --porcelain
    if ($dirty) {
        throw "Project-local Video Shotcraft checkout has uncommitted changes; refusing to change revisions: $shotcraft"
    }
    $head = & $gitCommand -c "safe.directory=$($shotcraft.Replace('\','/'))" -C $shotcraft rev-parse HEAD
    if ($head.Trim() -ne $ShotcraftCommit) {
        & $gitCommand -c "safe.directory=$($shotcraft.Replace('\','/'))" -C $shotcraft fetch origin $ShotcraftCommit
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to fetch pinned Video Shotcraft commit $ShotcraftCommit"
        }
        & $gitCommand -c "safe.directory=$($shotcraft.Replace('\','/'))" -C $shotcraft checkout --detach $ShotcraftCommit
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to checkout pinned Video Shotcraft commit $ShotcraftCommit"
        }
    }
}

if ($WithAsr -or $WithJianying) {
    if (-not (Test-Path -LiteralPath (Join-Path $venv 'Scripts\python.exe') -PathType Leaf)) {
        & $pythonCommand -m venv $venv
    }
    $venvPython = Join-Path $venv 'Scripts\python.exe'
    & $venvPython -m pip install --upgrade pip
    $skillRoot = Split-Path -Parent $PSScriptRoot
    if ($WithAsr) {
        & $venvPython -m pip install -r (Join-Path $skillRoot 'requirements-asr.txt')
    }
    if ($WithJianying) {
        & $venvPython -m pip install -r (Join-Path $skillRoot 'requirements-jianying.txt')
    }
}

$lock = [ordered]@{
    schema_version = '1.0'
    video_shotcraft = [ordered]@{
        repository = 'https://github.com/Vincentwei1021/video-shotcraft.git'
        commit = $ShotcraftCommit
        root = $shotcraft
    }
    hyperframes = '0.7.107'
    asr = [bool]$WithAsr
    jianying = [bool]$WithJianying
}
$lock | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $runtime 'runtime-lock.json') -Encoding utf8

Write-Host "Runtime prepared at $runtime"
Write-Host "Video Shotcraft pinned to $ShotcraftCommit"
if ($WithAsr -or $WithJianying) {
    Write-Host "Use isolated Python: $(Join-Path $venv 'Scripts\python.exe')"
}
