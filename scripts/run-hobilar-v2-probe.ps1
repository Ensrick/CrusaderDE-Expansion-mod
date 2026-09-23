param([Parameter(Mandatory = $true)][string]$Out)

$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) { throw 'Use PowerShell 7: pwsh -NoProfile -File scripts\run-hobilar-v2-probe.ps1 ...' }
$repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$outPath = [System.IO.Path]::GetFullPath($Out)
if (Test-Path -LiteralPath $outPath) { throw "Probe output exists: $outPath" }
if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
    throw 'SHCDE is running; defer the read-only Blender probe.'
}
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
if ($outPath.Contains('"')) { throw 'Unsupported quote in output path.' }
$args = @('--background', '--factory-startup', '--threads', '2', '--python-exit-code', '1',
    '--python', 'scripts\probe-hobilar-v2-geometry.py', '--', '--out', ('"' + $outPath + '"'))
$log = "$outPath.blender.log"
$err = "$outPath.blender.err"
$worker = Start-Process -FilePath $blender -ArgumentList $args -WorkingDirectory $repository `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $log -RedirectStandardError $err
try {
    $worker.PriorityClass = 'BelowNormal'
    while (-not $worker.WaitForExit(5000)) {
        if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
            Stop-Process -Id $worker.Id -Force -ErrorAction SilentlyContinue
            throw 'SHCDE started; stopped only the hidden probe worker.'
        }
    }
    $worker.WaitForExit()
    $worker.Refresh()
    if (-not $worker.HasExited -or $null -eq $worker.ExitCode -or $worker.ExitCode -ne 0) {
        throw "Probe Blender exit $($worker.ExitCode); see $err"
    }
}
finally { $worker.Dispose() }
if (-not (Test-Path -LiteralPath $outPath -PathType Leaf)) {
    throw "Probe did not write output; see $err"
}
Write-Output "Hobilar v2 read-only probe: $outPath"
