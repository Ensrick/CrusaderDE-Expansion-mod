<#
.SYNOPSIS
  Render, finish, pack and validate a balanced Ranger atlas candidate.
.DESCRIPTION
  Writes only under output/candidates/<CandidateName>. Never overwrites the
  approved output/ranger-atlas-balanced atlas and never installs anything.
  Blender runs hidden, in background mode, with two threads and BelowNormal
  priority. The ignored local donor-derived inputs listed below are required.
.EXAMPLE
  .\scripts\render-balanced.ps1 -CandidateName ranger-lighting-01 -DryRun
  .\scripts\render-balanced.ps1 -CandidateName ranger-lighting-01
  .\scripts\render-balanced.ps1 -CandidateName ranger-lighting-01 -Resume
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[a-z0-9][a-z0-9-]{1,40}$')]
    [string]$CandidateName,
    [switch]$Resume,
    [switch]$DryRun,
    # ART-01: longer limbs, lighter wood, a real string and limb bend solved per frame while
    # drawing. Off by default so this wrapper still reproduces the approved look exactly.
    [switch]$BowFlex,
    [double]$BowLimbLength = 1.30,
    [double]$BowLimbCross = 1.22,
    # ART-14: bow readability. Defaults reproduce the approved bow; see ranger_bow_flex.install.
    [double]$BowBraceFactor = 0,
    [double]$BowGripCross = 1.0,
    [double]$BowDrawGain = 1.0,
    [double]$BowDrawAxisMax = 0,
    [double]$BowMaxDraw = 0,
    [double]$BowWoodGain = 1.0,
    [double]$BowDepthRatio = 1.0,
    # ART-16: seat the sheathed sword on the scabbard tube (guard at the mouth).
    [switch]$SwordSeat,
    # ART-15: light rig. balanced-v6 is the approved rig; native-v7 moves key/fill to the light
    # measured in native DE sprites (LIGHTING.md). Locations are 'x,y,z' in Blender units.
    [ValidateSet('balanced-v6', 'native-v7')]
    [string]$Lighting = 'balanced-v6',
    [string]$KeyLocation, [string]$FillLocation,
    [double]$KeyEnergy = 0, [double]$FillEnergy = -1, [double]$Ambient = -1,
    # ART-13: larger/brighter back quiver, brighter sheathed hilt and scabbard.
    [switch]$GearReadable,
    # ART-01d: thicken and lighten the drawn arrow, the sword treatment applied to the shaft.
    [switch]$ArrowReadable,
    [double]$ArrowShaftCross = 2.00,
    [double]$ArrowFletchCross = 1.55,
    # Default 2 keeps the machine usable while the author is working. Raise only when the
    # machine is idle; BelowNormal priority still yields to foreground work either way.
    [ValidateRange(1, 4)]
    [int]$Threads = 2,
    # ART-02: enlarge the hip scabbard. Off by default.
    # ART-07 raises the defaults, because a scabbard has to be longer than the blade it holds:
    # the donor scabbard measures 107.5 against a 117.5 blade.
    [switch]$Sheath,
    [double]$SheathLength = 1.20,
    [double]$SheathCross = 1.22,
    # ART-07: outside melee, put the sword IN the scabbard instead of hiding it.
    [switch]$SwordSheathed,
    # ART-06: override the render plan, e.g. output/idle-loop-plan.json for the idle loop fix.
    [string]$ExtraPlan
)
$ErrorActionPreference = 'Stop'
# HOBILAR_ART_COORDINATION.md: never render while the author's game is running.
if (Get-Process | Where-Object { $_.ProcessName -like 'Stronghold Crusader*' -or $_.ProcessName -eq 'blender' }) {
    throw 'Stronghold Crusader or another Blender is running; do not render now. Try again after it closes.'
}
$inv = [System.Globalization.CultureInfo]::InvariantCulture
$root = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $root
$pythonLauncher = 'py'
$blenderPath = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$candidateRelative = 'output/candidates/' + $CandidateName
$candidateAbsolute = Join-Path $root $candidateRelative
$raw = $candidateRelative + '/raw'
$frames = $candidateRelative + '/frames'
$atlas = $candidateRelative + '/atlas'
$runDirectory = Join-Path $candidateAbsolute 'logs'
$mapping = 'output/color-detail-review/ranger-smooth-visual-mapping.json'
$extraPlan = if ($ExtraPlan) { $ExtraPlan } else { 'output/stab-recovery-review/recovery-visual-plan.json' }
$geometry = 'output/ranger-final-raw/frames.json'
# ART-10. Was ranger-neutral-cloth-512-shoulder20-cool.png, whose team region measured
# (204.80, 204.70, 211.29) and cool - tinting to Value 58.1% against the native Archer's 41.4%,
# which reads as salmon rather than red. This one is that texture with the measured correction
# applied (linear x0.5043/0.5038/0.4670, so blue comes down further and the cool bias goes) and
# its team alpha driven to 0 so maskR reaches 1.0 instead of ceilinging at 0.875.
# See scripts/deepen-cloth-texture.py for the measurements and the assertions.
$cloth = 'output/team-color-audit/proposals/ranger-cloth-512-archer-matched.png'
$inputs = @(
    $blenderPath, 'output/ranger-sword-actions.blend',
    'output/ranger-death-expanded-frames/frames.json', $mapping, $extraPlan,
    $geometry, $cloth, 'output/sword-readability-audit/crusader_swordsman-ultrahigh.colour.dds'
)
foreach ($inputPath in $inputs) {
    if (!(Test-Path -LiteralPath $inputPath)) { throw "Missing local render input: $inputPath" }
}
& py -3.13 --version
if ($LASTEXITCODE -ne 0) { throw 'Python 3.13 is unavailable via py -3.13.' }
if ($Resume) {
    if (!(Test-Path -LiteralPath $candidateAbsolute)) { throw "Cannot resume missing candidate: $candidateAbsolute" }
} elseif (Test-Path -LiteralPath $candidateAbsolute) {
    throw "Candidate already exists; choose another name or pass -Resume: $candidateAbsolute"
}
$renderArgs = @('--background','--factory-startup','--threads',"$Threads",'--python','render_ranger_refinement.py','--',
    '--output',$raw,'--mapping',$mapping,'--extra-plan',$extraPlan,
    '--reuse-geometry',$geometry,'--render-threads',"$Threads",
    '--samples','64','--no-denoise','--pixel-filter','.75','--lighting',$Lighting,
    '--colour-texture',$cloth,'--sword-profile','readable-v3')
if ($BowFlex) {
    $renderArgs += @('--bow-flex',
        '--bow-limb-length', $BowLimbLength.ToString([System.Globalization.CultureInfo]::InvariantCulture),
        '--bow-limb-cross', $BowLimbCross.ToString([System.Globalization.CultureInfo]::InvariantCulture),
        '--bow-grip-cross', $BowGripCross.ToString($inv), '--bow-draw-gain', $BowDrawGain.ToString($inv),
        '--bow-wood-gain', $BowWoodGain.ToString($inv), '--bow-depth-ratio', $BowDepthRatio.ToString($inv))
    if ($BowBraceFactor -gt 0) { $renderArgs += @('--bow-brace-factor', $BowBraceFactor.ToString($inv)) }
    if ($BowDrawAxisMax -gt 0) { $renderArgs += @('--bow-draw-axis-max', $BowDrawAxisMax.ToString($inv)) }
    if ($BowMaxDraw -gt 0) { $renderArgs += @('--bow-max-draw', $BowMaxDraw.ToString($inv)) }
}
if ($ArrowReadable) {
    $renderArgs += @('--arrow-readable',
        '--arrow-shaft-cross', $ArrowShaftCross.ToString([System.Globalization.CultureInfo]::InvariantCulture),
        '--arrow-fletch-cross', $ArrowFletchCross.ToString([System.Globalization.CultureInfo]::InvariantCulture))
}
if ($Sheath) {
    $renderArgs += @('--sheath',
        '--sheath-length', $SheathLength.ToString([System.Globalization.CultureInfo]::InvariantCulture),
        '--sheath-cross', $SheathCross.ToString([System.Globalization.CultureInfo]::InvariantCulture))
}
if ($SwordSheathed) {
    if (!$Sheath) { throw 'ART-07: -SwordSheathed needs -Sheath; the donor scabbard is shorter than the blade.' }
    $renderArgs += '--sword-sheathed'
    if ($SwordSeat) { $renderArgs += '--sword-seat' }
}
if ($GearReadable) { $renderArgs += '--gear-readable' }
if ($Lighting -eq 'native-v7') {
    if ($KeyLocation) { $renderArgs += "--key-location=$KeyLocation" }
    if ($FillLocation) { $renderArgs += "--fill-location=$FillLocation" }
    if ($KeyEnergy -gt 0) { $renderArgs += @('--key-energy', $KeyEnergy.ToString($inv)) }
    if ($FillEnergy -ge 0) { $renderArgs += @('--fill-energy', $FillEnergy.ToString($inv)) }
    if ($Ambient -ge 0) { $renderArgs += @('--ambient', $Ambient.ToString($inv)) }
}
if ($Resume) { $renderArgs += '--resume' }
if ($DryRun) {
    Write-Output ("Blender: $blenderPath " + ($renderArgs -join ' '))
    Write-Output ("Finish: py -3.13 finish_ranger_refinement.py --input $raw --output $frames")
    Write-Output ("Pack: py -3.13 pack_ranger_atlas.py --input $frames --output $atlas --mapping $mapping --pixels-per-unit 82")
    Write-Output 'Validation: refinement + colour; no files written or installed.'
    exit 0
}
$running = @(Get-CimInstance Win32_Process -Filter "Name='blender.exe'" | Where-Object {
    $_.CommandLine -match '--background' -and
    $_.CommandLine -match [regex]::Escape($raw)
})
if ($running.Count) { throw "This Ranger candidate render is already running: $raw" }
New-Item -ItemType Directory -Path $runDirectory -Force | Out-Null
$renderProcess = Start-Process -FilePath $blenderPath -ArgumentList $renderArgs `
    -WorkingDirectory $root -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $runDirectory 'render.log') `
    -RedirectStandardError (Join-Path $runDirectory 'render.err') -PassThru
$renderProcess.PriorityClass = 'BelowNormal'
$renderProcess.Id | Set-Content -LiteralPath (Join-Path $runDirectory 'render.pid')
Write-Output "Hidden two-thread BelowNormal candidate render PID $($renderProcess.Id)"
$renderProcess.WaitForExit()
if ($renderProcess.ExitCode -ne 0) { throw "Candidate render failed; inspect $runDirectory" }
& py -3.13 finish_ranger_refinement.py --input $raw --output $frames
if ($LASTEXITCODE -ne 0) { throw 'Balanced finisher failed' }
& py -3.13 pack_ranger_atlas.py --input $frames --output $atlas --mapping $mapping --pixels-per-unit 82
if ($LASTEXITCODE -ne 0) { throw 'Balanced packer failed' }
& py -3.13 validate_ranger_refinement.py --input $frames --atlas $atlas --mapping $mapping
if ($LASTEXITCODE -ne 0) { throw 'Balanced atlas validation failed' }
$colourArgs = @('validate_ranger_colour.py','--input',$raw,'--finished',$frames,'--atlas',$atlas,'--allow-blade-refinement')
# Each allowance is an audited change with its own assertions, not a bypass. See the flag help.
if ($BowFlex -or $Sheath -or $ArrowReadable -or $SwordSheathed) { $colourArgs += '--allow-bow-and-sheath' }
if ($ExtraPlan -like '*idle-loop-plan*' -or $ExtraPlan -like '*draw-pacing-plan*') { $colourArgs += '--allow-idle-retiming' }
if ($GearReadable -or $BowDrawGain -ne 1.0) { $colourArgs += '--allow-bow-readability' }
$colourArgs += '--allow-canvas-growth'
& py -3.13 @colourArgs
if ($LASTEXITCODE -ne 0) { throw 'Balanced color/geometry validation failed' }
Write-Output "Balanced atlas candidate rendered and validated at $atlas; nothing installed."
