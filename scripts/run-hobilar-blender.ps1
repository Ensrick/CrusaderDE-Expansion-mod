param(
    [Parameter(Mandatory = $true)][ValidatePattern('^scripts\\[a-z0-9-]+\.py$')][string]$Script,
    [Parameter(Mandatory = $true)][ValidatePattern('^[a-z0-9-]+$')][string]$LogName,
    [string[]]$ScriptArgs = @(),
    [ValidateRange(0, 9)][int]$WaitMinutes = 0
)

# Generic guarded hidden Blender runner for bounded Hobilar diagnostics
# (UNIT-05j attack survey, UNIT-05r shield close-up, UNIT-05s pennant shading).
# --background --factory-startup, two threads, BelowNormal. Refuses to start
# while SHCDE or another Blender runs; stops only its own worker if SHCDE starts.
$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) { throw 'Use PowerShell 7.' }
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
$game = 'Stronghold Crusader Definitive Edition'
# Optionally wait (foreground, bounded) for SHCDE and any other Blender to exit.
$deadline = (Get-Date).AddMinutes($WaitMinutes)
while (((Get-Process -Name $game -ErrorAction SilentlyContinue) -or
        (Get-Process -Name 'blender' -ErrorAction SilentlyContinue)) -and (Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 15
}
if (Get-Process -Name $game -ErrorAction SilentlyContinue) { throw 'SHCDE is running; defer.' }
if (Get-Process -Name 'blender' -ErrorAction SilentlyContinue) { throw 'Another Blender is running; defer.' }
$logs = Join-Path $repo 'output\sh2-hobilar\blender-logs'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$stdout = Join-Path $logs "$LogName-$stamp.log"
$stderr = Join-Path $logs "$LogName-$stamp.err"
$quoted = foreach ($value in $ScriptArgs) {
    if ($value.Contains('"')) { throw 'Unsupported quote in argument.' }
    if ($value.Contains(' ')) { '"' + $value + '"' } else { $value }
}
$arguments = @('--background', '--factory-startup', '--threads', '2', '--python-exit-code', '1',
    '--python', $Script, '--') + $quoted
$worker = Start-Process -FilePath $blender -ArgumentList $arguments -WorkingDirectory $repo `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
try {
    $worker.PriorityClass = 'BelowNormal'
    while (-not $worker.WaitForExit(2000)) {
        if (Get-Process -Name $game -ErrorAction SilentlyContinue) {
            Stop-Process -Id $worker.Id -Force -ErrorAction SilentlyContinue
            throw "SHCDE started; stopped only the hidden worker ($LogName)."
        }
    }
    $worker.WaitForExit()
    $worker.Refresh()
    if ($null -eq $worker.ExitCode -or $worker.ExitCode -ne 0) {
        throw "Blender exit $($worker.ExitCode) for $LogName; inspect $stdout and $stderr"
    }
}
finally { $worker.Dispose() }
Write-Output "OK $LogName log=$stdout"
