<#
.SYNOPSIS
  Build a distributable zip of CrusaderDE-Expansion-mod for someone else to install.

.DESCRIPTION
  scripts/install.ps1 installs into THIS machine's game. This produces a drop-in archive
  instead, laid out so a user unzips it over their game folder:

      BepInEx/plugins/RangerPrototype/...

  It builds the same file set install.ps1 installs, from the same sources, so a package can
  never disagree with a local install. Deliberate exclusions: the Diagnostics folder (a local
  frame trace) and anything not in the install set.

  Checks, because a broken package is worse than no package:
    * version comes from runtime/PluginInfo.cs and must match the built DLL's BepInPlugin
      attribute, so a stale bin/ cannot be shipped as a new version;
    * the GuiOnly IL audit, same as install.ps1 - no AI addon, no modded-unit settings;
    * the approved atlas frame names and all 65 hashed audio clips;
    * every file is hashed into the package manifest.

  The audio ships as loose .wav by the author's decision (ASSETS.md, ASSET-01). The zip
  therefore contains donor-derived audio: it is for distributing the MOD, and is not a
  donor asset pack. Do not publish the extracted audio on its own.

.EXAMPLE
  .\scripts\package-release.ps1
  .\scripts\package-release.ps1 -OutputDirectory D:\dist
#>
[CmdletBinding()]
param(
    [string]$OutputDirectory,
    [string]$AtlasDirectory,
    [string]$AudioDirectory,
    [switch]$AllowDirtyTree
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $root
$utf8 = New-Object System.Text.UTF8Encoding($false)
function Get-Sha([string]$p) { (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash }

# ---- version, single-sourced -------------------------------------------------
$pluginInfo = Get-Content -LiteralPath (Join-Path $root 'runtime\PluginInfo.cs') -Raw
$m = [regex]::Match($pluginInfo, 'Version\s*=\s*"(?<v>\d+\.\d+\.\d+)"')
if (-not $m.Success) { throw 'runtime/PluginInfo.cs has no Version constant.' }
$version = $m.Groups['v'].Value

$dll = Join-Path $root 'runtime\bin\Release\net481\RangerPrototype.dll'
if (!(Test-Path -LiteralPath $dll)) { throw "No built DLL at $dll. Run scripts/install.ps1 or dotnet build first." }

# ---- IL audit: version match + GuiOnly scope ---------------------------------
$cecil = Get-ChildItem -Path (Join-Path $env:USERPROFILE '.nuget\packages\mono.cecil') -Recurse -Filter Mono.Cecil.dll -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -match '\\lib\\net40\\' } | Sort-Object FullName -Descending | Select-Object -First 1
if (-not $cecil) { throw 'Mono.Cecil (net40) not found; refusing to package without the IL audit.' }
Add-Type -LiteralPath $cecil.FullName
$assembly = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($dll)
try {
    $pluginType = $assembly.MainModule.Types | Where-Object FullName -eq 'RangerPrototype.Plugin'
    $attr = $pluginType.CustomAttributes | Where-Object { $_.AttributeType.Name -eq 'BepInPlugin' }
    $attrVersion = [string]$attr.ConstructorArguments[2].Value
    if ($attrVersion -ne $version) {
        throw "Built DLL reports $attrVersion but PluginInfo says $version. Rebuild before packaging."
    }
    if ($assembly.MainModule.Types | Where-Object FullName -eq 'RangerPrototype.RangerAiAddon') {
        throw 'Refusing to package a DLL containing the deferred AI addon.'
    }
    $initialize = $pluginType.Methods | Where-Object Name -eq 'Initialize'
    if ($initialize.Body.Instructions | Where-Object { $_.Operand -and $_.Operand.ToString() -match 'RangerModdedUnitSettings::Initialize' }) {
        throw 'Refusing to package a DLL initializing deferred custom-unit settings.'
    }
}
finally { $assembly.Dispose() }

# ---- approved asset packs ----------------------------------------------------
if (-not $AtlasDirectory) { $AtlasDirectory = Join-Path $root 'output\ranger-atlas-balanced' }
if (-not $AudioDirectory) { $AudioDirectory = Join-Path $root 'output\ranger-audio' }
$atlas = Get-Content -LiteralPath (Join-Path $AtlasDirectory 'atlas.json') -Raw | ConvertFrom-Json
if (-not $atlas.frames -or @($atlas.frames | Where-Object { $_.name -notmatch '^body_archer-\d+x?$' }).Count) {
    throw 'Atlas must carry explicitly mapped native body_archer frame names.'
}
$audioManifest = Get-Content -LiteralPath (Join-Path $AudioDirectory 'manifest.json') -Raw | ConvertFrom-Json
if ($audioManifest.sampleCount -ne 65 -or @($audioManifest.samples).Count -ne 65) { throw 'Expected the 65 decoded donor clips.' }
foreach ($s in $audioManifest.samples) {
    if ((Get-Sha (Join-Path $AudioDirectory $s.file)) -ne $s.sha256) { throw "Audio changed or missing: $($s.file)" }
}

# ---- file set: identical to what install.ps1 installs ------------------------
$assetsDir = Join-Path $root 'ui-research\Assets'
$fileSet = [ordered]@{ 'RangerPrototype.dll' = $dll; 'info.json' = (Join-Path $root 'runtime\info.json') }
foreach ($png in Get-ChildItem -LiteralPath $assetsDir -Filter *.png) { $fileSet["Assets\$($png.Name)"] = $png.FullName }
foreach ($f in 'atlas.json', 'atlas.png', 'atlas_m.png') { $fileSet["RangerAtlas\$f"] = Join-Path $AtlasDirectory $f }
$fileSet['RangerAudio\manifest.json'] = Join-Path $AudioDirectory 'manifest.json'
foreach ($s in $audioManifest.samples) { $fileSet["RangerAudio\$($s.file)"] = Join-Path $AudioDirectory $s.file }
foreach ($kv in $fileSet.GetEnumerator()) { if (!(Test-Path -LiteralPath $kv.Value)) { throw "Missing package input: $($kv.Key)" } }

# ---- stage ------------------------------------------------------------------
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $root 'output\dist' }
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$stage = Join-Path $OutputDirectory ("stage-" + $version + "-" + $stamp)
$pluginRoot = Join-Path $stage 'BepInEx\plugins\RangerPrototype'
New-Item -ItemType Directory -Path $pluginRoot -Force | Out-Null
$records = foreach ($kv in $fileSet.GetEnumerator()) {
    $target = Join-Path $pluginRoot $kv.Key
    New-Item -ItemType Directory -Path (Split-Path $target -Parent) -Force | Out-Null
    Copy-Item -LiteralPath $kv.Value -Destination $target
    $hash = Get-Sha $target
    if ($hash -ne (Get-Sha $kv.Value)) { throw "Copy verification failed: $($kv.Key)" }
    [pscustomobject]@{ relativePath = $kv.Key; sha256 = $hash; bytes = (Get-Item -LiteralPath $target).Length }
}

$readme = @"
CrusaderDE-Expansion-mod - Ranger, version $version

Adds the Stronghold Crusader 2 Ranger to Stronghold Crusader: Definitive Edition as a
recruitable unit at the ordinary European Stone Barracks.

REQUIREMENTS
  Stronghold Crusader: Definitive Edition
  BepInEx 5
  SHCDE-SE (Script Extender) 1.44
  Singleplayer only. Multiplayer is not supported and is deliberately gated off.

INSTALL
  Close the game, then unzip this archive into your game folder so the files land in
  <game>\BepInEx\plugins\RangerPrototype\. Start the game.

REMOVE
  Delete the RangerPrototype folder. Saves made with Rangers will lose those units.

NOTES
  The Ranger is a variant of the Archer, so it uses the Archer's assembly point and
  equipment rules. Existing units and buildings are unchanged.

This is a prototype. Report problems with your BepInEx\LogOutput.log attached.
"@
[IO.File]::WriteAllText((Join-Path $stage 'README.txt'), $readme, $utf8)

$manifest = [pscustomobject]@{
    mod = 'CrusaderDE-Expansion-mod'; plugin = 'RangerPrototype'; version = $version
    builtAt = (Get-Date).ToString('s'); dllSha256 = (Get-Sha $dll)
    gitCommit = (git rev-parse HEAD 2>$null); gitDirty = [bool](git status --porcelain 2>$null)
    supportedGameVersions = (Get-Content -LiteralPath (Join-Path $root 'runtime\info.json') -Raw | ConvertFrom-Json).SupportedGameVersions
    fileCount = @($records).Count; files = @($records)
}
[IO.File]::WriteAllText((Join-Path $stage 'package-manifest.json'), ($manifest | ConvertTo-Json -Depth 6), $utf8)

if ($manifest.gitDirty -and -not $AllowDirtyTree) {
    Write-Warning 'Working tree is dirty; this package cannot be reproduced from a commit. Pass -AllowDirtyTree to accept.'
}

$zip = Join-Path $OutputDirectory ("CrusaderDE-Expansion-mod-$version.zip")
if (Test-Path -LiteralPath $zip) { Rename-Item -LiteralPath $zip -NewName ((Split-Path $zip -Leaf) + ".bak.$stamp") }
Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $zip -CompressionLevel Optimal
Write-Output ("Packaged {0} -> {1} ({2:N1} MB, {3} files)" -f $version, $zip, ((Get-Item $zip).Length / 1MB), @($records).Count)
Write-Output "Staged tree kept at $stage"
Write-Output 'Contains donor-derived audio by design (ASSETS.md / ASSET-01). Distribute the MOD, never the clips alone.'
