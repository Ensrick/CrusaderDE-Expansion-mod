param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Selection = 'all',
    [double]$FlagScale = 0.65,
    [double]$FlagAnchorZ = 235,
    [double]$FlagGravityBlend = 0.65,
    [double]$DeathFlagGravityBlend = 0.25,
    [double]$LanceMinTipZ = 45,
    [double]$DeathMinTipZ = 60,
    [double]$AttackMinTipZ = 135,
    [double]$BootScale = 0.85,
    [double]$SmoothFactor = 0.08,
    [int]$Samples = 16
)

$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) {
    throw 'Use PowerShell 7: pwsh -NoProfile -File scripts\run-hobilar-v2-art-proof.ps1 ...'
}
$repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$outPath = [System.IO.Path]::GetFullPath($Out)
if (Test-Path -LiteralPath $outPath) { throw "V2 proof output already exists: $outPath" }
if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
    throw 'SHCDE is running; defer the Hobilar v2 art proof.'
}
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }

function Quote-Arg([string]$value) {
    if ($value.Contains('"')) { throw 'Unsupported quote in argument.' }
    return '"' + $value + '"'
}

$arguments = @('--background', '--factory-startup', '--threads', '2', '--python-exit-code', '1',
    '--python', 'scripts\render-hobilar-v2-art-proof.py', '--',
    '--out', (Quote-Arg $outPath), '--selection', (Quote-Arg $Selection),
    '--flag-scale', ([string]$FlagScale), '--flag-anchor-z', ([string]$FlagAnchorZ),
    '--flag-gravity-blend', ([string]$FlagGravityBlend),
    '--death-flag-gravity-blend', ([string]$DeathFlagGravityBlend),
    '--lance-min-tip-z', ([string]$LanceMinTipZ),
    '--death-min-tip-z', ([string]$DeathMinTipZ),
    '--attack-min-tip-z', ([string]$AttackMinTipZ), '--boot-scale', ([string]$BootScale),
    '--smooth-factor', ([string]$SmoothFactor), '--samples', ([string]$Samples))
$log = "$outPath.blender.log"
$err = "$outPath.blender.err"
$worker = Start-Process -FilePath $blender -ArgumentList $arguments -WorkingDirectory $repository `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $log -RedirectStandardError $err
try {
    $worker.PriorityClass = 'BelowNormal'
    while (-not $worker.WaitForExit(5000)) {
        if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
            Stop-Process -Id $worker.Id -Force -ErrorAction SilentlyContinue
            throw 'SHCDE started; stopped only the hidden Hobilar v2 proof worker.'
        }
    }
    $worker.WaitForExit()
    $worker.Refresh()
    if (-not $worker.HasExited -or $null -eq $worker.ExitCode -or $worker.ExitCode -ne 0) {
        throw "V2 proof Blender exit $($worker.ExitCode); see $err"
    }
}
finally { $worker.Dispose() }
if (-not (Test-Path -LiteralPath (Join-Path $outPath 'manifest.json') -PathType Leaf)) {
    throw "V2 proof manifest missing; see $err"
}
Write-Output "V2 proof: $(Join-Path $outPath 'manifest.json')"
