param(
    [string[]]$Variants = @('brown-pennant', 'brown-plain', 'grey-pennant', 'white-pennant', 'black-pennant',
                            'grey-plain', 'white-plain', 'black-plain'),
    [int]$MinFreeGB = 8,
    [int]$WaitMinutesPerStep = 30
)
# UNIT-05m/p full variant bake on the Hobilar v5 pose (rebake-v5-full1 parameters), resumable.
# One hidden Blender at a time via run-hobilar-blender.ps1 (two threads, BelowNormal, refuses while
# SHCDE or another Blender runs). Waits (foreground, bounded) for >= MinFreeGB free RAM, no game and
# no other Blender before each step. Brown pennant/plain render their own masks; the other coats copy
# the brown mask of the same pennant state (coat never changes the team mask; the packer re-checks
# colour alpha == mask alpha and mask equality per key). Nothing is packed or installed here.
$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) { throw 'Use PowerShell 7.' }
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $repo
$game = 'Stronghold Crusader Definitive Edition'
$common = @('--mode', 'full', '--samples', '64', '--lighting', 'scripts\hobilar-lighting-native-v7c.json',
    '--pennant-style', 'cloth', '--pennant-albedo', '0.72', '--shield', 'native', '--shield-offset', '2.0')
$steps = @(
    @{ Name = 'lc_idle_1'; Args = @('--action', 'lc_idle_1') },
    @{ Name = 'lc_walk'; Args = @('--action', 'lc_walk') },
    @{ Name = 'lc_canter'; Args = @('--action', 'lc_canter') },
    @{ Name = 'lc_death'; Args = @('--action', 'lc_death') },
    @{ Name = 'attack-A'; Args = @('--action', 'lc_stationary_attack', '--attack-mode', 'procedural', '--attack-variant', 'A') },
    @{ Name = 'attack-B'; Args = @('--action', 'lc_stationary_attack', '--attack-mode', 'procedural', '--attack-variant', 'B') }
)

function Wait-Clear {
    $deadline = (Get-Date).AddMinutes($WaitMinutesPerStep)
    while ($true) {
        $freeGB = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB
        $busy = (Get-Process -Name $game -ErrorAction SilentlyContinue) -or (Get-Process -Name 'blender' -ErrorAction SilentlyContinue)
        if (-not $busy -and $freeGB -ge $MinFreeGB) { return }
        if ((Get-Date) -gt $deadline) { throw ("Not clear after {0} min (free {1:N1} GB, game/blender busy={2})." -f $WaitMinutesPerStep, $freeGB, [bool]$busy) }
        Start-Sleep -Seconds 20
    }
}

foreach ($variant in $Variants) {
    $out = "output\sh2-hobilar\rebake-v5-variant-$variant"
    $coat, $state = $variant.Split('-')
    $maskFrom = if ($coat -ne 'brown') { "output\sh2-hobilar\rebake-v5-variant-brown-$state\raw" } else { $null }
    foreach ($step in $steps) {
        $final = Join-Path $out "manifest-$($step.Name).json"
        if (Test-Path -LiteralPath $final) { continue }
        Wait-Clear
        $stepArgs = @('--out', $out, '--variant', $variant) + $step.Args + $common
        if ($maskFrom) { $stepArgs += @('--mask-from', $maskFrom) }
        $log = ("rebake-v5-variant-{0}-{1}" -f $variant, $step.Name.ToLower().Replace('_', '-'))
        & (Join-Path $PSScriptRoot 'run-hobilar-blender.ps1') -Script 'scripts\render-hobilar-rebake-variant.py' `
            -LogName $log -ScriptArgs $stepArgs
        $written = Join-Path $out "manifest-$($step.Args[1]).json"
        if ($step.Name -ne $step.Args[1]) { Move-Item -LiteralPath $written -Destination $final }
        if (-not (Test-Path -LiteralPath $final)) { throw "Missing $final after $log" }
        Write-Output ("{0:HH:mm:ss} done {1} {2}" -f (Get-Date), $variant, $step.Name)
    }
}
Write-Output 'VARIANT_BAKE_COMPLETE'
