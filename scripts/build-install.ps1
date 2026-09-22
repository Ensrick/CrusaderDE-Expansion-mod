param(
    [string]$GamePath = 'C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition',
    [string]$AtlasDirectory,
    [string]$AudioDirectory
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
    throw 'Close the game before installing the prototype. This script will not close it for you.'
}
if (-not $AudioDirectory) { $AudioDirectory = Join-Path $root 'output\ranger-audio' }
$audioManifest = Get-Content -LiteralPath (Join-Path $AudioDirectory 'manifest.json') -Raw | ConvertFrom-Json
if ($audioManifest.sampleCount -ne 65 -or @($audioManifest.samples).Count -ne 65) {
    throw 'The Ranger audio pack must contain the 65 decoded donor clips.'
}
foreach ($sample in $audioManifest.samples) {
    if ($sample.file -notmatch '^Ranger_[A-Za-z_]+[0-9]*\.wav$') { throw 'Unexpected Ranger audio filename.' }
    $samplePath = Join-Path $AudioDirectory $sample.file
    if (-not (Test-Path -LiteralPath $samplePath) -or
        (Get-FileHash -LiteralPath $samplePath -Algorithm SHA256).Hash -ne $sample.sha256) {
        throw ('Ranger audio is missing or changed: ' + $sample.file)
    }
}
& dotnet build (Join-Path $root 'runtime\RangerPrototype.csproj') -c Release -v minimal
if ($LASTEXITCODE -ne 0) { throw 'Build failed; nothing installed.' }
if ($AtlasDirectory) {
    $atlas = Get-Content -LiteralPath (Join-Path $AtlasDirectory 'atlas.json') -Raw | ConvertFrom-Json
    if (-not $atlas.frames -or @($atlas.frames | Where-Object { $_.name -notmatch '^body_archer-\d+x?$' }).Count) {
        throw 'Atlas must have explicitly mapped native body_archer frame names; semantic-only atlases cannot be installed.'
    }
    foreach ($file in @('atlas.png', 'atlas_m.png')) {
        if (-not (Test-Path -LiteralPath (Join-Path $AtlasDirectory $file))) { throw ('Missing atlas file: ' + $file) }
    }
}
$destination = Join-Path $GamePath 'BepInEx\plugins\RangerPrototype'
New-Item -ItemType Directory -Path $destination -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $destination 'Assets') -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $root 'runtime\bin\Release\net481\RangerPrototype.dll') -Destination (Join-Path $destination 'RangerPrototype.dll')
Copy-Item -LiteralPath (Join-Path $root 'runtime\info.json') -Destination (Join-Path $destination 'info.json')
Copy-Item -LiteralPath (Join-Path $root 'ui-research\Assets\ranger-icon.png') -Destination (Join-Path $destination 'Assets\ranger-icon.png')
Copy-Item -LiteralPath (Join-Path $root 'ui-research\Assets\ranger-recruitment-icon.png') -Destination (Join-Path $destination 'Assets\ranger-recruitment-icon.png')
$audioDestination = Join-Path $destination 'RangerAudio'
New-Item -ItemType Directory -Path $audioDestination -Force | Out-Null
foreach ($sample in $audioManifest.samples) {
    Copy-Item -LiteralPath (Join-Path $AudioDirectory $sample.file) -Destination (Join-Path $audioDestination $sample.file)
}
Copy-Item -LiteralPath (Join-Path $AudioDirectory 'manifest.json') -Destination (Join-Path $audioDestination 'manifest.json')
if ($AtlasDirectory) {
    $atlasDestination = Join-Path $destination 'RangerAtlas'
    New-Item -ItemType Directory -Path $atlasDestination -Force | Out-Null
    foreach ($file in @('atlas.json', 'atlas.png', 'atlas_m.png')) {
        Copy-Item -LiteralPath (Join-Path $AtlasDirectory $file) -Destination (Join-Path $atlasDestination $file)
    }
}
Write-Output ('Installed prototype: ' + $destination)
Write-Output 'No application was launched. Headless checks use scripts/test-headless.ps1.'
