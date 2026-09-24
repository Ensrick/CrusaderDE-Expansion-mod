<#
.SYNOPSIS
  REL-01 IL audit for the public (RangerBuildScope=Release) build of RangerPrototype.dll.

.DESCRIPTION
  Reads the compiled DLL with Mono.Cecil (from the NuGet cache, the same copy scripts/install.ps1
  uses) and throws unless the build is the Ranger alone with no test or diagnostic machinery:

  1. AI addon: no RangerAiAddon type (AI-02 has not landed) and Plugin.Initialize does not call
     RangerModdedUnitSettings::Initialize (the MVP-05 Tweaker bridge stays inert, as in GuiOnly).
  2. Test stages: no type whose name starts with "Headless" (every headless fixture/audit), and no
     string literal that is a headless command-line switch (-ranger-*-test, -hobilar-*, ...).
  3. Diagnostics: RangerVoiceDiagnostics is the RANGER_RELEASE no-op - none of its methods calls,
     allocates or logs anything.
  4. Unreleased units: every type whose name contains "Hobilar" must be on the dormant allow-list
     below (shared data/UI types that VariantIdentities, PrivateSpriteRuntime, VariantSelectionBar
     and RangerHudAdapter compile against); the Hobilar runtime services are named explicitly as
     forbidden too. The Plugin type - the only place anything is wired - must not reference any
     Hobilar type or member, must not load any Hobilar string ("Hobilar" config section,
     HobilarAtlas, HobilarAudio, hobilar-*.png, the sh2:hobilar variant key), and must not reference
     VariantSelectedUnitDetailPortrait. So no Hobilar variant is registered, no Hobilar recruitment,
     card, editor entry, atlas, voice or balance runtime is constructed.

  The allow-list is deliberately explicit: a new Hobilar-named type fails the audit until someone
  decides whether it belongs in the public build.

.EXAMPLE
  .\scripts\audit-release-dll.ps1 -Dll output\release\build\RangerPrototype.dll -ExpectedVersion 0.8.51
#>
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Dll, [string]$ExpectedVersion)
$ErrorActionPreference = 'Stop'

$cecil = Get-ChildItem -Path (Join-Path $env:USERPROFILE '.nuget\packages\mono.cecil') -Recurse -Filter Mono.Cecil.dll -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -match '\\lib\\net40\\' } | Sort-Object FullName -Descending | Select-Object -First 1
if (-not $cecil) { throw 'Mono.Cecil (net40) not found in the NuGet cache; the Release IL audit cannot run.' }
Add-Type -LiteralPath $cecil.FullName

# Dormant shared types that may exist in the public DLL. Plugin never constructs or wires any of them
# in the Release scope (rule 4 checks that); they remain because shared Ranger code compiles against them.
$dormantHobilarTypes = @(
    'RangerPrototype.HobilarAppearance', 'RangerPrototype.HobilarAppearancePolicy', 'RangerPrototype.HobilarCoat',
    'RangerPrototype.HobilarCycleState',                       # VariantIdentities save format (byte-compatible with dev saves)
    'RangerPrototype.VariantIdentities/HobilarAppearanceStep',
    'RangerPrototype.HobilarSpriteSelection', 'RangerPrototype.HobilarAppearanceLookup',
    'RangerPrototype.PrivateSpriteRuntime/HobilarAtlas', 'RangerPrototype.PrivateSpriteRuntime/HobilarVariantAtlases',
    'RangerPrototype.HobilarUiRoute', 'RangerPrototype.HobilarUiPolicy', 'RangerPrototype.HobilarHoverEquipment',
    'RangerPrototype.HobilarNoesisTeamIcons', 'RangerPrototype.HobilarNoesisTeamPair',
    'RangerPrototype.HobilarRgbaSurface', 'RangerPrototype.HobilarTeamIconComposer', 'RangerPrototype.HobilarTeamIconPalette',
    'RangerPrototype.HobilarTeamIconRefresh', 'RangerPrototype.HobilarTeamIconOwnerPolicy'
)
$forbiddenTypes = @(
    'RangerPrototype.RangerAiAddon',
    'RangerPrototype.NativeHobilarRecruitment', 'RangerPrototype.HobilarRecruitmentContract', 'RangerPrototype.HobilarRecruitmentReceipt',
    'RangerPrototype.HobilarCombatRuntime', 'RangerPrototype.HobilarCombatSettings', 'RangerPrototype.HobilarSpeedRuntime',
    'RangerPrototype.HobilarAppearanceConfig', 'RangerPrototype.HobilarStableLinkGuard', 'RangerPrototype.HobilarHorseAuditLogic',
    'RangerPrototype.StableHorseObservation', 'RangerPrototype.HorseSlotObservation',
    'RangerPrototype.VariantSelectedUnitDetailPortrait'
)

function Get-AllTypes($types) { foreach ($t in $types) { $t; if ($t.HasNestedTypes) { Get-AllTypes $t.NestedTypes } } }

$failures = [System.Collections.Generic.List[string]]::new()
$assembly = [Mono.Cecil.AssemblyDefinition]::ReadAssembly((Resolve-Path -LiteralPath $Dll).Path)
try {
    $module = $assembly.MainModule
    $all = @(Get-AllTypes $module.Types)
    $names = @($all | ForEach-Object FullName)

    # 1 + 4 (explicit list)
    foreach ($f in $forbiddenTypes) { if ($names -contains $f) { $failures.Add("forbidden type present: $f") } }
    # 2
    foreach ($t in $all | Where-Object { $_.Name -like 'Headless*' }) { $failures.Add("headless test type present: $($t.FullName)") }
    # 4 (allow-list)
    foreach ($t in $all | Where-Object { $_.Name -match 'Hobilar' -and $dormantHobilarTypes -notcontains $_.FullName }) {
        $failures.Add("Hobilar type not on the dormant allow-list: $($t.FullName)")
    }

    $plugin = $all | Where-Object FullName -eq 'RangerPrototype.Plugin'
    if (-not $plugin) { throw 'RangerPrototype.Plugin not found; not a RangerPrototype build.' }
    if ($ExpectedVersion) {
        $attr = $plugin.CustomAttributes | Where-Object { $_.AttributeType.Name -eq 'BepInPlugin' }
        $attrVersion = [string]$attr.ConstructorArguments[2].Value
        if ($attrVersion -ne $ExpectedVersion) { $failures.Add("BepInPlugin version '$attrVersion' != expected '$ExpectedVersion' (stale build?)") }
    }
    $initialize = $plugin.Methods | Where-Object Name -eq 'Initialize'
    if ($initialize.Body.Instructions | Where-Object { $_.Operand -and $_.Operand.ToString() -match 'RangerModdedUnitSettings::Initialize' }) {
        $failures.Add('Plugin.Initialize calls RangerModdedUnitSettings::Initialize (MVP-05 bridge must stay inert).')
    }

    $switchPattern = '^-(ranger|hobilar)-[a-z-]+$'
    foreach ($t in $all) {
        foreach ($m in $t.Methods | Where-Object HasBody) {
            foreach ($i in $m.Body.Instructions) {
                if ($i.OpCode.Code -eq [Mono.Cecil.Cil.Code]::Ldstr -and [string]$i.Operand -match $switchPattern) {
                    $failures.Add("headless command-line switch literal '$($i.Operand)' in $($t.FullName)::$($m.Name)")
                }
            }
        }
    }

    # 3
    $diag = $all | Where-Object FullName -eq 'RangerPrototype.RangerVoiceDiagnostics'
    if ($diag) {
        foreach ($m in $diag.Methods | Where-Object HasBody) {
            foreach ($i in $m.Body.Instructions) {
                $code = $i.OpCode.Code
                if ($code -in [Mono.Cecil.Cil.Code]::Call, [Mono.Cecil.Cil.Code]::Callvirt, [Mono.Cecil.Cil.Code]::Newobj, [Mono.Cecil.Cil.Code]::Newarr) {
                    $isBaseCtor = $m.IsConstructor -and $code -eq [Mono.Cecil.Cil.Code]::Call -and $i.Operand.ToString() -eq 'System.Void System.Object::.ctor()'
                    if (-not $isBaseCtor) { $failures.Add("RangerVoiceDiagnostics::$($m.Name) is not a no-op ($($i.OpCode) $($i.Operand))") }
                }
            }
        }
        if (@($diag.Fields).Count -gt 0) { $failures.Add('RangerVoiceDiagnostics has fields; the Release no-op must not record anything.') }
    }

    # 4 (Plugin wires nothing Hobilar)
    foreach ($ptype in @($plugin) + @(Get-AllTypes $plugin.NestedTypes)) {
        foreach ($field in $ptype.Fields) {
            if ($field.FieldType.FullName -match 'Hobilar|Headless|VariantSelectedUnitDetailPortrait') { $failures.Add("Plugin field $($field.Name) : $($field.FieldType.FullName)") }
        }
        foreach ($m in $ptype.Methods | Where-Object HasBody) {
            if ($m.Name -match 'Hobilar') { $failures.Add("Plugin method present: $($ptype.Name)::$($m.Name)") }
            foreach ($i in $m.Body.Instructions) {
                if ($null -eq $i.Operand) { continue }
                $operand = if ($i.Operand -is [string]) { $i.Operand } else { $i.Operand.ToString() }
                if ($i.Operand -is [string]) {
                    if ($operand -match '(?i)hobilar') { $failures.Add("Plugin string literal '$operand' in $($ptype.Name)::$($m.Name)") }
                }
                elseif ($i.OpCode.Code -eq [Mono.Cecil.Cil.Code]::Newobj -and $operand -match '^System\.Void RangerPrototype\.RangerHudAdapter::\.ctor\(' -and
                    $operand -match 'RangerPrototype\.HobilarUiRoute\)$') {
                    # The HUD's optional last parameter is the Hobilar route; the Release Plugin must pass null.
                    if ($i.Previous.OpCode.Code -ne [Mono.Cecil.Cil.Code]::Ldnull) {
                        $failures.Add("Plugin passes a non-null HobilarUiRoute to RangerHudAdapter in $($ptype.Name)::$($m.Name)")
                    }
                }
                elseif ($operand -match 'Hobilar|Headless|VariantSelectedUnitDetailPortrait|RangerAiAddon') {
                    $failures.Add("Plugin references $operand in $($ptype.Name)::$($m.Name)")
                }
            }
        }
    }

    $hobilarDormant = @($all | Where-Object { $_.Name -match 'Hobilar' }).Count
    $summary = "Release IL audit: $(@($all).Count) types; 0 Headless, 0 AI addon, diagnostics no-op, $hobilarDormant dormant Hobilar data/UI types (allow-listed, unwired by Plugin)."
}
finally { $assembly.Dispose() }

if ($failures.Count -gt 0) {
    throw ("Release IL audit FAILED ($($failures.Count)):`n  " + (($failures | Select-Object -Unique) -join "`n  "))
}
Write-Output $summary
