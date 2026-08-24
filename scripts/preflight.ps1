[CmdletBinding()]
param(
    [string]$ProjectRoot,
    [switch]$RequireAsr,
    [switch]$RequireJianying,
    [switch]$RequireShotcraft,
    [string]$JsonOut
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'environment.ps1')

$state = Get-VdaEnvironment -ProjectRoot $ProjectRoot
$missing = @()
foreach ($name in @('python', 'ffmpeg', 'ffprobe', 'node', 'npm', 'npx', 'git')) {
    if (-not $state.commands[$name].available) {
        $package = switch ($name) {
            'python' { 'Python.Python.3.12' }
            'ffmpeg' { 'Gyan.FFmpeg' }
            'ffprobe' { 'Gyan.FFmpeg' }
            'node' { 'OpenJS.NodeJS.LTS' }
            'npm' { 'OpenJS.NodeJS.LTS' }
            'npx' { 'OpenJS.NodeJS.LTS' }
            'git' { 'Git.Git' }
        }
        $missing += [ordered]@{
            id = $name
            kind = 'system-command'
            reason = "$name is required but was not found"
            configuration_scope = 'external-host-environment'
            windows_package_hint = $package
        }
    }
}

$pythonPath = $state.commands['python'].path
if ($RequireAsr -and -not (Test-VdaPythonModule -PythonPath $pythonPath -Module 'faster_whisper')) {
    $missing += [ordered]@{
        id = 'faster_whisper'
        kind = 'project-python-module'
        reason = 'word-level ASR is required when no trusted timestamps are supplied'
        install = 'bootstrap.ps1 -ProjectRoot <RUN> -WithAsr'
    }
}
if ($RequireJianying -and -not (Test-VdaPythonModule -PythonPath $pythonPath -Module 'pyJianYingDraft')) {
    $missing += [ordered]@{
        id = 'pyJianYingDraft'
        kind = 'project-python-module'
        reason = 'editable Jianying delivery was requested'
        install = 'bootstrap.ps1 -ProjectRoot <RUN> -WithJianying'
    }
}

$shotcraft = $null
if ($RequireShotcraft) {
    if (-not $ProjectRoot) {
        $missing += [ordered]@{
            id = 'video-shotcraft'
            kind = 'project-runtime'
            reason = 'ProjectRoot is required to validate the pinned Video Shotcraft checkout'
            install = 'bootstrap.ps1 -ProjectRoot <RUN>'
        }
    } else {
        $runtime = Join-Path ([System.IO.Path]::GetFullPath($ProjectRoot)) '.video-director'
        $lockPath = Join-Path $runtime 'runtime-lock.json'
        $shotcraftRoot = Join-Path $runtime 'vendor\video-shotcraft'
        if (Test-Path -LiteralPath $lockPath -PathType Leaf) {
            try {
                $lock = Get-Content -LiteralPath $lockPath -Raw -Encoding utf8 | ConvertFrom-Json
                if ($lock.video_shotcraft.root) {
                    $shotcraftRoot = [string]$lock.video_shotcraft.root
                }
            } catch {
                $missing += [ordered]@{
                    id = 'runtime-lock'
                    kind = 'project-runtime'
                    reason = "runtime-lock.json is unreadable: $($_.Exception.Message)"
                    install = 'bootstrap.ps1 -ProjectRoot <RUN>'
                }
            }
        }
        $library = Join-Path $shotcraftRoot 'gallery\api\library.json'
        $shotcraft = [ordered]@{ root = $shotcraftRoot; library = $library; available = (Test-Path -LiteralPath $library -PathType Leaf) }
        if (-not $shotcraft.available) {
            $missing += [ordered]@{
                id = 'video-shotcraft'
                kind = 'project-runtime'
                reason = 'the pinned Video Shotcraft library is not prepared for this project'
                install = 'bootstrap.ps1 -ProjectRoot <RUN>'
            }
        }
    }
}

$payload = [ordered]@{
    schema_version = '1.0'
    status = if ($missing.Count -eq 0) { 'ready' } else { 'blocked' }
    host = 'codex-or-compatible-ide'
    project_root = $state.project_root
    commands = $state.commands
    requested = [ordered]@{
        asr = [bool]$RequireAsr
        jianying = [bool]$RequireJianying
        video_shotcraft = [bool]$RequireShotcraft
    }
    video_shotcraft = $shotcraft
    missing = $missing
    next_action = if ($missing.Count -eq 0) {
        'Environment is ready. Continue with project initialization or production.'
    } else {
        'Stop before reading or editing media. Report the missing items. The user may configure them, or explicitly authorize the host Codex/IDE to configure them outside the skill; then rerun preflight. Use bootstrap.ps1 only for project-local dependencies.'
    }
}
$rendered = $payload | ConvertTo-Json -Depth 8
Write-Output $rendered
if ($JsonOut) {
    $jsonPath = [System.IO.Path]::GetFullPath($JsonOut)
    $jsonParent = Split-Path -Parent $jsonPath
    if ($jsonParent) {
        New-Item -ItemType Directory -Path $jsonParent -Force | Out-Null
    }
    Set-Content -LiteralPath $jsonPath -Value $rendered -Encoding utf8
}
if ($missing.Count -gt 0) {
    exit 2
}
exit 0
