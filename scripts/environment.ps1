Set-StrictMode -Version 2.0

function Get-VdaDefaultConfigPath {
    $override = [Environment]::GetEnvironmentVariable('VIDEO_DIRECTOR_CONFIG')
    if ($override) {
        return [System.IO.Path]::GetFullPath($override)
    }
    if ([Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT) {
        $localAppData = [Environment]::GetFolderPath('LocalApplicationData')
        return Join-Path $localAppData 'VideoDirectorAgent\runtime.json'
    }
    $homePath = [Environment]::GetFolderPath('UserProfile')
    return Join-Path $homePath '.config/video-director-agent/runtime.json'
}

function Get-VdaRuntimeConfig {
    param([string]$ConfigPath)
    $path = if ($ConfigPath) { [System.IO.Path]::GetFullPath($ConfigPath) } else { Get-VdaDefaultConfigPath }
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        return [pscustomobject]@{ path = $path; exists = $false; data = $null }
    }
    try {
        $data = Get-Content -LiteralPath $path -Raw -Encoding utf8 | ConvertFrom-Json
    } catch {
        throw "Runtime config is unreadable: $path ($($_.Exception.Message))"
    }
    return [pscustomobject]@{ path = $path; exists = $true; data = $data }
}

function Get-VdaConfiguredValue {
    param(
        [object]$Config,
        [string]$Section,
        [string]$Name
    )
    if (-not $Config -or -not $Config.data) {
        return $null
    }
    $sectionProperty = $Config.data.PSObject.Properties[$Section]
    if (-not $sectionProperty -or -not $sectionProperty.Value) {
        return $null
    }
    $valueProperty = $sectionProperty.Value.PSObject.Properties[$Name]
    if (-not $valueProperty) {
        return $null
    }
    return [string]$valueProperty.Value
}

function Get-VdaCommandVersion {
    param(
        [string]$Name,
        [string]$Path
    )
    if (-not $Path) {
        return $null
    }
    $versionSwitch = if ($Name -in @('ffmpeg', 'ffprobe')) { '-version' } else { '--version' }
    try {
        $lines = & $Path $versionSwitch 2>&1
        if ($? -and $lines) {
            return [string]($lines | Select-Object -First 1)
        }
    } catch {
        return $null
    }
    return $null
}

function Test-VdaVersionAtLeast {
    param(
        [string]$VersionText,
        [string]$Minimum
    )
    if (-not $VersionText -or -not $Minimum) {
        return $false
    }
    $match = [regex]::Match($VersionText, '(\d+)\.(\d+)(?:\.(\d+))?')
    if (-not $match.Success) {
        return $false
    }
    $actual = [version]("{0}.{1}.{2}" -f $match.Groups[1].Value, $match.Groups[2].Value, $(if ($match.Groups[3].Success) { $match.Groups[3].Value } else { '0' }))
    $required = [version]$Minimum
    return $actual -ge $required
}

function Get-VdaCommandCandidates {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,
        [string]$ProjectRoot,
        [object]$Config
    )
    $candidates = @()
    $overrideName = 'VIDEO_DIRECTOR_' + $Name.ToUpperInvariant()
    $override = [Environment]::GetEnvironmentVariable($overrideName)
    if ($override) {
        $candidates += [pscustomobject]@{ path = $override; source = "environment:$overrideName" }
    }

    if ($ProjectRoot -and $Name -eq 'python') {
        $runtime = Join-Path ([System.IO.Path]::GetFullPath($ProjectRoot)) '.video-director'
        $candidates += [pscustomobject]@{ path = (Join-Path $runtime '.venv\Scripts\python.exe'); source = 'project-venv' }
        $candidates += [pscustomobject]@{ path = (Join-Path $runtime '.venv/bin/python'); source = 'project-venv' }
    }

    $configured = Get-VdaConfiguredValue -Config $Config -Section 'commands' -Name $Name
    if ($configured) {
        $candidates += [pscustomobject]@{ path = $configured; source = 'persistent-config' }
    }

    $names = if ($Name -eq 'python') { @('python', 'python3') } else { @($Name) }
    foreach ($candidateName in $names) {
        $command = Get-Command $candidateName -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($command -and $command.Source) {
            $candidates += [pscustomobject]@{ path = $command.Source; source = 'PATH' }
        }
    }
    return $candidates
}

function Resolve-VdaCommand {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,
        [string]$ProjectRoot,
        [object]$Config
    )
    foreach ($candidate in (Get-VdaCommandCandidates -Name $Name -ProjectRoot $ProjectRoot -Config $Config)) {
        if (-not (Test-Path -LiteralPath $candidate.path -PathType Leaf)) {
            continue
        }
        $path = [System.IO.Path]::GetFullPath($candidate.path)
        $version = Get-VdaCommandVersion -Name $Name -Path $path
        if ($version) {
            return [pscustomobject]@{ available = $true; path = $path; version = $version; source = $candidate.source }
        }
    }
    return [pscustomobject]@{ available = $false; path = $null; version = $null; source = $null }
}

function Test-VdaPythonModule {
    param(
        [string]$PythonPath,
        [string]$Module
    )
    if (-not $PythonPath) {
        return $false
    }
    try {
        & $PythonPath -c "import importlib.util,sys; sys.exit(0 if importlib.util.find_spec('$Module') else 1)" 2>$null
        return $LASTEXITCODE -eq 0
    } catch {
        return $false
    }
}

function Get-VdaVenvPythonPath {
    param([Parameter(Mandatory = $true)][string]$VenvRoot)
    foreach ($candidate in @((Join-Path $VenvRoot 'Scripts\python.exe'), (Join-Path $VenvRoot 'bin/python'))) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            return $candidate
        }
    }
    return $null
}

function Get-VdaEnvironment {
    param(
        [string]$ProjectRoot,
        [string]$ConfigPath
    )
    $config = Get-VdaRuntimeConfig -ConfigPath $ConfigPath
    $commands = [ordered]@{}
    foreach ($name in @('python', 'ffmpeg', 'ffprobe', 'node', 'npm', 'npx', 'git')) {
        $commands[$name] = Resolve-VdaCommand -Name $name -ProjectRoot $ProjectRoot -Config $config
    }

    $draftOverride = [Environment]::GetEnvironmentVariable('VIDEO_DIRECTOR_JIANYING_DRAFT_ROOT')
    $draftRoot = if ($draftOverride) { $draftOverride } else { Get-VdaConfiguredValue -Config $config -Section 'jianying' -Name 'draft_root' }
    $draftSource = if ($draftOverride) { 'environment:VIDEO_DIRECTOR_JIANYING_DRAFT_ROOT' } elseif ($draftRoot) { 'persistent-config' } else { $null }
    if ($draftRoot) {
        $draftRoot = [System.IO.Path]::GetFullPath($draftRoot)
    }
    $modelCacheOverride = [Environment]::GetEnvironmentVariable('VIDEO_DIRECTOR_ASR_MODEL_CACHE')
    $modelCache = if ($modelCacheOverride) { $modelCacheOverride } else { Get-VdaConfiguredValue -Config $config -Section 'asr' -Name 'model_cache' }
    if ($modelCache) {
        $modelCache = [System.IO.Path]::GetFullPath($modelCache)
    }

    return [pscustomobject]@{
        commands = $commands
        project_root = if ($ProjectRoot) { [System.IO.Path]::GetFullPath($ProjectRoot) } else { $null }
        runtime_config = [ordered]@{ path = $config.path; exists = $config.exists }
        jianying = [ordered]@{
            draft_root = $draftRoot
            available = [bool]($draftRoot -and (Test-Path -LiteralPath $draftRoot -PathType Container))
            source = $draftSource
        }
        asr = [ordered]@{
            model_cache = $modelCache
            available = [bool]($modelCache -and (Test-Path -LiteralPath $modelCache -PathType Container))
            source = if ($modelCacheOverride) { 'environment:VIDEO_DIRECTOR_ASR_MODEL_CACHE' } elseif ($modelCache) { 'persistent-config' } else { $null }
        }
    }
}
