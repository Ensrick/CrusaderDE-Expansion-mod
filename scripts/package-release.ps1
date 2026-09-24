<#
.SYNOPSIS
  REL-01: build the public Ranger-only release and lay it out for Nexus and the Steam Workshop.
  Uploads nothing, installs nothing, launches nothing.

.DESCRIPTION
  1. Reads PluginInfo.Version; only a clean MAJOR.MINOR.PATCH version is packaged.
  2. Builds RangerBuildScope=Release into output/release/<version>/build (its own obj folder, so
     runtime/bin and the dev install are untouched). Fails on any error or warning.
  3. Audits the DLL with scripts/audit-release-dll.ps1 (no headless stage, no diagnostics, no AI
     addon, nothing Hobilar wired, BepInPlugin version = PluginInfo.Version).
  4. Validates the Ranger atlas (native body_archer frame names; the three files) and the voice
     container (65 clips, SHA-256 equal to RangerVoices.json). Loose .wav files are never packaged.
  5. Stages BepInEx/plugins/RangerPrototype/ with: the DLL, a release info.json, the Ranger GUI
     assets (ui-research/Assets minus hobilar-*), RangerAtlas/, RangerAudio/RangerVoices.dat,
     README.txt, LICENSE.txt and the SE logo Override/Assets/GUI/Sprites/RangerPrototype.png
     (64x64, made from ranger-recruitment-icon.png by scripts/make-release-logo.py).
  6. Writes, under output/release/<version>/ (git-ignored):
       nexus/CrusaderDE-Expansion-Ranger-<version>.zip  drag-and-drop: extract into the game folder
       workshop-package/                                 the layout SHCDESE.WorkshopPackager.exe -s expects:
                                                         info.json + steam-preview.png + BepInEx/plugins/...
       workshop-upload/RangerPrototype.map               only with -WorkshopPackager <exe>
       release-manifest.json                             every packaged file with size and SHA-256
  A package whose README/LICENSE still carries a TODO(author) marker is written to a folder
  suffixed -DRAFT and reported as such.

  Replaces the pre-ASSET-01 packager (GuiOnly DLL, 65 loose .wav files, output/dist).

  Workshop reference: SHCDESE 2.8.0 docs/guides/workshop-mod-creation-guide.md (info.json with
  Manifest 1 at the package root AND in the plugin folder; logo at Override/Assets/GUI/Sprites/
  {GUID}.png, 64x64; steam-preview.png 636x358; package with SHCDESE.WorkshopPackager.exe
  -s <workshop-package> -o <file>.map; upload with pdengine.steamugc.tool -a 3024040).

.EXAMPLE
  .\scripts\package-release.ps1
  .\scripts\package-release.ps1 -AtlasDirectory output\candidates\ranger-bowdraw-light-02\atlas -PreviewImage C:\art\steam-preview.png
#>
[CmdletBinding()]
param(
    # Last Ranger atlas recorded as approved (CHANGELOG 0.8.47: "Previous approved atlas:
    # ranger-atlas-approved-0.8.4"). Switch to the light-02 bake once the author verifies it in game.
    [string]$AtlasDirectory = 'output\ranger-atlas-approved-0.8.4',
    [string]$AudioDirectory = 'output\ranger-audio',
    [string]$OutputRoot = 'output\release',
    [string]$DisplayName = 'CrusaderDE Expansion - Ranger',
    [string]$Author = 'Ensrick',
    [string]$Description = 'Adds the Stronghold Crusader 2 Ranger as a new recruitable Barracks unit: own sprites, portraits, voice and balance. Singleplayer.',
    [string]$Website,
    [string]$WorkshopUrl,
    [string]$PreviewImage,
    [string]$WorkshopPackager,
    [string]$GamePath = 'C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$guid = 'RangerPrototype'   # Plugin.Id; renaming it is PROC-01 (a migration), not a packaging option.
function Resolve-RepoPath([string]$p) { if ([IO.Path]::IsPathRooted($p)) { $p } else { Join-Path $root $p } }
function Get-Sha([string]$path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash }
$utf8 = New-Object System.Text.UTF8Encoding($false)

# ------------------------------------------------------------------ 1. version
$pluginInfo = Get-Content -LiteralPath (Join-Path $root 'runtime\PluginInfo.cs') -Raw
$m = [regex]::Match($pluginInfo, 'Version\s*=\s*"(?<v>[^"]+)"')
if (-not $m.Success) { throw 'runtime/PluginInfo.cs has no Version constant.' }
$version = $m.Groups['v'].Value
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw "REL-01: only a clean MAJOR.MINOR.PATCH version is packaged; PluginInfo.Version is '$version'." }

$AtlasDirectory = Resolve-RepoPath $AtlasDirectory
$AudioDirectory = Resolve-RepoPath $AudioDirectory
$outRoot = Resolve-RepoPath $OutputRoot
if (-not $outRoot.StartsWith((Join-Path $root 'output\'), [StringComparison]::OrdinalIgnoreCase)) {
    throw "OutputRoot must live under output/ (git-ignored): $outRoot"
}

$releaseText = @('README.txt', 'LICENSE.txt') | ForEach-Object { Join-Path $root "release\$_" }
$draft = @($releaseText | Where-Object { (Get-Content -LiteralPath $_ -Raw) -match 'TODO\(author\)' }).Count -gt 0
$outDir = Join-Path $outRoot ($version + $(if ($draft) { '-DRAFT' } else { '' }))
if (Test-Path -LiteralPath $outDir) {
    # Never delete: keep the previous output beside the new one.
    $aside = "$outDir.bak.$(Get-Date -Format 'yyyyMMdd-HHmmss')"
    Rename-Item -LiteralPath $outDir -NewName (Split-Path $aside -Leaf)
    Write-Output "Previous output kept at $aside"
}
New-Item -ItemType Directory -Path $outDir -Force | Out-Null

# ------------------------------------------------------------------ 2. build (isolated)
$buildDir = Join-Path $outDir 'build'
$objDir = Join-Path $outRoot 'obj\'
$buildArgs = @('build', (Join-Path $root 'runtime\RangerPrototype.csproj'), '-c', 'Release', '-v', 'minimal',
    '-p:RangerBuildScope=Release', "-p:OutDir=$buildDir\", "-p:IntermediateOutputPath=$objDir")
if ($PSBoundParameters.ContainsKey('GamePath')) { $buildArgs += "-p:GameDir=$GamePath" }
$buildOut = & dotnet @buildArgs 2>&1
$buildOut | ForEach-Object { Write-Output $_ }
if ($LASTEXITCODE -ne 0) { throw 'Release build failed; nothing packaged.' }
$warnings = @($buildOut | Where-Object { $_ -match ': warning ' }).Count
if ($warnings -gt 0) { throw "Release build produced $warnings warning(s); the standard is zero." }
$dll = Join-Path $buildDir 'RangerPrototype.dll'

# ------------------------------------------------------------------ 3. IL audit
& (Join-Path $PSScriptRoot 'audit-release-dll.ps1') -Dll $dll -ExpectedVersion $version

# ------------------------------------------------------------------ 4. asset packs
foreach ($f in 'atlas.json', 'atlas.png', 'atlas_m.png') {
    if (!(Test-Path -LiteralPath (Join-Path $AtlasDirectory $f) -PathType Leaf)) { throw "Ranger atlas file missing: $AtlasDirectory\$f" }
}
$atlas = Get-Content -LiteralPath (Join-Path $AtlasDirectory 'atlas.json') -Raw | ConvertFrom-Json
if (-not $atlas.frames -or @($atlas.frames | Where-Object { $_.name -notmatch '^body_archer-\d+x?$' }).Count) {
    throw 'Ranger atlas must carry explicitly mapped native body_archer frame names.'
}
$voicePack = Join-Path $AudioDirectory 'RangerVoices.dat'
$voiceReportPath = Join-Path $AudioDirectory 'RangerVoices.json'
if (!(Test-Path -LiteralPath $voicePack) -or !(Test-Path -LiteralPath $voiceReportPath)) {
    throw "Missing $voicePack or its report. Build it with: py -3.13 scripts/build-voice-pack.py"
}
$voiceReport = Get-Content -LiteralPath $voiceReportPath -Raw | ConvertFrom-Json
if ($voiceReport.clips -ne 65) { throw "Voice container holds $($voiceReport.clips) clips, expected 65." }
if ((Get-Sha $voicePack) -ne $voiceReport.containerSHA256) { throw 'RangerVoices.dat does not match its report hash.' }

# ------------------------------------------------------------------ 5. stage the plugin folder
$pkg = Join-Path $outDir 'workshop-package'
$plugin = Join-Path $pkg "BepInEx\plugins\$guid"
New-Item -ItemType Directory -Path $plugin -Force | Out-Null
function Add-File([string]$source, [string]$relative) {
    $target = Join-Path $plugin $relative
    New-Item -ItemType Directory -Path (Split-Path $target -Parent) -Force | Out-Null
    Copy-Item -LiteralPath $source -Destination $target
}
Add-File $dll 'RangerPrototype.dll'
$assets = Get-ChildItem -LiteralPath (Join-Path $root 'ui-research\Assets') -Filter *.png | Where-Object { $_.Name -notlike 'hobilar-*' }
foreach ($png in $assets) { Add-File $png.FullName "Assets\$($png.Name)" }
foreach ($f in 'atlas.json', 'atlas.png', 'atlas_m.png') { Add-File (Join-Path $AtlasDirectory $f) "RangerAtlas\$f" }
Add-File $voicePack 'RangerAudio\RangerVoices.dat'
foreach ($t in $releaseText) { Add-File $t (Split-Path $t -Leaf) }

$logo = Join-Path $plugin "Override\Assets\GUI\Sprites\$guid.png"
New-Item -ItemType Directory -Path (Split-Path $logo -Parent) -Force | Out-Null
& py -3 (Join-Path $PSScriptRoot 'make-release-logo.py') (Join-Path $root 'ui-research\Assets\ranger-recruitment-icon.png') $logo
if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $logo)) { throw 'Logo generation failed.' }

# info.json: the same object at the package root (read by the SE archive) and in the plugin folder.
$devInfo = Get-Content -LiteralPath (Join-Path $root 'runtime\info.json') -Raw | ConvertFrom-Json
$info = [ordered]@{
    GUID = $guid; Name = $DisplayName; Version = $version; Author = $Author; Description = $Description
}
if ($Website) { $info.Website = $Website }
if ($WorkshopUrl) { $info.WorkshopUrl = $WorkshopUrl }
$info.SupportedGameVersions = @($devInfo.SupportedGameVersions)
$info.Manifest = 1                 # BepInEx mod (a DLL)
$info.AssetMode = 'Global'         # only the GUID-named logo sits under Override/
$info.NetworkMode = 1              # gameplay-affecting; the mod is singleplayer-only anyway
$infoJson = ($info | ConvertTo-Json -Depth 4)
[IO.File]::WriteAllText((Join-Path $pkg 'info.json'), $infoJson, $utf8)
[IO.File]::WriteAllText((Join-Path $plugin 'info.json'), $infoJson, $utf8)

$previewNote = $null
if ($PreviewImage) {
    $PreviewImage = Resolve-RepoPath $PreviewImage
    Copy-Item -LiteralPath $PreviewImage -Destination (Join-Path $pkg 'steam-preview.png')
}
else { $previewNote = 'No steam-preview.png (636x358) supplied; pass -PreviewImage before a Workshop upload.' }

# Guard: nothing that must never ship.
$staged = Get-ChildItem -LiteralPath $pkg -Recurse -File
$bad = $staged | Where-Object { $_.Extension -in '.wav', '.ogg', '.mp3', '.gr2', '.fbx', '.blend', '.dds', '.tga', '.pdb' -or $_.Name -match '(?i)hobilar' -or $_.Name -eq 'manifest.json' }
if ($bad) { throw "Refusing to package: $(($bad | ForEach-Object Name) -join ', ')" }

# ------------------------------------------------------------------ 6. outputs
$nexusDir = Join-Path $outDir 'nexus'
New-Item -ItemType Directory -Path $nexusDir -Force | Out-Null
$zip = Join-Path $nexusDir "CrusaderDE-Expansion-Ranger-$version.zip"
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$archive = [System.IO.Compression.ZipFile]::Open($zip, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    # Drag-and-drop layout: the zip root is the game folder, so only BepInEx/ goes in.
    foreach ($file in Get-ChildItem -LiteralPath (Join-Path $pkg 'BepInEx') -Recurse -File) {
        $entry = 'BepInEx/' + $file.FullName.Substring((Join-Path $pkg 'BepInEx').Length + 1).Replace('\', '/')
        [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, $file.FullName, $entry, [System.IO.Compression.CompressionLevel]::Optimal)
    }
}
finally { $archive.Dispose() }

$mapFile = $null
if ($WorkshopPackager) {
    $uploadDir = Join-Path $outDir 'workshop-upload'
    New-Item -ItemType Directory -Path $uploadDir -Force | Out-Null
    $mapFile = Join-Path $uploadDir "$guid.map"
    & $WorkshopPackager -s $pkg -o $mapFile
    if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $mapFile)) { throw 'SHCDESE.WorkshopPackager did not produce the .map file.' }
}

$manifest = [ordered]@{
    version = $version; draft = $draft; builtAt = (Get-Date).ToString('s'); scope = 'Release'
    gitCommit = (git -C $root rev-parse HEAD 2>$null); gitDirty = [bool](git -C $root status --porcelain --untracked-files=no 2>$null)
    dllSha256 = (Get-Sha $dll)
    atlasDirectory = $AtlasDirectory; nexusZip = $zip; nexusZipSha256 = (Get-Sha $zip)
    workshopPackage = $pkg; workshopMap = $mapFile
    files = @($staged | Sort-Object FullName | ForEach-Object {
        [ordered]@{ path = $_.FullName.Substring($pkg.Length + 1).Replace('\', '/'); bytes = $_.Length; sha256 = (Get-Sha $_.FullName) } })
}
[IO.File]::WriteAllText((Join-Path $outDir 'release-manifest.json'), ($manifest | ConvertTo-Json -Depth 5), $utf8)

$totalMb = [math]::Round((($staged | Measure-Object Length -Sum).Sum) / 1MB, 1)
Write-Output "Packaged $version$(if ($draft) { ' (DRAFT: README/LICENSE still carry TODO(author))' }): $(@($staged).Count) files, $totalMb MB."
Write-Output "  Nexus zip:        $zip"
Write-Output "  Workshop package: $pkg$(if ($mapFile) { " -> $mapFile" } else { ' (run SHCDESE.WorkshopPackager.exe -s <this> -o <name>.map, or pass -WorkshopPackager)' })"
if ($previewNote) { Write-Output "  NOTE: $previewNote" }
Write-Output 'Nothing was uploaded or installed.'
