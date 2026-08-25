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
foreach ($minimum in @(
    @{ name = 'python'; version = [string]$pins.python_minimum },
    @{ name = 'node'; version = [string]$pins.node_minimum }
)) {
    $detected = $environment.commands[$minimum.name]
    if (-not (Test-VdaVersionAtLeast -VersionText $detected.version -Minimum $minimum.version)) {
        throw "$($minimum.name) $($minimum.version)+ is required; detected $($detected.version)"
    }
}
$pythonCommand = $environment.commands['python'].path
$gitCommand = $environment.commands['git'].path
$npmCommand = $environment.commands['npm'].path

$runtime = Join-Path $project '.video-director'
$vendor = Join-Path $runtime 'vendor'
$shotcraft = if ($ExistingShotcraftRoot) { [System.IO.Path]::GetFullPath($ExistingShotcraftRoot) } else { Join-Path $vendor 'video-shotcraft' }
$venv = Join-Path $runtime '.venv'
$nodeRuntime = Join-Path $runtime 'node-runtime'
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
& $venvPython -m pip --disable-pip-version-check install -r (Join-Path $skillRoot 'requirements-core.txt')
if ($LASTEXITCODE -ne 0) {
    throw "Failed to install core project dependencies (exit $LASTEXITCODE)"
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

$shotcraftPackage = Join-Path $shotcraft 'package-lock.json'
if (-not (Test-Path -LiteralPath $shotcraftPackage -PathType Leaf)) {
    throw "Pinned Video Shotcraft checkout has no package-lock.json: $shotcraft"
}
& $npmCommand --prefix $shotcraft ci --no-audit --no-fund
if ($LASTEXITCODE -ne 0) {
    throw "Failed to install pinned Video Shotcraft/Remotion dependencies (exit $LASTEXITCODE)"
}

New-Item -ItemType Directory -Path $nodeRuntime -Force | Out-Null
$hyperframesPackage = [string]$pins.hyperframes.package
$hyperframesVersion = [string]$pins.hyperframes.version
& $npmCommand --prefix $nodeRuntime install --save-exact --no-audit --no-fund "$hyperframesPackage@$hyperframesVersion"
if ($LASTEXITCODE -ne 0) {
    throw "Failed to install HyperFrames $hyperframesVersion (exit $LASTEXITCODE)"
}
$hyperframesExecutable = if ([Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT) {
    Join-Path $nodeRuntime 'node_modules\.bin\hyperframes.cmd'
} else {
    Join-Path $nodeRuntime 'node_modules/.bin/hyperframes'
}
if (-not (Test-Path -LiteralPath $hyperframesExecutable -PathType Leaf)) {
    throw "HyperFrames executable was not created: $hyperframesExecutable"
}
$pythonPackages = @(& $venvPython -m pip freeze)
$coreRequirements = Join-Path $skillRoot 'requirements-core.txt'
$hyperframesLock = Join-Path $nodeRuntime 'package-lock.json'

$lock = [ordered]@{
    schema_version = '1.0'
    video_shotcraft = [ordered]@{
        repository = $shotcraftRepository
        commit = $ShotcraftCommit
        root = $shotcraft
    }
    python = [ordered]@{
        executable = $venvPython
        requirements = 'requirements-core.txt'
        requirements_sha256 = (Get-FileHash -LiteralPath $coreRequirements -Algorithm SHA256).Hash
        packages = $pythonPackages
    }
    hyperframes = [ordered]@{
        package = $hyperframesPackage
        version = $hyperframesVersion
        executable = $hyperframesExecutable
        root = $nodeRuntime
        package_lock_sha256 = (Get-FileHash -LiteralPath $hyperframesLock -Algorithm SHA256).Hash
    }
    remotion = [ordered]@{
        root = $shotcraft
        package_lock = $shotcraftPackage
        package_lock_sha256 = (Get-FileHash -LiteralPath $shotcraftPackage -Algorithm SHA256).Hash
        prepared = $true
    }
    asr = [bool]$WithAsr
    jianying = [bool]$WithJianying
    host_runtime_config = [string]$environment.runtime_config.path
}
$lock | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $runtime 'runtime-lock.json') -Encoding utf8

Write-Host "Runtime prepared at $runtime"
Write-Host "Video Shotcraft pinned to $ShotcraftCommit"
Write-Host "HyperFrames pinned to $hyperframesVersion"
Write-Host "Use isolated Python: $venvPython"
