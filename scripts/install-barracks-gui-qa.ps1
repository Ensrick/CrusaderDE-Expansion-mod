param([string]$GamePath = 'C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
    throw 'Close the game before installing the Barracks GUI. This script will not close or attach to it.'
}
& dotnet build (Join-Path $projectRoot 'runtime\RangerPrototype.csproj') -c Release -p:RangerBuildScope=GuiOnly -v minimal
if ($LASTEXITCODE -ne 0) { throw 'GUI-only build failed; nothing installed.' }
$newDll = Join-Path $projectRoot 'runtime\bin\Release\net481\RangerPrototype.dll'
$cecilAuditDll = Join-Path $GamePath 'BepInEx\core\Mono.Cecil.dll'
if (Get-Item -LiteralPath $cecilAuditDll -Stream Zone.Identifier -ErrorAction SilentlyContinue) {
    # A Steam/BepInEx update may mark its DLL as downloaded. Audit the build with
    # the local NuGet copy instead of unblocking or modifying any game-owned file.
    $cecilAuditDll = Join-Path $env:USERPROFILE '.nuget\packages\mono.cecil\0.11.4\lib\net40\Mono.Cecil.dll'
}
if (!(Test-Path -LiteralPath $cecilAuditDll)) { throw 'Mono.Cecil audit library is unavailable; nothing installed.' }
Add-Type -LiteralPath $cecilAuditDll
$assembly = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($newDll)
try {
    if ($assembly.MainModule.Types | Where-Object FullName -eq 'RangerPrototype.RangerAiAddon') {
        throw 'Refusing a build containing the deferred AI addon.'
    }
    $pluginType = $assembly.MainModule.Types | Where-Object FullName -eq 'RangerPrototype.Plugin'
    $initialize = $pluginType.Methods | Where-Object Name -eq 'Initialize'
    if ($initialize.Body.Instructions | Where-Object { $_.Operand -and $_.Operand.ToString() -match 'RangerModdedUnitSettings::Initialize' }) {
        throw 'Refusing a GUI build that initializes the deferred custom-unit settings bridge.'
    }
}
finally { $assembly.Dispose() }
$portrait = Join-Path $projectRoot 'ui-research\Assets\ranger-recruitment-icon.png'
$nativeBackground = Join-Path $projectRoot 'ui-research\Assets\barracks-expanded-native.png'
if (!(Test-Path -LiteralPath $nativeBackground)) { throw 'Native expanded Barracks artwork is missing; nothing installed.' }
$fullBodyIcon = Join-Path $projectRoot 'ui-research\Assets\ranger-barracks-fullbody.png'
if (!(Test-Path -LiteralPath $fullBodyIcon)) { throw 'Full-body outlined Ranger button art is missing; nothing installed.' }
$hoverIcon = Join-Path $projectRoot 'ui-research\Assets\ranger-barracks-fullbody-hover.png'
if (!(Test-Path -LiteralPath $hoverIcon)) { throw 'Full-body Ranger hover art is missing; nothing installed.' }
if ((Get-FileHash -LiteralPath $portrait -Algorithm SHA256).Hash -ne '6EC1967F3075BCD22C56511E14AA664C721023166F34CEF22ABC2D887A60AAB5') {
    throw 'Expected the reviewed normal-attack 3D portrait; staged image differs.'
}
if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) { throw 'Game opened during the build; nothing installed.' }
$plugins = Join-Path $GamePath 'BepInEx\plugins'
$destination = Join-Path $plugins 'RangerPrototype'
$backup = Join-Path $projectRoot ('output\pre-barracks-gui-qa-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $backup | Out-Null
$watched = @($destination, (Join-Path $plugins 'CrusaderDETweaker'), (Join-Path $GamePath 'BepInEx\config\CrusaderDETweaker'))
$manifest = foreach ($directory in $watched) {
    Get-ChildItem -LiteralPath $directory -File -Recurse | Where-Object { $_.FullName -notmatch '\\Diagnostics\\' } | ForEach-Object {
        [pscustomobject]@{ path=$_.FullName; sha256=(Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash }
    }
}
$manifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $backup 'manifest.json') -Encoding utf8
foreach ($relative in @('RangerPrototype.dll','info.json','Assets\ranger-recruitment-icon.png','Assets\barracks-expanded-native.png','Assets\ranger-barracks-fullbody.png','Assets\ranger-barracks-fullbody-hover.png')) {
    $source = Join-Path $destination $relative
    if (Test-Path -LiteralPath $source) {
        $copy = Join-Path $backup $relative
        New-Item -ItemType Directory -Path (Split-Path $copy -Parent) -Force | Out-Null
        Copy-Item -LiteralPath $source -Destination $copy
    }
}
# Retire only this task's obsolete QA-layer files, after preserving and verifying them.
$oldQa = Join-Path $plugins 'RangerEditorUiQA'
foreach ($name in @('RangerEditorUiQA.dll','info.json')) {
    $source = Join-Path $oldQa $name
    if (Test-Path -LiteralPath $source) {
        $archivedFolder = Join-Path $backup 'RangerEditorUiQA'
        New-Item -ItemType Directory -Path $archivedFolder -Force | Out-Null
        $copy = Join-Path $archivedFolder $name
        Copy-Item -LiteralPath $source -Destination $copy
        if ((Get-FileHash -LiteralPath $source).Hash -ne (Get-FileHash -LiteralPath $copy).Hash) { throw 'QA-layer backup verification failed.' }
        Remove-Item -LiteralPath $source
    }
}
Copy-Item -LiteralPath $newDll -Destination (Join-Path $destination 'RangerPrototype.dll')
Copy-Item -LiteralPath (Join-Path $projectRoot 'runtime\info.json') -Destination (Join-Path $destination 'info.json')
Copy-Item -LiteralPath $portrait -Destination (Join-Path $destination 'Assets\ranger-recruitment-icon.png')
Copy-Item -LiteralPath $nativeBackground -Destination (Join-Path $destination 'Assets\barracks-expanded-native.png')
Copy-Item -LiteralPath $fullBodyIcon -Destination (Join-Path $destination 'Assets\ranger-barracks-fullbody.png')
Copy-Item -LiteralPath $hoverIcon -Destination (Join-Path $destination 'Assets\ranger-barracks-fullbody-hover.png')
Set-Content -LiteralPath (Join-Path $projectRoot 'output\barracks-gui-backup-path.txt') -Value $backup -Encoding utf8
Write-Output ('Installed GUI-only build. Backup: ' + $backup)
Write-Output 'World atlas, editor icon, audio, AI settings and Tweaker files were not installed or edited.'
