param([string]$GamePath = 'C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition')
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$gameProcess = 'Stronghold Crusader Definitive Edition'
if (Get-Process -Name $gameProcess -ErrorAction SilentlyContinue) {
    throw 'SHCDE is running. This script will not touch a running game.'
}
$destination = Join-Path $GamePath 'BepInEx\plugins\RangerPrototype'
$expected = @{
    'RangerPrototype.dll' = '4E7B74307EC6CDC00908E3F375A019FB3C8FBCFF2A4A223597C1A26FC9FAFBE5'
    'Assets\ranger-barracks-fullbody.png' = '31CFD5CA670BAC24D4FAABD4A7678C6F6423BA7C6F1ECCC50B4AB5087DEEE65C'
    'Assets\ranger-barracks-fullbody-hover.png' = '4402901EBD2355350504F617694F2E7E1D786FA7DCBC411F6D3E99E0AC1815DF'
}
$sources = @{
    'RangerPrototype.dll' = Join-Path $root 'runtime\bin\Release\net481\RangerPrototype.dll'
    'info.json' = Join-Path $root 'runtime\info.json'
    'Assets\ranger-barracks-fullbody.png' = Join-Path $root 'ui-research\Assets\ranger-barracks-fullbody.png'
    'Assets\ranger-barracks-fullbody-hover.png' = Join-Path $root 'ui-research\Assets\ranger-barracks-fullbody-hover.png'
}
$relativePaths = @('RangerPrototype.dll', 'info.json',
    'Assets\ranger-barracks-fullbody.png', 'Assets\ranger-barracks-fullbody-hover.png')
$oldInfo = Get-Content -LiteralPath (Join-Path $destination 'info.json') -Raw | ConvertFrom-Json
$newInfo = Get-Content -LiteralPath $sources['info.json'] -Raw | ConvertFrom-Json
if ($oldInfo.Version -ne '0.2.5' -or $newInfo.Version -ne '0.2.6') {
    throw "Expected installed 0.2.5 and staged 0.2.6; found $($oldInfo.Version) and $($newInfo.Version)."
}
foreach ($relative in $relativePaths) {
    $target = Join-Path $destination $relative
    if (!(Test-Path -LiteralPath $target) -or !(Test-Path -LiteralPath $sources[$relative])) {
        throw "Missing installation input: $relative"
    }
    if ($expected.ContainsKey($relative) -and
        (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne $expected[$relative]) {
        throw "Installed 0.2.5 baseline differs: $relative"
    }
}
# Match the GUI-only build's existing IL audit before copying a new DLL.
$cecil = Join-Path $env:USERPROFILE '.nuget\packages\mono.cecil\0.11.4\lib\net40\Mono.Cecil.dll'
if (!(Test-Path -LiteralPath $cecil)) { throw 'Mono.Cecil audit library is unavailable.' }
Add-Type -LiteralPath $cecil
$assembly = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($sources['RangerPrototype.dll'])
try {
    if ($assembly.MainModule.Types | Where-Object FullName -eq 'RangerPrototype.RangerAiAddon') {
        throw 'Refusing a DLL containing the deferred AI addon.'
    }
    $pluginType = $assembly.MainModule.Types | Where-Object FullName -eq 'RangerPrototype.Plugin'
    $initialize = $pluginType.Methods | Where-Object Name -eq 'Initialize'
    if ($initialize.Body.Instructions | Where-Object {
        $_.Operand -and $_.Operand.ToString() -match 'RangerModdedUnitSettings::Initialize'
    }) { throw 'Refusing a DLL initializing deferred custom-unit settings.' }
}
finally { $assembly.Dispose() }
if (Get-Process -Name $gameProcess -ErrorAction SilentlyContinue) {
    throw 'SHCDE opened during verification; nothing changed.'
}
$backup = Join-Path $root ('output\pre-ranger-ai15-icon-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $backup | Out-Null
foreach ($relative in $relativePaths) {
    $copy = Join-Path $backup $relative
    New-Item -ItemType Directory -Path (Split-Path $copy -Parent) -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $destination $relative) -Destination $copy
    if ((Get-FileHash -LiteralPath $copy -Algorithm SHA256).Hash -ne
        (Get-FileHash -LiteralPath (Join-Path $destination $relative) -Algorithm SHA256).Hash) {
        throw "Backup verification failed: $relative"
    }
}
try {
    foreach ($relative in $relativePaths) {
        $target = Join-Path $destination $relative
        Copy-Item -LiteralPath $sources[$relative] -Destination $target
        if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne
            (Get-FileHash -LiteralPath $sources[$relative] -Algorithm SHA256).Hash) {
            throw "Installed file verification failed: $relative"
        }
    }
}
catch {
    foreach ($relative in $relativePaths) {
        Copy-Item -LiteralPath (Join-Path $backup $relative) -Destination (Join-Path $destination $relative)
    }
    throw
}
$manifest = [pscustomobject]@{
    version = $newInfo.Version
    change = 'AI-adjusted Ranger Barracks normal/hover art and 31x60 card portrait size'
    backup = $backup
    files = @($relativePaths | ForEach-Object {
        [pscustomobject]@{ relativePath = $_; sha256 = (Get-FileHash -LiteralPath (Join-Path $destination $_) -Algorithm SHA256).Hash }
    })
    worldArtChanged = $false
    editorArtChanged = $false
    aiSettingsChanged = $false
}
$manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $root 'output\ranger-ai15-icon-installed.json') -Encoding utf8
Write-Output ("Installed Ranger Barracks icon 0.2.6. Backup: $backup")
