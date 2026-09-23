param(
    [Parameter(Mandatory = $true)][string]$Out,
    [int]$Direction = 6,
    [string]$PhaseIndices = '0,3,6,9,12,15,17',
    [int]$Samples = 16
)

$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) {
    throw 'Use PowerShell 7: pwsh -NoProfile -File scripts\run-hobilar-attack-comparison.ps1 ...'
}
$repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$outPath = [System.IO.Path]::GetFullPath($Out)
if (Test-Path -LiteralPath $outPath) { throw "Comparison output already exists: $outPath" }
if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
    throw 'SHCDE is running; defer the Hobilar attack comparison.'
}
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
& py -3.13 -c 'import PIL'
if ($LASTEXITCODE -ne 0) { throw 'Python 3.13 Pillow is required for the contact sheet.' }

function Quote-Arg([string]$value) {
    if ($value.Contains('"')) { throw 'Unsupported quote in argument.' }
    return '"' + $value + '"'
}

$arguments = @('--background', '--factory-startup', '--threads', '2', '--python-exit-code', '1',
    '--python', 'scripts\render-hobilar-attack-comparison.py', '--',
    '--out', (Quote-Arg $outPath), '--direction', ([string]$Direction),
    '--phase-indices', (Quote-Arg $PhaseIndices), '--samples', ([string]$Samples))
$log = "$outPath.blender.log"
$err = "$outPath.blender.err"
$worker = Start-Process -FilePath $blender -ArgumentList $arguments -WorkingDirectory $repository `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $log -RedirectStandardError $err
try {
    $worker.PriorityClass = 'BelowNormal'
    while (-not $worker.WaitForExit(5000)) {
        if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
            Stop-Process -Id $worker.Id -Force -ErrorAction SilentlyContinue
            throw 'SHCDE started; stopped only the hidden Hobilar comparison worker.'
        }
    }
    $worker.WaitForExit()
    $worker.Refresh()
    if (-not $worker.HasExited -or $null -eq $worker.ExitCode -or $worker.ExitCode -ne 0) {
        throw "Hobilar comparison Blender exit $($worker.ExitCode); see $err"
    }
}
finally { $worker.Dispose() }
$manifest = Join-Path $outPath 'manifest.json'
if (-not (Test-Path -LiteralPath $manifest -PathType Leaf)) {
    throw "Hobilar comparison manifest missing; see $err"
}
Write-Output "Hobilar comparison: $manifest"
