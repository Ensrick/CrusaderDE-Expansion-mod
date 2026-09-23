param(
    [string]$OutputDirectory = ''
)

$ErrorActionPreference = 'Stop'
$repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
if (-not $OutputDirectory) {
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $OutputDirectory = Join-Path $repository "output\sh2-hobilar\motion-proof-$stamp"
}
$absoluteOutput = [System.IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $absoluteOutput) { throw "Proof output already exists: $absoluteOutput" }
New-Item -ItemType Directory -Path $absoluteOutput -Force | Out-Null
$arguments = @(
    '--background', '--factory-startup', '--threads', '2',
    '--python', 'scripts\hobilar-motion-proof.py', '--',
    '--out', $absoluteOutput
)
$process = Start-Process -FilePath $blender -ArgumentList $arguments `
    -WorkingDirectory $repository -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $absoluteOutput 'blender.log') `
    -RedirectStandardError (Join-Path $absoluteOutput 'blender.err')
$process.PriorityClass = 'BelowNormal'
$process.WaitForExit()
if ($process.ExitCode -ne 0) {
    throw "Headless Hobilar motion proof failed ($($process.ExitCode)): $absoluteOutput"
}
if (-not (Test-Path -LiteralPath (Join-Path $absoluteOutput 'motion-proof.json') -PathType Leaf)) {
    throw "Blender did not write the Hobilar manifest; inspect blender.err: $absoluteOutput"
}
py -3.13 (Join-Path $repository 'scripts\compose-hobilar-motion-proof.py') $absoluteOutput
if ($LASTEXITCODE -ne 0) { throw "Could not compose proof sheet: $absoluteOutput" }
Write-Output $absoluteOutput
