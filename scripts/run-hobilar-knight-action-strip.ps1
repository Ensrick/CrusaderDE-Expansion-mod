param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Plan = ''
)

$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) { throw 'Use PowerShell 7: pwsh -NoProfile -File scripts\run-hobilar-knight-action-strip.ps1 ...' }
$repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
if (-not $Plan) {
    $Plan = Join-Path $repository 'output\sh2-hobilar\knight-target-plan-20260922-camera-orbit-corrected.json'
}
$planPath = (Resolve-Path -LiteralPath $Plan).Path
$outPath = [System.IO.Path]::GetFullPath($Out)
if (Test-Path -LiteralPath $outPath) { throw "Action output already exists: $outPath" }
if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
    throw 'SHCDE is running; defer this bounded action strip.'
}
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }

function Quote-Arg([string]$value) {
    if ($value.Contains('"')) { throw 'Unsupported quote in argument.' }
    return '"' + $value + '"'
}

$args = @('--background', '--factory-startup', '--threads', '2', '--python-exit-code', '1',
    '--python', 'scripts\render-hobilar-knight-action-strip.py', '--',
    '--out', (Quote-Arg $outPath), '--plan', (Quote-Arg $planPath))
$log = "$outPath.blender.log"
$err = "$outPath.blender.err"
$worker = Start-Process -FilePath $blender -ArgumentList $args -WorkingDirectory $repository `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $log -RedirectStandardError $err
try {
    $worker.PriorityClass = 'BelowNormal'
    while (-not $worker.WaitForExit(5000)) {
        if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
            Stop-Process -Id $worker.Id -Force -ErrorAction SilentlyContinue
            throw 'SHCDE started; stopped only the hidden action strip.'
        }
    }
    $worker.WaitForExit()
    $worker.Refresh()
    if (-not $worker.HasExited -or $null -eq $worker.ExitCode -or $worker.ExitCode -ne 0) {
        throw "Action Blender exit $($worker.ExitCode); see $err"
    }
}
finally { $worker.Dispose() }
if (-not (Test-Path -LiteralPath (Join-Path $outPath 'manifest.json') -PathType Leaf)) {
    throw "Action Blender did not finish its manifest; see $err"
}
Write-Output "Action strip: $(Join-Path $outPath 'manifest.json')"
