[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectRoot,
    [switch]$WithAsr,
    [switch]$WithJianying,
    [switch]$RepairVenv,
    [string]$ExistingShotcraftRoot,
    [string]$ShotcraftCommit
)

$ErrorActionPreference = 'Stop'
$project = [System.IO.Path]::GetFullPath($ProjectRoot)
$userHome = [System.IO.Path]::GetFullPath([Environment]::GetFolderPath('UserProfile'))
$volumeRoot = [System.IO.Path]::GetPathRoot($project)
if ($project -eq $userHome -or $project -eq $volumeRoot) {
    throw "ProjectRoot must be an explicit video project directory, not a home or volume root: $project"
}

. (Join-Path $PSScriptRoot 'environment.ps1')
$skillRoot = Split-Path -Parent $PSScriptRoot
$pinsPath = Join-Path $skillRoot 'references\runtime-pins.json'
$pins = Get-Content -LiteralPath $pinsPath -Raw -Encoding utf8 | ConvertFrom-Json
if (-not $ShotcraftCommit) {
    $ShotcraftCommit = [string]$pins.video_shotcraft.commit
}
$shotcraftRepository = [string]$pins.video_shotcraft.repository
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
        & $gitCommand clone $shotcraftRepository $shotcraft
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
    $venvPython = Get-VdaVenvPythonPath -VenvRoot $venv
    if ($venvPython -and -not (Get-VdaCommandVersion -Name 'python' -Path $venvPython)) {
        if (-not $RepairVenv) {
            throw "Project virtual environment is not executable: $venv. Re-run with -RepairVenv to replace only this generated environment."
        }
        $expectedParent = [System.IO.Path]::GetFullPath($runtime)
        $resolvedVenv = [System.IO.Path]::GetFullPath($venv)
        if (-not $resolvedVenv.StartsWith($expectedParent + [System.IO.Path]::DirectorySeparatorChar, [System.StringComparison]::OrdinalIgnoreCase)) {
            throw "Refusing to repair a virtual environment outside the managed runtime: $resolvedVenv"
        }
        $item = Get-Item -LiteralPath $resolvedVenv -Force
        if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
            throw "Refusing to repair a virtual environment that is a reparse point: $resolvedVenv"
        }
        Remove-Item -LiteralPath $resolvedVenv -Recurse -Force -ErrorAction Stop
        $venvPython = $null
    }
    if (-not $venvPython) {
        & $pythonCommand -m venv $venv
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to create project virtual environment (exit $LASTEXITCODE): $venv"
        }
    }
    $venvPython = Get-VdaVenvPythonPath -VenvRoot $venv
    if (-not $venvPython) {
        throw "Virtual environment was created but its Python executable was not found: $venv"
    }
    if ($WithAsr) {
        & $venvPython -m pip --disable-pip-version-check install -r (Join-Path $skillRoot 'requirements-asr.txt')
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to install ASR dependencies (exit $LASTEXITCODE)"
        }
    }
    if ($WithJianying) {
        & $venvPython -m pip --disable-pip-version-check install -r (Join-Path $skillRoot 'requirements-jianying.txt')
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to install Jianying dependencies (exit $LASTEXITCODE)"
        }
    }
}

$lock = [ordered]@{
    schema_version = '1.0'
    video_shotcraft = [ordered]@{
        repository = $shotcraftRepository
        commit = $ShotcraftCommit
        root = $shotcraft
    }
    hyperframes = [string]$pins.hyperframes
    asr = [bool]$WithAsr
    jianying = [bool]$WithJianying
    host_runtime_config = [string]$environment.runtime_config.path
}
$lock | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $runtime 'runtime-lock.json') -Encoding utf8

Write-Host "Runtime prepared at $runtime"
Write-Host "Video Shotcraft pinned to $ShotcraftCommit"
if ($WithAsr -or $WithJianying) {
    Write-Host "Use isolated Python: $venvPython"
}
