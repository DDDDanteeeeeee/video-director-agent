[CmdletBinding()]
param(
    [string]$PythonPath,
    [string]$FfmpegPath,
    [string]$FfprobePath,
    [string]$NodePath,
    [string]$NpmPath,
    [string]$NpxPath,
    [string]$GitPath,
    [string]$JianyingDraftRoot,
    [string]$AsrModelCache,
    [string]$ConfigPath
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'environment.ps1')

$resolvedConfig = if ($ConfigPath) { [System.IO.Path]::GetFullPath($ConfigPath) } else { Get-VdaDefaultConfigPath }
$existing = Get-VdaRuntimeConfig -ConfigPath $resolvedConfig
$commands = [ordered]@{}
if ($existing.data -and $existing.data.PSObject.Properties['commands']) {
    foreach ($property in $existing.data.PSObject.Properties['commands'].Value.PSObject.Properties) {
        $commands[$property.Name] = [string]$property.Value
    }
}
$provided = [ordered]@{
    python = $PythonPath
    ffmpeg = $FfmpegPath
    ffprobe = $FfprobePath
    node = $NodePath
    npm = $NpmPath
    npx = $NpxPath
    git = $GitPath
}

foreach ($entry in $provided.GetEnumerator()) {
    if (-not $entry.Value) {
        continue
    }
    $path = [System.IO.Path]::GetFullPath([string]$entry.Value)
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Configured command does not exist: $($entry.Key) -> $path"
    }
    $version = Get-VdaCommandVersion -Name $entry.Key -Path $path
    if (-not $version) {
        throw "Configured command cannot be executed: $($entry.Key) -> $path"
    }
    $commands[$entry.Key] = $path
}

$jianying = [ordered]@{}
if ($existing.data -and $existing.data.PSObject.Properties['jianying']) {
    foreach ($property in $existing.data.PSObject.Properties['jianying'].Value.PSObject.Properties) {
        $jianying[$property.Name] = [string]$property.Value
    }
}
if ($JianyingDraftRoot) {
    $draftRoot = [System.IO.Path]::GetFullPath($JianyingDraftRoot)
    if (-not (Test-Path -LiteralPath $draftRoot -PathType Container)) {
        throw "Jianying draft root does not exist: $draftRoot"
    }
    $jianying.draft_root = $draftRoot
}

$asr = [ordered]@{}
if ($existing.data -and $existing.data.PSObject.Properties['asr']) {
    foreach ($property in $existing.data.PSObject.Properties['asr'].Value.PSObject.Properties) {
        $asr[$property.Name] = [string]$property.Value
    }
}
if ($AsrModelCache) {
    $modelCache = [System.IO.Path]::GetFullPath($AsrModelCache)
    New-Item -ItemType Directory -Path $modelCache -Force | Out-Null
    $asr.model_cache = $modelCache
}

if ($commands.Count -eq 0 -and $jianying.Count -eq 0 -and $asr.Count -eq 0) {
    throw 'Provide at least one command path, JianyingDraftRoot, or AsrModelCache.'
}

$payload = [ordered]@{
    schema_version = '1.0'
    commands = $commands
    jianying = $jianying
    asr = $asr
}
$parent = Split-Path -Parent $resolvedConfig
New-Item -ItemType Directory -Path $parent -Force | Out-Null
$temporary = "$resolvedConfig.tmp"
$payload | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $temporary -Encoding utf8
Move-Item -LiteralPath $temporary -Destination $resolvedConfig -Force

$result = [ordered]@{
    status = 'configured'
    config_path = $resolvedConfig
    commands = $commands
    jianying = $jianying
    asr = $asr
}
Write-Output ($result | ConvertTo-Json -Depth 5)
