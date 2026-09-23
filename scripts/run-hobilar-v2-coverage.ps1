param(
    [Parameter(Mandatory = $true)][string]$Out,
    [double]$MotionGravityBlend = 0.65,
    [double]$MotionMinTipZ = 45,
    [double]$DeathMinTipZ = 45,
    [switch]$FullTarget
)

$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) { throw 'Use pwsh 7 for guarded Blender execution.' }
$repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$outPath = [System.IO.Path]::GetFullPath($Out)
if (Test-Path -LiteralPath $outPath) { throw "Coverage output exists: $outPath" }
if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
    throw 'SHCDE is running; defer v2 coverage scan.'
}
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
if ($outPath.Contains('"')) { throw 'Unsupported quote in output path.' }
$arguments = @('--background', '--factory-startup', '--threads', '2', '--python-exit-code', '1',
    '--python', 'scripts\probe-hobilar-v2-action-coverage.py', '--', '--out', ('"' + $outPath + '"'),
    '--motion-gravity-blend', ([string]$MotionGravityBlend), '--motion-min-tip-z', ([string]$MotionMinTipZ),
    '--death-min-tip-z', ([string]$DeathMinTipZ))
if ($FullTarget) { $arguments += '--full-target' }
$worker = Start-Process -FilePath $blender -ArgumentList $arguments -WorkingDirectory $repository `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput "$outPath.log" -RedirectStandardError "$outPath.err"
try {
    $worker.PriorityClass = 'BelowNormal'
    while (-not $worker.WaitForExit(5000)) {
        if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
            Stop-Process -Id $worker.Id -Force -ErrorAction SilentlyContinue
            throw 'SHCDE started; stopped only the hidden v2 coverage worker.'
        }
    }
    $worker.WaitForExit()
    $worker.Refresh()
    if (-not $worker.HasExited -or $null -eq $worker.ExitCode -or $worker.ExitCode -ne 0) {
        throw "V2 coverage worker failed ($($worker.ExitCode)); see $outPath.err"
    }
}
finally { $worker.Dispose() }
if (-not (Test-Path -LiteralPath $outPath -PathType Leaf)) { throw 'Coverage report missing.' }
Write-Output "V2 coverage: $outPath"
