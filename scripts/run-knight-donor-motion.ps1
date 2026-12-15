param(
    [ValidateRange(2, 12)][int]$Samples = 4,
    [ValidateRange(256, 448)][int]$Size = 320,
    [ValidateRange(-180, 180)][double]$Turn = 35,
    [string]$Output = 'output/knight-donor-audit/motion-preview-v1',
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
    throw "Refusing to overwrite an existing preview: $outputPath"
}
$busy = @(Get-CimInstance Win32_Process | Where-Object {
    $_.Name -match '^(?:blender|.*(?:crusader|stronghold).*)\.exe$'
})
if ($busy.Count -gt 0) {
    throw "Motion preview postponed while game/Blender is running: $($busy.Name -join ', ')"
}

# This preflight checks the staged animation bank hashes, exact native routes,
# event timings and sample schedule before any Blender process can start.
py -3.13 (Join-Path $repo 'scripts/plan-knight-motion.py') --out `
    (Join-Path $outputPath 'motion-plan.json')
if ($LASTEXITCODE -ne 0) { throw 'Knight motion preflight failed' }

$logs = Join-Path $repo 'output/knight-donor-audit/logs'
New-Item -ItemType Directory -Path $logs -Force | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$stdout = Join-Path $logs "knight-motion-$stamp-out.log"
$stderr = Join-Path $logs "knight-motion-$stamp-err.log"
$arguments = @(
    '--background', '--factory-startup', '--threads', '2', '--python-exit-code', '42',
    '--python', (Join-Path $repo 'scripts/render-knight-donor-motion.py'), '--',
    '--samples', [string]$Samples, '--size', [string]$Size,
    '--turn', [string]$Turn, '--out', $outputPath
)
$worker = Start-Process -FilePath $BlenderExe -ArgumentList $arguments -WorkingDirectory $repo `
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
    $game = @(Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^(?:.*(?:crusader|stronghold).*)\.exe$'
    })
    if ($game.Count -gt 0) {
        Stop-Process -Id $worker.Id -ErrorAction SilentlyContinue
        throw 'Game launched during offline motion preview. Stopped only this Blender worker.'
    }
}
$worker.WaitForExit()
$worker.Refresh()
$exitCode = $worker.ExitCode
$manifest = Join-Path $outputPath 'motion-render-manifest.json'
if (($null -ne $exitCode -and $exitCode -ne 0) -or -not (Test-Path -LiteralPath $manifest)) {
    Get-Content -LiteralPath $stderr -Tail 60
    Get-Content -LiteralPath $stdout -Tail 60
    throw "Knight motion preview failed with exit code $exitCode; logs: $stdout and $stderr"
}
py -3.13 (Join-Path $repo 'scripts/compose-knight-donor-motion.py') $outputPath
if ($LASTEXITCODE -ne 0) {
    throw "Knight motion contact sheet failed; source frames remain at $outputPath"
}
Get-Content -LiteralPath $stdout -Tail 8
Write-Output "Knight motion preview: $outputPath"
