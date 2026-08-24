[CmdletBinding()]
param(
    [string]$ProjectRoot,
    [switch]$RequireAsr,
    [switch]$RequireJianying,
    [switch]$RequireShotcraft,
    [string]$ConfigPath,
    [string]$JsonOut
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'environment.ps1')

$skillRoot = Split-Path -Parent $PSScriptRoot
$pins = Get-Content -LiteralPath (Join-Path $skillRoot 'references\runtime-pins.json') -Raw -Encoding utf8 | ConvertFrom-Json
$state = Get-VdaEnvironment -ProjectRoot $ProjectRoot -ConfigPath $ConfigPath
$missing = @()

foreach ($name in @('python', 'ffmpeg', 'ffprobe', 'node', 'npm', 'npx', 'git')) {
    if ($state.commands[$name].available) {
        continue
    }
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
        reason = "$name is required but no executable candidate passed its version probe"
        configuration_scope = 'external-host-environment'
        windows_package_hint = $package
    }
}

$pythonPath = $state.commands['python'].path
if ($RequireAsr -and -not (Test-VdaPythonModule -PythonPath $pythonPath -Module 'faster_whisper')) {
    $missing += [ordered]@{
        id = 'faster_whisper'
        kind = 'project-python-module'
        reason = 'word-level ASR is required when no trusted timestamps are supplied'
        configuration_scope = 'project-runtime'
        install = 'bootstrap.ps1 -ProjectRoot <RUN> -WithAsr'
    }
}
if ($RequireJianying) {
    if (-not (Test-VdaPythonModule -PythonPath $pythonPath -Module 'pyJianYingDraft')) {
        $missing += [ordered]@{
            id = 'pyJianYingDraft'
            kind = 'project-python-module'
            reason = 'editable Jianying delivery was requested'
            configuration_scope = 'project-runtime'
            install = 'bootstrap.ps1 -ProjectRoot <RUN> -WithJianying'
        }
    }
    if (-not $state.jianying.available) {
        $missing += [ordered]@{
            id = 'jianying-draft-root'
            kind = 'host-application-path'
            reason = 'editable Jianying delivery requires the user-confirmed local draft root'
            configuration_scope = 'external-host-environment'
            configure = 'configure_runtime.ps1 -JianyingDraftRoot <PATH>'
        }
    }
}

$shotcraft = $null
if ($RequireShotcraft) {
    if (-not $ProjectRoot) {
        $missing += [ordered]@{
            id = 'video-shotcraft'
            kind = 'project-runtime'
            reason = 'ProjectRoot is required to validate the pinned Video Shotcraft checkout'
            configuration_scope = 'project-runtime'
            install = 'bootstrap.ps1 -ProjectRoot <RUN>'
        }
    } else {
        $runtime = Join-Path ([System.IO.Path]::GetFullPath($ProjectRoot)) '.video-director'
        $lockPath = Join-Path $runtime 'runtime-lock.json'
        $shotcraftRoot = Join-Path $runtime 'vendor\video-shotcraft'
        $lockCommit = $null
        if (Test-Path -LiteralPath $lockPath -PathType Leaf) {
            try {
                $lock = Get-Content -LiteralPath $lockPath -Raw -Encoding utf8 | ConvertFrom-Json
                if ($lock.video_shotcraft.root) {
                    $shotcraftRoot = [string]$lock.video_shotcraft.root
                }
                $lockCommit = [string]$lock.video_shotcraft.commit
            } catch {
                $missing += [ordered]@{
                    id = 'runtime-lock'
                    kind = 'project-runtime'
                    reason = "runtime-lock.json is unreadable: $($_.Exception.Message)"
                    configuration_scope = 'project-runtime'
                    install = 'bootstrap.ps1 -ProjectRoot <RUN>'
                }
            }
        }
        $library = Join-Path $shotcraftRoot 'gallery\api\library.json'
        $expectedCommit = [string]$pins.video_shotcraft.commit
        $actualCommit = $null
        if ((Test-Path -LiteralPath $shotcraftRoot -PathType Container) -and $state.commands['git'].available) {
            try {
                $safeRoot = $shotcraftRoot.Replace('\', '/')
                $head = & $state.commands['git'].path -c "safe.directory=$safeRoot" -C $shotcraftRoot rev-parse HEAD 2>$null
                if ($LASTEXITCODE -eq 0 -and $head) {
                    $actualCommit = [string]($head | Select-Object -First 1).Trim()
                }
            } catch {
                $actualCommit = $null
            }
        }
        $shotcraft = [ordered]@{
            root = $shotcraftRoot
            library = $library
            library_available = (Test-Path -LiteralPath $library -PathType Leaf)
            expected_commit = $expectedCommit
            locked_commit = $lockCommit
            actual_commit = $actualCommit
            revision_matches = ($lockCommit -eq $expectedCommit -and $actualCommit -eq $expectedCommit)
        }
        if (-not $shotcraft.library_available -or -not $shotcraft.revision_matches) {
            $missing += [ordered]@{
                id = 'video-shotcraft'
                kind = 'project-runtime'
                reason = 'the validated Video Shotcraft revision is not prepared for this project'
                configuration_scope = 'project-runtime'
                install = 'bootstrap.ps1 -ProjectRoot <RUN>'
            }
        }
    }
}

$hostMissing = @($missing | Where-Object { $_.configuration_scope -eq 'external-host-environment' })
$projectMissing = @($missing | Where-Object { $_.configuration_scope -eq 'project-runtime' })
$phase = if ($hostMissing.Count -gt 0) { 'blocked-host' } elseif ($projectMissing.Count -gt 0) { 'needs-bootstrap' } else { 'ready' }
$payload = [ordered]@{
    schema_version = '1.1'
    status = if ($missing.Count -eq 0) { 'ready' } else { 'blocked' }
    phase = $phase
    host = 'codex-or-compatible-ide'
    project_root = $state.project_root
    runtime_config = $state.runtime_config
    commands = $state.commands
    requested = [ordered]@{
        asr = [bool]$RequireAsr
        jianying = [bool]$RequireJianying
        video_shotcraft = [bool]$RequireShotcraft
    }
    asr = $state.asr
    jianying = $state.jianying
    video_shotcraft = $shotcraft
    missing = $missing
    next_action = switch ($phase) {
        'ready' { 'Environment is ready. Continue with production.' }
        'needs-bootstrap' { 'Host tools are ready. Configure only the listed project-local dependencies with bootstrap.ps1, then rerun preflight.' }
        default { 'Stop before reading media. Configure the listed host tools or paths outside the skill, persist them with configure_runtime.ps1 when needed, restart the IDE if required, then rerun preflight.' }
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
