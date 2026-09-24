<#
.SYNOPSIS
  Canonical build + install for CrusaderDE-Expansion-mod (plugin RangerPrototype).
  Replaces the per-change install-*.ps1 scripts. One command, one manifest, one backup.

.DESCRIPTION
  1. Refuses to run while the game is open (before AND after the build).
  2. Reads the version from runtime/PluginInfo.cs (single source) and stamps runtime/info.json.
  3. Requires the version to be NEWER than the installed one (every installed change is a bump).
  4. dotnet build Release; fails on errors and on warnings (the project standard is zero).
  5. IL audit (Mono.Cecil): BepInPlugin attribute version == PluginInfo.Version; for the GuiOnly
     scope, no RangerAiAddon type and no RangerModdedUnitSettings::Initialize call. For the REL-01
     public scope (-Scope Release) additionally scripts/audit-release-dll.ps1: no headless stage,
     no diagnostics, no Hobilar runtime and nothing Hobilar wired by Plugin. A Release install
     carries no hobilar-*.png and refuses -HobilarAtlasDirectory.
  6. Validates the approved atlas (native body_archer frame names) and audio pack (65 hashed clips).
  7. Backs up every installed file that will change to output/backups/<oldVersion>-<stamp>/,
     copies the full file set, verifies every hash, restores the backup on any failure.
  8. Writes installed.json (tracked) + appends output/install-history.jsonl.

.EXAMPLE
  .\scripts\install.ps1 -Change "GUI-01: restore selected-unit shield background"
  .\scripts\install.ps1 -DryRun            # build + audit + diff report, copy nothing
  .\scripts\install.ps1 -Scope Release -Change "REL-01: public build QA"   # the Ranger-only public build
  .\scripts\install.ps1 -Rollback 'output\backups\0.2.6-20260921-201500'
#>
[CmdletBinding()]
param(
    [string]$GamePath = 'C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition',
    [string]$Change,
    [string]$Rollback,
    [string]$Scope = 'GuiOnly',
    [string]$AtlasDirectory,
    [string]$HobilarAtlasDirectory,
    [string]$AudioDirectory,
    [string]$HobilarAudioDirectory,
    [string]$HobilarVariantDirectory,
    [switch]$DryRun,
    [switch]$SkipBuild,
    [switch]$AllowWarnings,
    [switch]$AllowSameVersion
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$gameProcess = 'Stronghold Crusader Definitive Edition'
$destination = Join-Path $GamePath 'BepInEx\plugins\RangerPrototype'
$utf8 = New-Object System.Text.UTF8Encoding($false)

function Assert-GameClosed([string]$when) {
    if (Get-Process -Name $gameProcess -ErrorAction SilentlyContinue) {
        throw "SHCDE is running ($when). This script never touches a running game."
    }
}
function Get-Sha([string]$path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash }
function Write-Json([string]$path, $object) {
    [IO.File]::WriteAllText($path, ($object | ConvertTo-Json -Depth 6), $utf8)
}
function Read-InstalledVersion {
    $info = Join-Path $destination 'info.json'
    if (Test-Path -LiteralPath $info) { (Get-Content -LiteralPath $info -Raw | ConvertFrom-Json).Version } else { $null }
}
function Invoke-InstallFileCopy($plan, [string]$destination, [string]$backupDir, $backedUp) {
    # Record a new target before copying: Copy-Item can create a partial file and then fail.
    # Never remove an unexpected file that appeared after the plan was calculated.
    $created = [System.Collections.Generic.List[string]]::new()
    try {
        foreach ($p in ($plan | Where-Object state -ne 'unchanged')) {
            $target = Join-Path $destination $p.relativePath
            if ($p.state -eq 'new') {
                if (Test-Path -LiteralPath $target) {
                    throw "Install target appeared after planning; refusing to overwrite it: $target"
                }
                $created.Add($target)
            }
            New-Item -ItemType Directory -Path (Split-Path $target -Parent) -Force | Out-Null
            Copy-Item -LiteralPath $p.source -Destination $target
            if ((Get-Sha $target) -ne $p.sha256) { throw "Installed file verification failed: $($p.relativePath)" }
        }
    }
    catch {
        $installError = $_
        $rollbackErrors = [System.Collections.Generic.List[string]]::new()
        foreach ($b in $backedUp) {
            try {
                $target = Join-Path $destination $b.relativePath
                Copy-Item -LiteralPath (Join-Path $backupDir $b.relativePath) -Destination $target
                if ((Get-Sha $target) -ne $b.sha256) { throw "Restore verification failed: $($b.relativePath)" }
            }
            catch { $rollbackErrors.Add("$($b.relativePath): $($_.Exception.Message)") }
        }
        foreach ($target in $created) {
            try {
                if (Test-Path -LiteralPath $target -PathType Leaf) {
                    Remove-Item -LiteralPath $target -Force
                }
            }
            catch { $rollbackErrors.Add("$target`: $($_.Exception.Message)") }
        }
        if ($rollbackErrors.Count -gt 0) {
            throw "Install failed: $($installError.Exception.Message). Rollback incomplete: $($rollbackErrors -join '; ')"
        }
        throw $installError
    }
}

# ---------------------------------------------------------------- rollback mode
if ($Rollback) {
    Assert-GameClosed 'rollback'
    $backupDir = if ([IO.Path]::IsPathRooted($Rollback)) { $Rollback } else { Join-Path $root $Rollback }
    $backupManifest = Join-Path $backupDir 'backup.json'
    if (!(Test-Path -LiteralPath $backupManifest)) { throw "No backup.json in $backupDir" }
    $entries = Get-Content -LiteralPath $backupManifest -Raw | ConvertFrom-Json
    foreach ($e in $entries.files) {
        $src = Join-Path $backupDir $e.relativePath
        if ((Get-Sha $src) -ne $e.sha256) { throw "Backup file changed since it was taken: $($e.relativePath)" }
    }
    foreach ($e in $entries.files) {
        $target = Join-Path $destination $e.relativePath
        New-Item -ItemType Directory -Path (Split-Path $target -Parent) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $backupDir $e.relativePath) -Destination $target
        if ((Get-Sha $target) -ne $e.sha256) { throw "Restore verification failed: $($e.relativePath)" }
    }
    $restored = Read-InstalledVersion
    Write-Json (Join-Path $root 'installed.json') ([pscustomobject]@{
        version = $restored; installedAt = (Get-Date).ToString('s'); change = "ROLLBACK from $backupDir"
        scope = $entries.scope; files = $entries.files; rollbackOf = $entries.replacedByVersion })
    Write-Output "Rolled back to $restored from $backupDir. Files new in the later build were left in place (listed in backup.json 'newFiles')."
    exit 0
}

# ---------------------------------------------------------------- inputs
if (-not $Change -and -not $DryRun) { throw 'Pass -Change "<ISSUE-ID>: <one line>" (it is recorded in installed.json and the history).' }
if ($Scope -eq 'Release' -and $HobilarAtlasDirectory) { throw 'REL-01: the Release scope is the Ranger alone; it never installs a HobilarAtlas.' }
Assert-GameClosed 'start'

$pluginInfo = Get-Content -LiteralPath (Join-Path $root 'runtime\PluginInfo.cs') -Raw
$m = [regex]::Match($pluginInfo, 'Version\s*=\s*"(?<v>\d+\.\d+\.\d+)"')
if (-not $m.Success) { throw 'runtime/PluginInfo.cs has no Version = "x.y.z" constant.' }
$version = $m.Groups['v'].Value
$installedVersion = Read-InstalledVersion
if ($installedVersion -and -not $AllowSameVersion -and [version]$version -le [version]$installedVersion) {
    throw "PluginInfo.Version $version is not newer than installed $installedVersion. Bump it (every installed change is its own version) or pass -AllowSameVersion for a deliberate rebuild."
}

# Stamp info.json in place (regex, so formatting and other keys are untouched).
$infoPath = Join-Path $root 'runtime\info.json'
$infoText = Get-Content -LiteralPath $infoPath -Raw
$stamped = [regex]::Replace($infoText, '("Version"\s*:\s*")[^"]*(")', ('${1}' + $version + '${2}'))
if ($stamped -ne $infoText) { [IO.File]::WriteAllText($infoPath, $stamped, $utf8); Write-Output "Stamped runtime/info.json Version = $version" }

# ---------------------------------------------------------------- build
$dll = Join-Path $root 'runtime\bin\Release\net481\RangerPrototype.dll'
$warningCount = 0
if (-not $SkipBuild) {
    $buildOut = & dotnet build (Join-Path $root 'runtime\RangerPrototype.csproj') -c Release -v minimal "-p:RangerBuildScope=$Scope" 2>&1
    $buildOut | ForEach-Object { Write-Output $_ }
    if ($LASTEXITCODE -ne 0) { throw 'Build failed; nothing installed.' }
    $warningCount = @($buildOut | Where-Object { $_ -match ': warning ' }).Count
    if ($warningCount -gt 0 -and -not $AllowWarnings) { throw "Build produced $warningCount warning(s); the standard is zero. Fix them or pass -AllowWarnings (recorded in the manifest)." }
}
if (!(Test-Path -LiteralPath $dll)) { throw "No build output at $dll" }

# ---------------------------------------------------------------- IL audit
$cecil = Get-ChildItem -Path (Join-Path $env:USERPROFILE '.nuget\packages\mono.cecil') -Recurse -Filter Mono.Cecil.dll -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -match '\\lib\\net40\\' } | Sort-Object FullName -Descending | Select-Object -First 1
if (-not $cecil) { throw 'Mono.Cecil (net40) not found in the NuGet cache; the IL audit cannot run.' }
Add-Type -LiteralPath $cecil.FullName
$assembly = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($dll)
try {
    $pluginType = $assembly.MainModule.Types | Where-Object FullName -eq 'RangerPrototype.Plugin'
    $attr = $pluginType.CustomAttributes | Where-Object { $_.AttributeType.Name -eq 'BepInPlugin' }
    $attrVersion = [string]$attr.ConstructorArguments[2].Value
    if ($attrVersion -ne $version) { throw "DLL BepInPlugin version '$attrVersion' != PluginInfo.Version '$version' (stale build?)." }
    if ($Scope -eq 'GuiOnly' -or $Scope -eq 'Release') {
        if ($assembly.MainModule.Types | Where-Object FullName -eq 'RangerPrototype.RangerAiAddon') { throw 'GuiOnly audit: DLL contains RangerAiAddon.' }
        $initialize = $pluginType.Methods | Where-Object Name -eq 'Initialize'
        if ($initialize.Body.Instructions | Where-Object { $_.Operand -and $_.Operand.ToString() -match 'RangerModdedUnitSettings::Initialize' }) {
            throw 'GuiOnly audit: Plugin.Initialize calls RangerModdedUnitSettings::Initialize.'
        }
    }
}
finally { $assembly.Dispose() }
if ($Scope -eq 'Release') {
    # REL-01: the public build. Throws on any headless stage, diagnostic, AI addon or wired Hobilar code.
    & (Join-Path $PSScriptRoot 'audit-release-dll.ps1') -Dll $dll
}

# ---------------------------------------------------------------- approved asset packs
if (-not $AtlasDirectory) { $AtlasDirectory = Join-Path $root 'output\ranger-atlas-balanced' }
if (-not $AudioDirectory) { $AudioDirectory = Join-Path $root 'output\ranger-audio' }
$atlas = Get-Content -LiteralPath (Join-Path $AtlasDirectory 'atlas.json') -Raw | ConvertFrom-Json
if (-not $atlas.frames -or @($atlas.frames | Where-Object { $_.name -notmatch '^body_archer-\d+x?$' }).Count) {
    throw 'Atlas must carry explicitly mapped native body_archer frame names.'
}
$audioManifest = Get-Content -LiteralPath (Join-Path $AudioDirectory 'manifest.json') -Raw | ConvertFrom-Json
if ($audioManifest.sampleCount -ne 65 -or @($audioManifest.samples).Count -ne 65) { throw 'Ranger audio pack must contain the 65 decoded donor clips.' }
foreach ($s in $audioManifest.samples) {
    if ($s.file -notmatch '^Ranger_[A-Za-z_]+[0-9]*\.wav$') { throw "Unexpected Ranger audio filename: $($s.file)" }
    if ((Get-Sha (Join-Path $AudioDirectory $s.file)) -ne $s.sha256) { throw "Ranger audio missing or changed: $($s.file)" }
}

# ---------------------------------------------------------------- file set  (relativePath -> source)
$assetsDir = Join-Path $root 'ui-research\Assets'
$fileSet = [ordered]@{
    'RangerPrototype.dll' = $dll
    'info.json'           = $infoPath
}
foreach ($png in Get-ChildItem -LiteralPath $assetsDir -Filter *.png) {
    if ($Scope -eq 'Release' -and $png.Name -like 'hobilar-*') { continue }   # REL-01: one unit per release
    $fileSet["Assets\$($png.Name)"] = $png.FullName
}
foreach ($f in 'atlas.json', 'atlas.png', 'atlas_m.png') { $fileSet["RangerAtlas\$f"] = Join-Path $AtlasDirectory $f }
if ($HobilarVariantDirectory -and -not $HobilarAtlasDirectory) {
    throw 'HobilarVariantDirectory requires HobilarAtlasDirectory (variants must match the base atlas).'
}
if ($HobilarAtlasDirectory) {
    $hobilarUiFiles = @(
        'hobilar-barracks-neutral.png', 'hobilar-barracks-mask.png',
        'hobilar-barracks-hover-neutral.png', 'hobilar-barracks-hover-mask.png',
        'hobilar-editor-neutral.png', 'hobilar-editor-mask.png',
        'hobilar-detail-neutral.png', 'hobilar-detail-mask.png',
        'hobilar-troop-normal-neutral.png', 'hobilar-troop-normal-mask.png',
        'hobilar-troop-hover-neutral.png', 'hobilar-troop-hover-mask.png'
    )
    foreach ($f in $hobilarUiFiles) {
        if (-not (Test-Path -LiteralPath (Join-Path $assetsDir $f) -PathType Leaf)) {
            throw "Hobilar atlas install requires complete owner-aware UI art: $f"
        }
    }
    $hobilarValidationPath = Join-Path $HobilarAtlasDirectory 'validation.json'
    if (-not (Test-Path -LiteralPath $hobilarValidationPath -PathType Leaf)) {
        throw "Hobilar atlas requires packer validation.json: $hobilarValidationPath"
    }
    $hobilarValidation = Get-Content -LiteralPath $hobilarValidationPath -Raw | ConvertFrom-Json
    # A pack is either the plain 944-source mapping, or (UNIT-05j v5) the split-attack pack in
    # which the odd attack block 1296-1439 has its own 144 overhand sources: 944 + 144 = 1,088,
    # proven by scripts/validate-hobilar-rebake-pack.py (status pass, every alias and source).
    $hobilarFull = $hobilarValidation.fullTargetValidation
    $hobilarPlain = ($hobilarValidation.splitAttackVariants -ne $true -and
        $hobilarFull.uniqueRendersChecked -eq 944)
    $hobilarSplit = ($hobilarValidation.splitAttackVariants -eq $true -and
        $hobilarValidation.uniqueSources -eq 1088 -and
        $hobilarFull.splitAttackVariants -eq $true -and
        $hobilarFull.status -eq 'pass' -and
        @($hobilarFull.errors).Count -eq 0 -and
        $hobilarFull.uniqueRendersChecked -eq 1088)
    if ($hobilarValidation.schema -ne 'hobilar-knight-atlas-pack-v1' -or
        $hobilarValidation.nativeFrames -ne 2080 -or
        $hobilarValidation.uniqueDirectRenders -ne 944 -or
        -not ($hobilarPlain -or $hobilarSplit) -or
        $hobilarFull.nativeAliasesChecked -ne 2080) {
        throw 'Hobilar atlas is not a fully validated 2,080-slot Knight pack.'
    }
    $hobilarAtlasPath = Join-Path $HobilarAtlasDirectory 'atlas.json'
    $hobilarAtlas = Get-Content -LiteralPath $hobilarAtlasPath -Raw | ConvertFrom-Json
    $hobilarNames = @($hobilarAtlas.frames | ForEach-Object { $_.name })
    if ($hobilarNames.Count -ne 2080 -or
        @($hobilarNames | Where-Object { $_ -notmatch '^body_knight-\d+x?$' }).Count -ne 0 -or
        @($hobilarNames | Select-Object -Unique).Count -ne 2080) {
        throw 'Hobilar atlas must carry 2,080 unique native body_knight frame names.'
    }
    foreach ($f in 'atlas.json', 'atlas.png', 'atlas_m.png') {
        $candidateFile = Join-Path $HobilarAtlasDirectory $f
        if (-not (Test-Path -LiteralPath $candidateFile -PathType Leaf)) {
            throw "Hobilar atlas file missing: $candidateFile"
        }
    }
    if ((Get-Sha $hobilarAtlasPath) -ne $hobilarValidation.atlasJsonSha256 -or
        (Get-Sha (Join-Path $HobilarAtlasDirectory 'atlas.png')) -ne $hobilarValidation.atlasSha256 -or
        (Get-Sha (Join-Path $HobilarAtlasDirectory 'atlas_m.png')) -ne $hobilarValidation.maskSha256) {
        throw 'Hobilar atlas files differ from the validated packer output.'
    }
    foreach ($f in 'atlas.json', 'atlas.png', 'atlas_m.png') {
        $fileSet["HobilarAtlas\$f"] = Join-Path $HobilarAtlasDirectory $f
    }
    # UNIT-05m/p. Optional coat/pennant variants under HobilarAtlas\variants\ (loaded lazily by
    # PrivateSpriteRuntime; absent = every Hobilar uses the base atlas). Only a shared-geometry pack
    # from pack-hobilar-variant-atlases.py that validate-hobilar-variant-pack.py passed, whose frame
    # names and sourceKeys equal the base atlas being installed, is accepted.
    if ($HobilarVariantDirectory) {
        $variantValidationPath = Join-Path $HobilarVariantDirectory 'validation.json'
        if (-not (Test-Path -LiteralPath $variantValidationPath -PathType Leaf)) {
            throw "Hobilar variants require validation.json: $variantValidationPath"
        }
        $variantValidation = Get-Content -LiteralPath $variantValidationPath -Raw | ConvertFrom-Json
        $variantFull = $variantValidation.fullVariantValidation
        if ($variantValidation.schema -ne 'hobilar-variant-atlas-pack-v1' -or $variantValidation.frames -ne 2080 -or
            $variantFull.status -ne 'pass' -or $variantFull.errorCount -ne 0 -or $variantFull.framesChecked -ne 2080) {
            throw 'Hobilar variant pack is not a fully validated 2,080-frame shared-geometry pack.'
        }
        $variantAtlas = Get-Content -LiteralPath (Join-Path $HobilarVariantDirectory 'atlas.json') -Raw | ConvertFrom-Json
        $baseKeys = @{}
        foreach ($frame in $hobilarAtlas.frames) { $baseKeys[$frame.name] = $frame.sourceKey }
        if (@($variantAtlas.frames).Count -ne 2080 -or
            @($variantAtlas.frames | Where-Object { $baseKeys[$_.name] -ne $_.sourceKey }).Count -ne 0) {
            throw 'Hobilar variant frames do not match the base Hobilar atlas being installed.'
        }
        $variantFiles = @('atlas.json', 'mask-pennant.png', 'mask-plain.png') +
            @(foreach ($state in 'pennant', 'plain') { foreach ($coat in 'brown', 'grey', 'white', 'black') { "$coat-$state.png" } })
        foreach ($f in $variantFiles) {
            $candidateFile = Join-Path $HobilarVariantDirectory $f
            $expected = $variantValidation.outputs.$f
            if (-not $expected -or -not (Test-Path -LiteralPath $candidateFile -PathType Leaf) -or
                (Get-Sha $candidateFile) -ne $expected) {
                throw "Hobilar variant file missing or differs from the validated pack: $f"
            }
            $fileSet["HobilarAtlas\variants\$f"] = $candidateFile
        }
    }
    # UNIT-05d. A Hobilar install also carries its SH2 light-cavalry voice container. Same
    # ASSET-01 form as the Ranger's: one keystream container, never a loose clip, and its hash
    # lands in installed.json with every other file. Build it with
    # scripts/extract-hobilar-audio.py then scripts/build-voice-pack.py (see HOBILAR_STATUS.md).
    if (-not $HobilarAudioDirectory) { $HobilarAudioDirectory = Join-Path $root 'output\hobilar-audio' }
    $hobilarVoicePack = Join-Path $HobilarAudioDirectory 'HobilarVoices.dat'
    $hobilarVoiceReportPath = Join-Path $HobilarAudioDirectory 'HobilarVoices.json'
    if (!(Test-Path -LiteralPath $hobilarVoicePack -PathType Leaf) -or !(Test-Path -LiteralPath $hobilarVoiceReportPath -PathType Leaf)) {
        throw "Missing $hobilarVoicePack or its report. Build: py -3.13 scripts/extract-hobilar-audio.py; py -3.13 scripts/build-voice-pack.py --input output/hobilar-audio --glob 'Cavalry_*.wav' --expect 52 --out output/hobilar-audio/HobilarVoices.dat"
    }
    $hobilarVoiceReport = Get-Content -LiteralPath $hobilarVoiceReportPath -Raw | ConvertFrom-Json
    if ($hobilarVoiceReport.clips -ne 52 -or @($hobilarVoiceReport.entries | Where-Object { $_.name -notmatch '^Cavalry_[A-Za-z_]+[0-9]*\.wav$' }).Count) {
        throw "HobilarVoices.dat must hold the 52 Cavalry_*.wav clips; report says $($hobilarVoiceReport.clips)."
    }
    if ((Get-Sha $hobilarVoicePack) -ne $hobilarVoiceReport.containerSHA256) { throw 'HobilarVoices.dat does not match its manifest hash.' }
    $fileSet['HobilarAudio\HobilarVoices.dat'] = $hobilarVoicePack
}
$fileSet['RangerAudio\manifest.json'] = Join-Path $AudioDirectory 'manifest.json'
# ASSET-01. Install the packed container, never the loose .wav files. Those are byte-identical
# copies of Firefly's originals; the container holds raw samples under a keystream and the runtime
# decodes one clip in memory when it plays, so no playable audio file reaches the game folder.
# Loose clips remain the runtime's fallback, so an OLD install keeps working - but a new install
# must not create one, and the installer refuses to fall back silently.
$voicePack = Join-Path $AudioDirectory 'RangerVoices.dat'
if (!(Test-Path -LiteralPath $voicePack)) {
    throw "Missing $voicePack. Build it with: py -3.13 scripts/build-voice-pack.py"
}
$voiceReport = Get-Content -LiteralPath (Join-Path $AudioDirectory 'RangerVoices.json') -Raw | ConvertFrom-Json
if ($voiceReport.clips -ne 65) { throw "Voice container holds $($voiceReport.clips) clips, expected 65." }
if ((Get-Sha $voicePack) -ne $voiceReport.containerSHA256) { throw 'RangerVoices.dat does not match its manifest hash.' }
$fileSet['RangerAudio\RangerVoices.dat'] = $voicePack
foreach ($kv in $fileSet.GetEnumerator()) { if (!(Test-Path -LiteralPath $kv.Value)) { throw "Missing install input: $($kv.Key) <- $($kv.Value)" } }

# Diff against what is installed.
$plan = foreach ($kv in $fileSet.GetEnumerator()) {
    $target = Join-Path $destination $kv.Key
    $srcSha = Get-Sha $kv.Value
    $dstSha = if (Test-Path -LiteralPath $target) { Get-Sha $target } else { $null }
    [pscustomobject]@{ relativePath = $kv.Key; source = $kv.Value; sha256 = $srcSha; installedSha256 = $dstSha
        state = if (-not $dstSha) { 'new' } elseif ($dstSha -ne $srcSha) { 'changed' } else { 'unchanged' } }
}
$extras = @()
if (Test-Path -LiteralPath $destination) {
    $extras = Get-ChildItem -LiteralPath $destination -Recurse -File | ForEach-Object { $_.FullName.Substring($destination.Length + 1) } |
        Where-Object { -not $fileSet.Contains($_) -and $_ -notmatch '^Diagnostics\\' }
}
Write-Output ("Version {0} -> replaces installed {1}. {2} new, {3} changed, {4} unchanged. Extras left alone: {5}" -f $version, ($installedVersion ?? 'none'),
    @($plan | Where-Object state -eq 'new').Count, @($plan | Where-Object state -eq 'changed').Count, @($plan | Where-Object state -eq 'unchanged').Count, ($extras -join ', '))
$plan | Where-Object state -ne 'unchanged' | ForEach-Object { Write-Output ("  {0,-8} {1}" -f $_.state, $_.relativePath) }
if ($DryRun) { Write-Output 'DryRun: nothing copied.'; exit 0 }

# ---------------------------------------------------------------- backup, copy, verify
Assert-GameClosed 'after build'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$backupDir = Join-Path $root ('output\backups\' + ($installedVersion ?? 'none') + '-' + $stamp)
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
$backedUp = foreach ($p in ($plan | Where-Object state -eq 'changed')) {
    $copy = Join-Path $backupDir $p.relativePath
    New-Item -ItemType Directory -Path (Split-Path $copy -Parent) -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $destination $p.relativePath) -Destination $copy
    if ((Get-Sha $copy) -ne $p.installedSha256) { throw "Backup verification failed: $($p.relativePath)" }
    [pscustomobject]@{ relativePath = $p.relativePath; sha256 = $p.installedSha256 }
}
Write-Json (Join-Path $backupDir 'backup.json') ([pscustomobject]@{
    version = $installedVersion; replacedByVersion = $version; takenAt = (Get-Date).ToString('s'); scope = $Scope
    files = @($backedUp); newFiles = @($plan | Where-Object state -eq 'new' | ForEach-Object relativePath) })
Invoke-InstallFileCopy $plan $destination $backupDir $backedUp

# ---------------------------------------------------------------- manifest + history
$manifest = [pscustomobject]@{
    version = $version; previousVersion = $installedVersion; installedAt = (Get-Date).ToString('s'); change = $Change; scope = $Scope
    buildWarnings = $warningCount; backup = $backupDir
    files = @($plan | ForEach-Object { [pscustomobject]@{ relativePath = $_.relativePath; sha256 = $_.sha256; state = $_.state } })
    extrasLeftInPlace = @($extras)
}
Write-Json (Join-Path $root 'installed.json') $manifest
$historyDir = Join-Path $root 'output'; New-Item -ItemType Directory -Path $historyDir -Force | Out-Null
Add-Content -LiteralPath (Join-Path $historyDir 'install-history.jsonl') -Value (([pscustomobject]@{
    version = $version; previousVersion = $installedVersion; installedAt = $manifest.installedAt; change = $Change; backup = $backupDir
    dll = ($plan | Where-Object relativePath -eq 'RangerPrototype.dll').sha256 }) | ConvertTo-Json -Compress) -Encoding utf8
Write-Output "Installed $version ($Change). Backup: $backupDir. Manifest: installed.json. No application was launched."
Write-Output 'Next: scripts/test-headless.ps1 -Recruitment (GUI/runtime) or -Editor (editor), then hand to the user for visible QA.'
