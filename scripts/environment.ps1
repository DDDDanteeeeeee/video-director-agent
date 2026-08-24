Set-StrictMode -Version 2.0

function Resolve-VdaCommand {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,
        [string]$ProjectRoot
    )

    $overrideName = 'VIDEO_DIRECTOR_' + $Name.ToUpperInvariant()
    $override = [Environment]::GetEnvironmentVariable($overrideName)
    if ($override -and (Test-Path -LiteralPath $override -PathType Leaf)) {
        return [System.IO.Path]::GetFullPath($override)
    }

    if ($ProjectRoot) {
        $projectRuntime = Join-Path ([System.IO.Path]::GetFullPath($ProjectRoot)) '.video-director'
        $projectCandidates = switch ($Name) {
            'python' {
                @(
                    (Join-Path $projectRuntime '.venv\Scripts\python.exe'),
                    (Join-Path $projectRuntime '.venv/bin/python')
                )
            }
            default { @() }
        }
        foreach ($candidate in $projectCandidates) {
            if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                return $candidate
            }
        }
    }

    $names = switch ($Name) {
        'python' { @('python', 'python3') }
        default { @($Name) }
    }
    foreach ($candidateName in $names) {
        $command = Get-Command $candidateName -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($command -and $command.Source -and (Test-Path -LiteralPath $command.Source -PathType Leaf)) {
            return $command.Source
        }
    }

    return $null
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
        $successful = $?
        if ($successful -and $lines) {
            return [string]($lines | Select-Object -First 1)
        }
    } catch {
        return $null
    }
    return $null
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

function Get-VdaEnvironment {
    param([string]$ProjectRoot)

    $commands = [ordered]@{}
    foreach ($name in @('python', 'ffmpeg', 'ffprobe', 'node', 'npm', 'npx', 'git')) {
        $path = Resolve-VdaCommand -Name $name -ProjectRoot $ProjectRoot
        $version = Get-VdaCommandVersion -Name $name -Path $path
        $commands[$name] = [ordered]@{
            available = [bool]($path -and $version)
            path = $path
            version = $version
        }
    }
    return [pscustomobject]@{
        commands = $commands
        project_root = if ($ProjectRoot) { [System.IO.Path]::GetFullPath($ProjectRoot) } else { $null }
    }
}
