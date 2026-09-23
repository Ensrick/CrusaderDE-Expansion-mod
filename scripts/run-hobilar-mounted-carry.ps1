param(
    [Parameter(Mandatory = $true)][ValidatePattern('^[a-z0-9-]+$')][string]$Name,
    [ValidateSet('proof', 'full')][string]$Mode = 'proof',
    [ValidateRange(8, 64)][int]$Samples = 16,
    [string[]]$Actions = @('lc_idle_1', 'lc_walk', 'lc_canter'),
    [ValidateRange(-30, 30)][double]$WindRollDegrees = 0,
    [ValidateRange(0.2, 0.55)][double]$ClothDrape = 0.3
)

# UNIT-05l guarded hidden Blender runner. One worker at a time, --background,
# two threads, BelowNormal. Refuses to start while SHCDE or any other Blender is
# running and stops only its own worker if SHCDE starts. A rerun with the same
# -Name resumes: completed raw keys are hash-checked and skipped.
$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) { throw 'Use PowerShell 7.' }
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
if ($Mode -eq 'full' -and $Samples -ne 64) { throw 'Full carry bake requires -Samples 64.' }
$game = 'Stronghold Crusader Definitive Edition'
$out = Join-Path $repo "output\sh2-hobilar\mounted-carry-$Name"
$logs = Join-Path $repo 'output\sh2-hobilar\mounted-carry-logs'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
foreach ($action in $Actions) {
    if ($action -notin @('lc_idle_1', 'lc_walk', 'lc_canter')) { throw "Unsupported action $action" }
    if (Test-Path -LiteralPath (Join-Path $out "manifest-$action.json")) {
        Write-Output "Already complete: $action"; continue
    }
    if (Get-Process -Name $game -ErrorAction SilentlyContinue) { throw 'SHCDE is running; defer.' }
    if (Get-Process -Name 'blender' -ErrorAction SilentlyContinue) { throw 'Another Blender is running; defer.' }
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $stdout = Join-Path $logs "$Name-$action-$stamp.log"
    $stderr = Join-Path $logs "$Name-$action-$stamp.err"
    $renderArgs = @('--background', '--factory-startup', '--threads', '2', '--python-exit-code', '1',
        '--python', 'scripts\render-hobilar-mounted-carry.py', '--',
        '--out', ('"' + $out + '"'), '--action', $action, '--mode', $Mode,
        '--samples', ([string]$Samples), '--wind-roll-degrees', ([string]$WindRollDegrees),
        '--cloth-drape', ([string]$ClothDrape))
    $worker = Start-Process -FilePath $blender -ArgumentList $renderArgs -WorkingDirectory $repo `
        -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    try {
        $worker.PriorityClass = 'BelowNormal'
        while (-not $worker.WaitForExit(2000)) {
            if (Get-Process -Name $game -ErrorAction SilentlyContinue) {
                Stop-Process -Id $worker.Id -Force -ErrorAction SilentlyContinue
                throw "SHCDE started; stopped only the hidden carry worker ($action). Rerun to resume."
            }
        }
        $worker.WaitForExit()
        $worker.Refresh()
        if ($null -eq $worker.ExitCode -or $worker.ExitCode -ne 0) {
            throw "Carry Blender exit $($worker.ExitCode) for ${action}; inspect $stdout and $stderr"
        }
    }
    finally { $worker.Dispose() }
    Write-Output "Carry $Mode ${action}: $(Join-Path $out "manifest-$action.json")"
}
