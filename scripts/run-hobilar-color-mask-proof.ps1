param(
    [Parameter(Mandatory = $true)]
    [string]$Plan,
    [string]$OutputDirectory = '',
    [int]$Direction = 2
)

$ErrorActionPreference = 'Stop'
$repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$planPath = (Resolve-Path -LiteralPath $Plan).Path
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
if (-not $OutputDirectory) {
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $OutputDirectory = Join-Path $repository "output\sh2-hobilar\color-mask-proof-$stamp"
}
$absoluteOutput = [System.IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $absoluteOutput) { throw "Proof output already exists: $absoluteOutput" }
New-Item -ItemType Directory -Path $absoluteOutput -Force | Out-Null
$arguments = @(
    '--background', '--factory-startup', '--threads', '2',
    '--python', 'scripts\render-hobilar-color-mask-proof.py', '--',
    '--plan', $planPath, '--out', $absoluteOutput,
    '--direction', "$Direction"
)
$process = Start-Process -FilePath $blender -ArgumentList $arguments `
    -WorkingDirectory $repository -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $absoluteOutput 'blender.log') `
    -RedirectStandardError (Join-Path $absoluteOutput 'blender.err')
$process.PriorityClass = 'BelowNormal'
$process.WaitForExit()
if (-not (Test-Path -LiteralPath (Join-Path $absoluteOutput 'proof-manifest.json') -PathType Leaf)) {
    throw "Color/mask proof did not complete; inspect blender.err: $absoluteOutput"
}
py -3.13 (Join-Path $repository 'scripts\validate-hobilar-color-mask-proof.py') $absoluteOutput
if ($LASTEXITCODE -ne 0) { throw "Hobilar color/mask validation failed: $absoluteOutput" }
Write-Output $absoluteOutput
