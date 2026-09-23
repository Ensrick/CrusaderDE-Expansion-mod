param([Parameter(Mandatory = $true)][ValidatePattern('^[a-z0-9-]+$')][string]$Name)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
    throw 'SHCDE running; defer lance topology probe.'
}
$out = Join-Path $repo "output\sh2-hobilar\lance-surface-$Name.json"
if (Test-Path -LiteralPath $out) { throw "Probe output exists: $out" }
$logs = Join-Path $repo 'output\sh2-hobilar\lance-surface-logs'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$stdout = Join-Path $logs "$Name.log"
$stderr = Join-Path $logs "$Name.err"
if ((Test-Path -LiteralPath $stdout) -or (Test-Path -LiteralPath $stderr)) {
    throw "Probe log exists: $Name"
}
if ($out.Contains('"')) { throw 'Unsupported quote in output path.' }
$renderArgs = @('--background', '--factory-startup', '--threads', '2', '--python-exit-code', '1',
    '--python', 'scripts\probe-hobilar-lance-surface.py', '--', '--out', ('"' + $out + '"'))
$worker = Start-Process -FilePath $blender -ArgumentList $renderArgs -WorkingDirectory $repo `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
try {
    $worker.PriorityClass = 'BelowNormal'
    while (-not $worker.WaitForExit(1000)) {
        if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
            Stop-Process -Id $worker.Id -Force -ErrorAction SilentlyContinue
            throw 'SHCDE started; stopped only this hidden lance topology probe.'
        }
    }
    $worker.WaitForExit()
    $worker.Refresh()
    if ($worker.ExitCode -ne 0) { throw "Probe Blender exit $($worker.ExitCode): $stderr" }
}
finally { $worker.Dispose() }
Write-Output $out
