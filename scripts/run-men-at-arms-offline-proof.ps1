param(
    [ValidateSet('draft', 'full')][string]$Quality = 'draft',
    [ValidateSet('red', 'blue')][string]$Team = 'red',
    [ValidateSet('three_quarter', 'front', 'side', 'back', 'rear_three_quarter')][string]$View = 'three_quarter',
    [ValidateRange(100, 700)][double]$OrthoScale = 350,
    [ValidateSet('body', 'left_forearm', 'left_hip')][string]$Focus = 'body',
    [switch]$HideShield,
    [ValidateRange(5, 60)][int]$Frames = 12,
    [string]$Actions = '',
    [string]$Output = 'output/shc2-men-at-arms/action-proofs-v1',
    [string]$BlenderExe = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
if (-not (Test-Path -LiteralPath $BlenderExe -PathType Leaf)) {
    throw "Blender executable not found: $BlenderExe"
}
$outputPath = if ([System.IO.Path]::IsPathRooted($Output)) {
    [System.IO.Path]::GetFullPath($Output)
} else {
    [System.IO.Path]::GetFullPath((Join-Path $repo $Output))
}
if (Test-Path -LiteralPath $outputPath) {
    throw "Refusing to overwrite an existing proof: $outputPath"
}

function Get-ActiveGameOrBlender {
    @(Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^(?:blender|.*(?:crusader|stronghold).*)\.exe$'
    } | Select-Object -ExpandProperty Name)
}

$busy = Get-ActiveGameOrBlender
if ($busy.Count -gt 0) {
    throw "Offline render postponed while game/Blender is running: $($busy -join ', ')"
}

$logDir = Join-Path $repo 'output/shc2-men-at-arms/proof-logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$stdout = Join-Path $logDir "maa-$stamp-out.log"
$stderr = Join-Path $logDir "maa-$stamp-err.log"
$blenderArgs = @(
    '--background', '--factory-startup', '--threads', '2', '--python-exit-code', '42',
    '--python', (Join-Path $repo 'scripts/maa_actions_render.py'), '--',
    '--quality', $Quality, '--team', $Team, '--view', $View,
    '--ortho-scale', [string]$OrthoScale, '--focus', $Focus, '--frames', $Frames
)
$selectedActions = @($Actions -split ',' | Where-Object { $_.Trim() } | ForEach-Object { $_.Trim() })
if ($selectedActions.Count -gt 0) {
    $blenderArgs += @('--actions') + $selectedActions
}
if ($HideShield) {
    $blenderArgs += '--hide-shield'
}
$blenderArgs += @('--output', $outputPath)

$worker = Start-Process -FilePath $BlenderExe -ArgumentList $blenderArgs -WorkingDirectory $repo `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
try {
    $worker.PriorityClass = 'BelowNormal'
} catch {
    Write-Warning "Could not lower Blender priority: $_"
}
while ($true) {
    $worker.Refresh()
    if ($worker.HasExited) { break }
    Start-Sleep -Seconds 2
    $activeGame = @(Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^(?:.*(?:crusader|stronghold).*)\.exe$'
    })
    if ($activeGame.Count -gt 0) {
        Stop-Process -Id $worker.Id -ErrorAction SilentlyContinue
        throw 'Game launched during the offline proof. Stopped only the Blender worker.'
    }
}
$worker.WaitForExit()
$exitCode = $worker.ExitCode
$manifestPath = Join-Path $outputPath 'manifest.json'

if (($null -ne $exitCode -and $exitCode -ne 0) -or -not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) {
    Get-Content -LiteralPath $stderr -Tail 60
    Get-Content -LiteralPath $stdout -Tail 60
    throw "Blender offline proof failed with exit code $exitCode; logs: $stdout and $stderr"
}
Get-Content -LiteralPath $stdout -Tail 12
Write-Output "Offline proof: $outputPath"
