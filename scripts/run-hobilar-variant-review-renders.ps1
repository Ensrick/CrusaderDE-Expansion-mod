param([int]$MinFreeGB = 8)
# UNIT-05m/p review renders: the 8 variants at 4 facings (d00/d02/d04/d06) for idle (phase 0),
# walk (phase 0) and attack A at its thrust peak (phase 7/17), with the exact v5 bake parameters and
# 64 samples, own masks. Proof-mode dirs rebake-v5-variantreview-<variant>; resumable.
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $repo
$common = @('--mode', 'proof', '--samples', '64', '--lighting', 'scripts\hobilar-lighting-native-v7c.json',
    '--pennant-style', 'cloth', '--pennant-albedo', '0.72', '--shield', 'native', '--shield-offset', '2.0')
$dirs = 'd00', 'd02', 'd04', 'd06'
$steps = @(
    @{ Name = 'idle'; Args = @('--action', 'lc_idle_1'); Keys = ($dirs | ForEach-Object { "lc_idle_1_${_}_q000-001" }) },
    @{ Name = 'walk'; Args = @('--action', 'lc_walk'); Keys = ($dirs | ForEach-Object { "lc_walk_${_}_q000-001" }) },
    @{ Name = 'attack'; Args = @('--action', 'lc_stationary_attack', '--attack-mode', 'procedural', '--attack-variant', 'A');
       Keys = ($dirs | ForEach-Object { "lc_stationary_attack_${_}_q007-017" }) }
)
foreach ($variant in 'brown-pennant', 'grey-pennant', 'white-pennant', 'black-pennant',
                     'brown-plain', 'grey-plain', 'white-plain', 'black-plain') {
    $out = "output\sh2-hobilar\rebake-v5-variantreview-$variant"
    foreach ($step in $steps) {
        $final = Join-Path $out "manifest-review-$($step.Name).json"
        if (Test-Path -LiteralPath $final) { continue }
        $free = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB
        if ($free -lt $MinFreeGB) { throw ("Only {0:N1} GB free RAM; deferring." -f $free) }
        $stepArgs = @('--out', $out, '--variant', $variant, '--keys', ($step.Keys -join ',')) + $step.Args + $common
        & (Join-Path $PSScriptRoot 'run-hobilar-blender.ps1') -Script 'scripts\render-hobilar-rebake-variant.py' `
            -LogName "rebake-v5-variantreview-$variant-$($step.Name)" -ScriptArgs $stepArgs -WaitMinutes 5 | Out-Null
        Move-Item -LiteralPath (Join-Path $out "manifest-$($step.Args[1]).json") -Destination $final
    }
    Write-Output ("{0:HH:mm:ss} review renders done: {1}" -f (Get-Date), $variant)
}
