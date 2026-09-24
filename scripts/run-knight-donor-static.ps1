param(
    [ValidateRange(2, 24)][int]$Samples = 8,
    [ValidateRange(256, 768)][int]$Size = 448,
    [ValidateRange(-180, 180)][double]$Turn = 35,
    [switch]$AttackCheck,
    [string]$Output = 'output/knight-donor-audit/static-preview-v1',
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
    throw "Preview postponed while game/Blender is running: $($busy.Name -join ', ')"
}
$logs = Join-Path $repo 'output/knight-donor-audit/logs'
New-Item -ItemType Directory -Path $logs -Force | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$stdout = Join-Path $logs "knight-static-$stamp-out.log"
$stderr = Join-Path $logs "knight-static-$stamp-err.log"
$arguments = @(
    '--background', '--factory-startup', '--threads', '2', '--python-exit-code', '42',
    '--python', (Join-Path $repo 'scripts/render-knight-donor-static.py'), '--',
    '--samples', [string]$Samples, '--size', [string]$Size,
    '--turn', [string]$Turn, '--out', $outputPath
)
if ($AttackCheck) { $arguments += '--attack-check' }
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
        throw 'Game launched during offline preview. Stopped only this Blender worker.'
    }
}
$worker.WaitForExit()
$worker.Refresh()
$exitCode = $worker.ExitCode
if ($null -eq $exitCode) {
    Write-Warning 'Blender exit code was unavailable from Start-Process; checking the completed manifest and images.'
}
$expected = @('shc2-foot.png', 'shc2-mounted.png', 'sh3-foot.png', 'sh3-mounted.png')
if ($AttackCheck) {
    $expected += @('sh3-foot-attack-hack-04.png', 'sh3-foot-attack-hack-08.png',
                   'sh3-foot-attack-hack-12.png')
}
$missing = @($expected | Where-Object {
    -not (Test-Path -LiteralPath (Join-Path $outputPath $_))
})
if (($null -ne $exitCode -and $exitCode -ne 0) -or
    -not (Test-Path -LiteralPath (Join-Path $outputPath 'manifest.json')) -or
    $missing.Count -gt 0) {
    Get-Content -LiteralPath $stderr -Tail 60
    Get-Content -LiteralPath $stdout -Tail 60
    throw "Knight preview failed with exit code $exitCode; logs: $stdout and $stderr"
}
py -3.13 (Join-Path $repo 'scripts/compose-knight-donor-static.py') $outputPath
if ($LASTEXITCODE -ne 0) {
    throw "Knight comparison assembly failed; source renders remain at $outputPath"
}
Get-Content -LiteralPath $stdout -Tail 8
Write-Output "Knight static preview: $outputPath"
