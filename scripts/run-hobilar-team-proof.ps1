param(
    [Parameter(Mandatory = $true)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Name,
    [ValidateSet('neutral', 'red', 'blue', 'yellow')][string]$Team = 'neutral',
    [double]$Rotation = 45,
    [int]$Frame = 12
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$outDir = Join-Path $repo 'output\sh2-hobilar\candidates'
$stem = "$Name-$Team"
$targets = @(
    (Join-Path $outDir "$stem.png"),
    (Join-Path $outDir "${stem}_m.png"),
    (Join-Path $outDir "$stem.json"),
    (Join-Path $outDir "$stem.log"),
    (Join-Path $outDir "$stem.err")
)
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing hidden Blender runtime: $blender" }
if ($Frame -lt 1 -or $Frame -gt 39) { throw 'Idle proof frame must be 1..39.' }
foreach ($path in $targets) {
    if (Test-Path -LiteralPath $path) { throw "Refusing to overwrite proof file: $path" }
}
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$renderArgs = @(
    '--background', '--factory-startup', '--threads', '2',
    '--python', 'scripts\render-hobilar-team-proof.py', '--',
    '--name', $Name, '--team', $Team, '--rotation', "$Rotation", '--frame', "$Frame"
)
$process = Start-Process -FilePath $blender -ArgumentList $renderArgs -WorkingDirectory $repo `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $targets[3] -RedirectStandardError $targets[4]
$process.PriorityClass = 'BelowNormal'
$process.WaitForExit()
if ($process.ExitCode -ne 0) {
    throw "Hobilar proof failed with exit $($process.ExitCode); inspect $($targets[3]) and $($targets[4])."
}
foreach ($path in $targets[0..2]) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Render succeeded without required proof file: $path" }
}
Write-Output $targets[0..2]
