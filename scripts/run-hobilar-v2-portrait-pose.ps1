param(
    [Parameter(Mandatory = $true)][ValidatePattern('^[a-z0-9-]+$')][string]$Name,
    [Parameter(Mandatory = $true)][string]$Candidate,
    [ValidateRange(0, 17)][int]$Phase = 4,
    [ValidateRange(0, 359)][double]$Yaw = 330,
    [ValidateRange(10, 40)][double]$Elevation = 30,
    [ValidateRange(0, 0.6)][double]$ForwardLean = 0.2,
    [ValidateRange(0.5, 1.0)][double]$LanceLength = 1.0,
    [ValidateRange(-180, 180)][double]$FlagTurnDegrees = 0,
    [ValidateSet('job', 'shaft-back')][string]$FlagAnchor = 'job',
    [switch]$FlagTrailing
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$candidatePath = (Resolve-Path -LiteralPath $Candidate).Path
$candidateRoot = (Resolve-Path -LiteralPath (Join-Path $repo 'output\sh2-hobilar\candidates')).Path
if (-not $candidatePath.StartsWith($candidateRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw "Candidate must be a frozen job under $candidateRoot"
}
if (-not (Test-Path -LiteralPath (Join-Path $candidatePath 'job.json') -PathType Leaf)) {
    throw "Missing frozen Hobilar candidate job: $candidatePath"
}
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
if (Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -eq 'Stronghold Crusader Definitive Edition' }) {
    throw 'SHCDE is running; portrait render refused.'
}
$out = Join-Path $repo "output\sh2-hobilar\portrait-pose-$Name"
if (Test-Path -LiteralPath $out) { throw "Portrait output already exists: $out" }
$logDir = Join-Path $repo 'output\sh2-hobilar\portrait-logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$stdout = Join-Path $logDir "$Name.log"
$stderr = Join-Path $logDir "$Name.err"
if ((Test-Path -LiteralPath $stdout) -or (Test-Path -LiteralPath $stderr)) {
    throw "Portrait log already exists: $Name"
}
$renderArgs = @('--background', '--factory-startup', '--threads', '2',
    '--python', 'scripts\render-hobilar-v2-portrait-pose.py', '--',
    '--candidate', $candidatePath, '--out', $out, '--phase', "$Phase", '--yaw', "$Yaw", '--forward-lean', "$ForwardLean", '--lance-length', "$LanceLength")
$renderArgs += @('--elevation', "$Elevation", '--flag-turn-degrees', "$FlagTurnDegrees", '--flag-anchor', $FlagAnchor)
if ($FlagTrailing) { $renderArgs += '--flag-trailing' }
$worker = Start-Process -FilePath $blender -ArgumentList $renderArgs -WorkingDirectory $repo `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
$worker.PriorityClass = 'BelowNormal'
try {
    while (-not $worker.HasExited) {
        Start-Sleep -Seconds 1
        if (Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -eq 'Stronghold Crusader Definitive Edition' }) {
            Stop-Process -Id $worker.Id -ErrorAction SilentlyContinue
            throw 'SHCDE started; stopped only this hidden portrait worker.'
        }
        $worker.Refresh()
    }
    if ($worker.ExitCode -ne 0) {
        throw "Portrait worker failed with exit $($worker.ExitCode); see $stdout and $stderr"
    }
    $manifest = Join-Path $out 'manifest.json'
    if (-not (Test-Path -LiteralPath $manifest -PathType Leaf)) {
        throw "Portrait worker exited without manifest: $manifest"
    }
    Write-Output $manifest
}
finally { $worker.Dispose() }
