$ErrorActionPreference = 'Stop'

$root = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$scratch = Join-Path ([System.IO.Path]::GetTempPath()) ("video-director-agent-" + [guid]::NewGuid().ToString('N'))
$bin = Join-Path $scratch 'bin'
$config = Join-Path $scratch 'runtime.json'
$draftRoot = Join-Path $scratch 'jianying-drafts'
$project = Join-Path $scratch 'project'
$installed = Join-Path $scratch 'installed-skill'
$leak = Join-Path $root 'scripts\__pycache__\install-leak-test.pyc'
$shell = (Get-Process -Id $PID).Path

try {
    New-Item -ItemType Directory -Path $bin, $draftRoot, (Split-Path -Parent $leak) -Force | Out-Null
    $versions = @{
        python = 'Python 3.12.4'
        ffmpeg = 'ffmpeg version 7.1'
        ffprobe = 'ffprobe version 7.1'
        node = 'v22.14.0'
        npm = '10.9.2'
        npx = '10.9.2'
        git = 'git version 2.47.1.windows.1'
    }
    foreach ($name in @('python', 'ffmpeg', 'ffprobe', 'node', 'npm', 'npx', 'git')) {
        $path = Join-Path $bin "$name.cmd"
        Set-Content -LiteralPath $path -Encoding ascii -Value "@echo off`r`necho $($versions[$name])`r`nexit /b 0"
    }

    & (Join-Path $root 'scripts\configure_runtime.ps1') `
        -ConfigPath $config `
        -PythonPath (Join-Path $bin 'python.cmd') `
        -FfmpegPath (Join-Path $bin 'ffmpeg.cmd') `
        -FfprobePath (Join-Path $bin 'ffprobe.cmd') `
        -NodePath (Join-Path $bin 'node.cmd') `
        -NpmPath (Join-Path $bin 'npm.cmd') `
        -NpxPath (Join-Path $bin 'npx.cmd') `
        -GitPath (Join-Path $bin 'git.cmd') `
        -JianyingDraftRoot $draftRoot | Out-Null
    $modelCache = Join-Path $scratch 'models'
    & (Join-Path $root 'scripts\configure_runtime.ps1') -ConfigPath $config -AsrModelCache $modelCache | Out-Null
    $persisted = Get-Content -LiteralPath $config -Raw -Encoding utf8 | ConvertFrom-Json
    if (-not $persisted.commands.python -or $persisted.asr.model_cache -ne $modelCache) {
        throw 'incremental runtime configuration did not preserve existing command paths'
    }

    $preflight = Join-Path $root 'scripts\preflight.ps1'
    $baseOutput = & $shell -NoProfile -ExecutionPolicy Bypass -File $preflight -ConfigPath $config
    if ($LASTEXITCODE -ne 0) { throw "base preflight failed: $baseOutput" }
    $base = ($baseOutput -join "`n") | ConvertFrom-Json
    if ($base.status -ne 'ready' -or $base.commands.python.source -ne 'persistent-config') {
        throw 'persistent runtime config was not selected'
    }

    $jianyingOutput = & $shell -NoProfile -ExecutionPolicy Bypass -File $preflight -ConfigPath $config -RequireJianying
    if ($LASTEXITCODE -ne 0) { throw "Jianying preflight failed: $jianyingOutput" }
    $jianying = ($jianyingOutput -join "`n") | ConvertFrom-Json
    if (-not $jianying.jianying.available -or $jianying.requested.video_shotcraft -or $jianying.video_shotcraft) {
        throw 'Jianying preflight is incorrectly coupled to Video Shotcraft'
    }

    $brokenVenv = Join-Path $project '.video-director\.venv\Scripts\python.exe'
    New-Item -ItemType Directory -Path (Split-Path -Parent $brokenVenv) -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $env:SystemRoot 'System32\where.exe') -Destination $brokenVenv
    $fallbackOutput = & $shell -NoProfile -ExecutionPolicy Bypass -File $preflight -ConfigPath $config -ProjectRoot $project
    $fallbackExitCode = $LASTEXITCODE
    $global:LASTEXITCODE = 0
    if ($fallbackExitCode -ne 2) { throw "unbootstrapped project preflight should return 2: $fallbackOutput" }
    $fallback = ($fallbackOutput -join "`n") | ConvertFrom-Json
    if ($fallback.commands.python.source -ne 'persistent-config' -or $fallback.phase -ne 'needs-bootstrap') {
        throw 'broken project venv did not fall back to host Python and require fixed project bootstrap'
    }

    Set-Content -LiteralPath $leak -Encoding ascii -Value 'cache'
    & (Join-Path $root 'install.ps1') -Target $installed
    $cacheFiles = @(Get-ChildItem -LiteralPath $installed -Recurse -File | Where-Object {
        $_.Extension -in @('.pyc', '.pyo', '.zip') -or $_.FullName -match '[\\/]__pycache__[\\/]'
    })
    if ($cacheFiles.Count -gt 0) {
        throw "install leaked cache files: $($cacheFiles.FullName -join ', ')"
    }

    Write-Host 'Windows runtime and clean-install checks passed.'
} finally {
    if (Test-Path -LiteralPath $leak -PathType Leaf) {
        Remove-Item -LiteralPath $leak -Force
    }
    if (Test-Path -LiteralPath $scratch -PathType Container) {
        Remove-Item -LiteralPath $scratch -Recurse -Force
    }
}
