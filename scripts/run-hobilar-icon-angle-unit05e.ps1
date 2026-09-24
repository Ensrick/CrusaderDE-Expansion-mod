param(
    [Parameter(Mandatory = $true)][ValidatePattern('^[a-z0-9-]+$')][string]$Name,
    [Parameter(Mandatory = $true)][string]$Candidate,
    [ValidateRange(0, 17)][int]$Phase = 4,
    [ValidateSet('lc_stationary_attack', 'lc_idle_1')][string]$PoseClip = 'lc_stationary_attack',
    [ValidateRange(0, 359)][double]$Yaw = 330,
    [ValidateRange(4, 40)][double]$Elevation = 7,
    [ValidateRange(600, 1600)][double]$CameraDistance = 750,
    [ValidateSet('orthographic', 'perspective')][string]$Projection = 'orthographic',
    [ValidateRange(0, 0.6)][double]$ForwardLean = 0.2,
    [ValidateRange(0.5, 1.0)][double]$LanceLength = 1.0,
    [ValidateSet('portrait-upright', 'native-carry')][string]$SpearMode = 'portrait-upright',
    [ValidateSet('opposite-surface')][string]$FlagAnchor = 'opposite-surface',
    [ValidateRange(140, 200)][double]$FlagAnchorZ = 200,
    [ValidateRange(0, 0.85)][double]$FlagScale = 0,
    [ValidateSet('installed', 'native-offset2')][string]$ShieldMount = 'installed',
    [ValidateRange(1, 2)][int]$Threads = 2,
    [ValidateSet('Idle', 'BelowNormal')][string]$Priority = 'BelowNormal',
    [switch]$WaitForFree,
    [ValidateRange(1, 3600)][int]$MaxWaitSeconds = 1200
)

$ErrorActionPreference = 'Stop'
if ($SpearMode -eq 'native-carry' -and $LanceLength -ne 1.0) {
    throw 'The native carry spear must keep its full 1.0 donor length.'
}
if ($Projection -eq 'orthographic' -and $CameraDistance -gt 1000) {
    throw 'Orthographic portrait distance must remain at or below 1000.'
}
if ($Projection -eq 'orthographic' -and $CameraDistance -lt 700) {
    throw 'Orthographic portrait distance must remain at or above 700.'
}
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
if ($WaitForFree) {
    $deadline = [DateTime]::UtcNow.AddSeconds($MaxWaitSeconds)
    while ((Get-Process -Name blender -ErrorAction SilentlyContinue) -or
           (Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -eq 'Stronghold Crusader Definitive Edition' })) {
        if ([DateTime]::UtcNow -ge $deadline) {
            throw 'Timed out waiting for SHCDE and other Blender workers to close.'
        }
        Start-Sleep -Milliseconds 500
    }
} elseif (Get-Process -Name blender -ErrorAction SilentlyContinue) {
    throw 'Another Blender worker is running; icon-angle render refused.'
}
if (Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -eq 'Stronghold Crusader Definitive Edition' }) {
    throw 'SHCDE is running; icon-angle render refused.'
}
if (Get-Process -Name blender -ErrorAction SilentlyContinue) {
    throw 'Another Blender worker appeared; icon-angle render refused.'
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
$renderArgs = @('--background', '--factory-startup', '--threads', "$Threads",
    '--python', 'scripts\render-hobilar-icon-angle-unit05e.py', '--',
    '--candidate', $candidatePath, '--out', $out, '--phase', "$Phase",
    '--pose-clip', $PoseClip, '--yaw', "$Yaw", '--forward-lean', "$ForwardLean",
    '--lance-length', "$LanceLength", '--spear-mode', $SpearMode)
$renderArgs += @('--elevation', "$Elevation", '--camera-distance', "$CameraDistance",
    '--projection', $Projection,
    '--flag-anchor', $FlagAnchor, '--shield-mount', $ShieldMount,
    '--flag-anchor-z', "$FlagAnchorZ")
if ($FlagScale -gt 0) { $renderArgs += @('--flag-scale', "$FlagScale") }
$worker = Start-Process -FilePath $blender -ArgumentList $renderArgs -WorkingDirectory $repo `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
$worker.PriorityClass = $Priority
try {
    while (-not $worker.HasExited) {
        Start-Sleep -Seconds 1
        if (Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -eq 'Stronghold Crusader Definitive Edition' }) {
            Stop-Process -Id $worker.Id -ErrorAction SilentlyContinue
            throw 'SHCDE started; stopped only this hidden portrait worker.'
        }
        if (Get-Process -Name blender -ErrorAction SilentlyContinue | Where-Object { $_.Id -ne $worker.Id }) {
            Stop-Process -Id $worker.Id -ErrorAction SilentlyContinue
            throw 'Another Blender worker started; stopped only this hidden portrait worker.'
        }
        $worker.Refresh()
    }
    $manifest = Join-Path $out 'manifest.json'
    if (-not (Test-Path -LiteralPath $manifest -PathType Leaf)) {
        throw "Portrait worker exited without manifest: $manifest (exit $($worker.ExitCode)); see $stdout and $stderr"
    }
    Write-Output $manifest
}
finally { $worker.Dispose() }
