param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Keys = 'lc_walk_d06_q000-001,lc_walk_d02_q000-001',
    [int]$Samples = 32
)
# UNIT-05m/p: eight-variant single-frame preview. Hidden Blender, two threads, BelowNormal.
# Refuses while SHCDE or any other Blender is running; stops only its own worker if SHCDE starts.
$ErrorActionPreference = 'Stop'
$repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$game = 'Stronghold Crusader Definitive Edition'
if (Get-Process -Name $game -ErrorAction SilentlyContinue) { throw 'SHCDE is running; refusing variant preview.' }
if (Get-Process -Name 'blender' -ErrorAction SilentlyContinue) { throw 'Another Blender is running; refusing variant preview.' }
$outPath = [System.IO.Path]::GetFullPath($Out)
if (Test-Path -LiteralPath $outPath) { throw "Refusing to overwrite $outPath" }
$logs = "$outPath-logs"
New-Item -ItemType Directory -Path $logs -Force | Out-Null
$script = Join-Path $PSScriptRoot 'render-hobilar-variant-preview.py'
$arguments = @('--background', '--factory-startup', '--threads', '2', '--python', "`"$script`"", '--',
    '--out', "`"$outPath`"", '--keys', $Keys, '--samples', "$Samples")
$process = Start-Process -FilePath $blender -ArgumentList $arguments -WorkingDirectory $repository `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'blender.out.log') `
    -RedirectStandardError (Join-Path $logs 'blender.err.log')
try {
    $process.PriorityClass = 'BelowNormal'
    while (-not $process.WaitForExit(5000)) {
        if (Get-Process -Name $game -ErrorAction SilentlyContinue) {
            Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
            throw 'SHCDE started; stopped only this hidden preview worker.'
        }
    }
    $process.WaitForExit()
    if ($process.ExitCode -ne 0) { throw "Variant preview failed ($($process.ExitCode)); see $logs" }
}
finally { $process.Dispose() }
& py -3 (Join-Path $PSScriptRoot 'compose-hobilar-variant-preview.py') --preview $outPath
if ($LASTEXITCODE -ne 0) { throw 'Variant review sheet failed.' }
