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

$minimumVersions = [ordered]@{
    python = [string]$pins.python_minimum
    node = [string]$pins.node_minimum
}
foreach ($entry in $minimumVersions.GetEnumerator()) {
    $command = $state.commands[$entry.Key]
    if ($command.available -and -not (Test-VdaVersionAtLeast -VersionText $command.version -Minimum $entry.Value)) {
        $missing += [ordered]@{
            id = "$($entry.Key)-version"
            kind = 'system-command-version'
            reason = "$($entry.Key) $($entry.Value)+ is required; detected $($command.version)"
            configuration_scope = 'external-host-environment'
        }
    }
}

$pythonPath = $state.commands['python'].path
$shotcraft = $null
$projectRuntime = $null
if ($ProjectRoot) {
    $runtime = Join-Path ([System.IO.Path]::GetFullPath($ProjectRoot)) '.video-director'
    $lockPath = Join-Path $runtime 'runtime-lock.json'
    $lock = $null
    if (Test-Path -LiteralPath $lockPath -PathType Leaf) {
        try {
            $lock = Get-Content -LiteralPath $lockPath -Raw -Encoding utf8 | ConvertFrom-Json
        } catch {
            $missing += [ordered]@{
                id = 'runtime-lock'
                kind = 'project-runtime'
                reason = "runtime-lock.json is unreadable: $($_.Exception.Message)"
                configuration_scope = 'project-runtime'
                install = 'bootstrap.ps1 -ProjectRoot <RUN>'
            }
        }
    } else {
        $missing += [ordered]@{
            id = 'runtime-lock'
            kind = 'project-runtime'
            reason = 'fixed project runtime has not been bootstrapped'
            configuration_scope = 'project-runtime'
            install = 'bootstrap.ps1 -ProjectRoot <RUN>'
        }
    }

    foreach ($module in @('jsonschema', 'PIL')) {
        if (-not (Test-VdaPythonModule -PythonPath $pythonPath -Module $module)) {
            $missing += [ordered]@{
                id = $module
                kind = 'project-python-module'
                reason = "$module is part of the fixed project runtime"
                configuration_scope = 'project-runtime'
                install = 'bootstrap.ps1 -ProjectRoot <RUN>'
            }
        }
    }

    $shotcraftRoot = Join-Path $runtime 'vendor\video-shotcraft'
    if ($lock -and $lock.video_shotcraft.root) {
        $shotcraftRoot = [string]$lock.video_shotcraft.root
    }
    $library = Join-Path $shotcraftRoot 'gallery\api\library.json'
    $packageLock = Join-Path $shotcraftRoot 'package-lock.json'
    $installedNodeLock = Join-Path $shotcraftRoot 'node_modules\.package-lock.json'
    $expectedCommit = [string]$pins.video_shotcraft.commit
    $actualCommit = $null
    $cleanCheckout = $false
    if ((Test-Path -LiteralPath $shotcraftRoot -PathType Container) -and $state.commands['git'].available) {
        try {
            $safeRoot = $shotcraftRoot.Replace('\', '/')
            $head = & $state.commands['git'].path -c "safe.directory=$safeRoot" -C $shotcraftRoot rev-parse HEAD 2>$null
            if ($LASTEXITCODE -eq 0 -and $head) {
                $actualCommit = [string]($head | Select-Object -First 1).Trim()
                $dirty = & $state.commands['git'].path -c "safe.directory=$safeRoot" -C $shotcraftRoot status --porcelain 2>$null
                $cleanCheckout = ($LASTEXITCODE -eq 0 -and -not $dirty)
            }
        } catch {
            $actualCommit = $null
        }
    }
    $lockedCommit = if ($lock) { [string]$lock.video_shotcraft.commit } else { $null }
    $shotcraft = [ordered]@{
        root = $shotcraftRoot
        library = $library
        library_available = (Test-Path -LiteralPath $library -PathType Leaf)
        package_lock_available = (Test-Path -LiteralPath $packageLock -PathType Leaf)
        node_dependencies_ready = (Test-Path -LiteralPath $installedNodeLock -PathType Leaf)
        expected_commit = $expectedCommit
        locked_commit = $lockedCommit
        actual_commit = $actualCommit
        clean_checkout = $cleanCheckout
        revision_matches = ($lockedCommit -eq $expectedCommit -and $actualCommit -eq $expectedCommit -and $cleanCheckout)
    }
    if (-not $shotcraft.library_available -or -not $shotcraft.package_lock_available -or -not $shotcraft.node_dependencies_ready -or -not $shotcraft.revision_matches) {
        $missing += [ordered]@{
            id = 'video-shotcraft-remotion'
            kind = 'project-runtime'
            reason = 'the fixed Video Shotcraft revision and its Remotion dependencies are not fully prepared'
            configuration_scope = 'project-runtime'
            install = 'bootstrap.ps1 -ProjectRoot <RUN>'
        }
    }

    $hyperframesVersion = [string]$pins.hyperframes.version
    $hyperframesExecutable = if ([Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT) {
        Join-Path $runtime 'node-runtime\node_modules\.bin\hyperframes.cmd'
    } else {
        Join-Path $runtime 'node-runtime/node_modules/.bin/hyperframes'
    }
    $hyperframesReady = Test-Path -LiteralPath $hyperframesExecutable -PathType Leaf
    $lockedHyperframesVersion = if ($lock) { [string]$lock.hyperframes.version } else { $null }
    $hyperframesPackageJson = Join-Path $runtime 'node-runtime\node_modules\hyperframes\package.json'
    $actualHyperframesVersion = $null
    if (Test-Path -LiteralPath $hyperframesPackageJson -PathType Leaf) {
        try { $actualHyperframesVersion = [string](Get-Content -LiteralPath $hyperframesPackageJson -Raw -Encoding utf8 | ConvertFrom-Json).version } catch { $actualHyperframesVersion = $null }
    }
    if (-not $hyperframesReady -or $lockedHyperframesVersion -ne $hyperframesVersion -or $actualHyperframesVersion -ne $hyperframesVersion) {
        $missing += [ordered]@{
            id = 'hyperframes'
            kind = 'project-runtime'
            reason = "HyperFrames $hyperframesVersion is part of the fixed project runtime"
            configuration_scope = 'project-runtime'
            install = 'bootstrap.ps1 -ProjectRoot <RUN>'
        }
    }
    $projectRuntime = [ordered]@{
        root = $runtime
        lock = $lockPath
        core_python_ready = ((Test-VdaPythonModule -PythonPath $pythonPath -Module 'jsonschema') -and (Test-VdaPythonModule -PythonPath $pythonPath -Module 'PIL'))
        hyperframes = [ordered]@{
            version = $hyperframesVersion
            locked_version = $lockedHyperframesVersion
            actual_version = $actualHyperframesVersion
            executable = $hyperframesExecutable
            ready = $hyperframesReady
        }
    }
}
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

if ($RequireShotcraft -and -not $ProjectRoot) {
    $missing += [ordered]@{
        id = 'project-root'
        kind = 'project-runtime'
        reason = 'ProjectRoot is required to validate the fixed project runtime'
        configuration_scope = 'project-runtime'
        install = 'bootstrap.ps1 -ProjectRoot <RUN>'
    }
}

$hostMissing = @($missing | Where-Object { $_.configuration_scope -eq 'external-host-environment' })
$projectMissing = @($missing | Where-Object { $_.configuration_scope -eq 'project-runtime' })
$phase = if ($hostMissing.Count -gt 0) { 'blocked-host' } elseif ($projectMissing.Count -gt 0) { 'needs-bootstrap' } else { 'ready' }
$payload = [ordered]@{
    schema_version = '1.2'
    status = if ($missing.Count -eq 0) { 'ready' } else { 'blocked' }
    phase = $phase
    host = 'codex-or-compatible-ide'
    project_root = $state.project_root
    runtime_config = $state.runtime_config
    commands = $state.commands
    requested = [ordered]@{
        asr = [bool]$RequireAsr
        jianying = [bool]$RequireJianying
        fixed_project_runtime = [bool]$ProjectRoot
    }
    asr = $state.asr
    jianying = $state.jianying
    video_shotcraft = $shotcraft
    project_runtime = $projectRuntime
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
