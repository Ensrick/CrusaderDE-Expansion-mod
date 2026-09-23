param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Plan = ''
)

$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) { throw 'Use PowerShell 7: pwsh -NoProfile -File scripts\run-hobilar-knight-directions.ps1 ...' }
$repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
if (-not $Plan) {
    $Plan = Join-Path $repository 'output\sh2-hobilar\knight-target-plan-20260922-camera-orbit-corrected.json'
}
$planPath = (Resolve-Path -LiteralPath $Plan).Path
$outPath = [System.IO.Path]::GetFullPath($Out)
if (Test-Path -LiteralPath $outPath) { throw "Direction output already exists: $outPath" }
if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
    throw 'SHCDE is running; defer this bounded direction proof.'
}
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }

function Quote-Arg([string]$value) {
    if ($value.Contains('"')) { throw 'Unsupported quote in argument.' }
    return '"' + $value + '"'
}

$args = @('--background', '--factory-startup', '--threads', '2', '--python-exit-code', '1',
    '--python', 'scripts\render-hobilar-knight-directions.py', '--',
    '--out', (Quote-Arg $outPath), '--plan', (Quote-Arg $planPath))
$log = "$outPath.blender.log"
$err = "$outPath.blender.err"
$process = Start-Process -FilePath $blender -ArgumentList $args -WorkingDirectory $repository `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $log -RedirectStandardError $err
try {
    $process.PriorityClass = 'BelowNormal'
    while (-not $process.WaitForExit(5000)) {
        if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
            Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
            throw 'SHCDE started; stopped only the hidden direction proof.'
        }
    }
    $process.WaitForExit()
    $process.Refresh()
    if ($null -eq $process.ExitCode -or $process.ExitCode -ne 0) {
        throw "Direction Blender exit $($process.ExitCode); see $err"
    }
}
finally { $process.Dispose() }
if (-not (Test-Path -LiteralPath (Join-Path $outPath 'manifest.json') -PathType Leaf)) {
    throw "Direction Blender did not finish its manifest; see $err"
}
Write-Output "Direction proof: $(Join-Path $outPath 'manifest.json')"
