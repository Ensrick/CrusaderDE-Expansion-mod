param(
    [Parameter(Mandatory = $true)]
    [string]$Plan,
    [string]$OutputDirectory = '',
    [string]$Only = '',
    [int]$Direction = 1,
    [switch]$PhaseReview,
    [switch]$NoFlagRotation
)

$ErrorActionPreference = 'Stop'
$repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$planPath = (Resolve-Path -LiteralPath $Plan).Path
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
if (-not $OutputDirectory) {
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $OutputDirectory = Join-Path $repository "output\sh2-hobilar\batch-sample-$stamp"
}
$absoluteOutput = [System.IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $absoluteOutput) { throw "Sample output already exists: $absoluteOutput" }
New-Item -ItemType Directory -Path $absoluteOutput -Force | Out-Null
$arguments = @(
    '--background', '--factory-startup', '--threads', '2',
    '--python', 'scripts\render-hobilar-batch-sample.py', '--',
    '--plan', $planPath, '--out', $absoluteOutput
)
if ($Only) { $arguments += @('--only', $Only) }
$arguments += @('--direction', "$Direction")
if ($PhaseReview) { $arguments += '--phase-review' }
if ($NoFlagRotation) { $arguments += '--no-flag-rotation' }
$process = Start-Process -FilePath $blender -ArgumentList $arguments `
    -WorkingDirectory $repository -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $absoluteOutput 'blender.log') `
    -RedirectStandardError (Join-Path $absoluteOutput 'blender.err')
$process.PriorityClass = 'BelowNormal'
$process.WaitForExit()
if (-not (Test-Path -LiteralPath (Join-Path $absoluteOutput 'sample-manifest.json') -PathType Leaf)) {
    throw "Hobilar sample did not complete; inspect blender.err: $absoluteOutput"
}
py -3.13 (Join-Path $repository 'scripts\compose-hobilar-batch-sample.py') $absoluteOutput
if ($LASTEXITCODE -ne 0) { throw "Could not compose Hobilar sample sheet: $absoluteOutput" }
Write-Output $absoluteOutput
