param(
    [Parameter(Mandatory = $true)][string]$Plan,
    [Parameter(Mandatory = $true)][string]$Candidate,
    [int]$Samples = 64,
    [double]$PennantScale = 1.0,
    [double]$Ppu = 82.0,
    [string]$GateFile = '',
    [switch]$Execute,
    [switch]$Resume,
    [switch]$Smoke
)

$ErrorActionPreference = 'Stop'
$repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$gameProcessName = 'Stronghold Crusader Definitive Edition'
$planPath = (Resolve-Path -LiteralPath $Plan).Path
$candidatePath = [System.IO.Path]::GetFullPath($Candidate)
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
if ($Resume -and -not $Execute) { throw '-Resume only applies with -Execute.' }
if ($Smoke -and -not $Execute) { throw '-Smoke requires -Execute.' }
if ($Execute -and -not $Smoke) {
    throw 'The 1,960-frame semantic bake is paused. A target-specific 2,080-slot Knight plan is needed; only -Smoke is enabled.'
}
if (-not $GateFile) {
    $GateFile = Join-Path $repository 'runtime-research\hobilar-semantic-first-pass-evidence.json'
}

$prepareArgs = @(
    '-3.13', (Join-Path $PSScriptRoot 'prepare-hobilar-production.py'),
    '--plan', $planPath, '--candidate', $candidatePath,
    '--samples', "$Samples", '--pennant-scale', "$PennantScale", '--ppu', "$Ppu"
)
if ($Execute) {
    if (Get-Process -Name $gameProcessName -ErrorAction SilentlyContinue) {
        throw 'SHCDE is already running. Hobilar production will not use CPU during this game session.'
    }
    $prepareArgs += @('--execute', '--gate-file', (Resolve-Path -LiteralPath $GateFile).Path)
    if ($Resume) { $prepareArgs += '--resume' }
}

& py @prepareArgs
if ($LASTEXITCODE -ne 0) { throw 'Hobilar production preparation failed.' }
if (-not $Execute) { return }

$logs = Join-Path $candidatePath 'logs'
New-Item -ItemType Directory -Path $logs -Force | Out-Null
$planJson = Get-Content -LiteralPath $planPath -Raw | ConvertFrom-Json
if ($planJson.actions.Count -ne 13) { throw 'Production plan does not contain 13 actions.' }

function Quote-Arg([string]$value) {
    if ($value.Contains('"')) { throw 'A path or argument contains an unsupported quote.' }
    return '"' + $value + '"'
}

function Invoke-HiddenGuarded([string]$file, [string[]]$arguments, [string]$log, [string]$err) {
    if (Get-Process -Name $gameProcessName -ErrorAction SilentlyContinue) {
        throw 'SHCDE started; refusing the next Hobilar production step.'
    }
    $process = Start-Process -FilePath $file -ArgumentList $arguments `
        -WorkingDirectory $repository -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput $log -RedirectStandardError $err
    try {
        $process.PriorityClass = 'BelowNormal'
        while (-not $process.WaitForExit(5000)) {
            if (Get-Process -Name $gameProcessName -ErrorAction SilentlyContinue) {
                Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
                throw 'SHCDE started; stopped only this hidden Hobilar worker. Resume later.'
            }
        }
        if ($process.ExitCode -ne 0) {
            throw "Hobilar worker failed with exit code $($process.ExitCode). See $err"
        }
    }
    finally {
        $process.Dispose()
    }
}

$python = (Get-Command py).Source
$name = 'lc_idle_1'
$keys = 'lc_idle_1_d00_f010,lc_idle_1_d02_f010'
$blenderArgs = @(
    '--background', '--factory-startup', '--threads', '2', '--python-exit-code', '1',
    '--python', 'scripts\render-hobilar-production.py', '--',
    '--candidate', (Quote-Arg $candidatePath), '--action', $name, '--keys', $keys
)
Invoke-HiddenGuarded $blender $blenderArgs `
    (Join-Path $logs "$name-smoke-blender.log") (Join-Path $logs "$name-smoke-blender.err")
$finishArgs = @(
    '-3.13', 'scripts\finish-hobilar-production.py',
    '--candidate', (Quote-Arg $candidatePath), '--action', $name, '--keys', $keys
)
Invoke-HiddenGuarded $python $finishArgs `
    (Join-Path $logs "$name-smoke-finish.log") (Join-Path $logs "$name-smoke-finish.err")
$report = Join-Path $candidatePath 'smoke-validation.json'
$validateArgs = @('-3.13', 'scripts\validate-hobilar-production.py',
    (Quote-Arg $candidatePath), '--allow-partial')
if (-not (Test-Path -LiteralPath $report)) { $validateArgs += @('--report', (Quote-Arg $report)) }
Invoke-HiddenGuarded $python $validateArgs `
    (Join-Path $logs "$name-smoke-validate.log") (Join-Path $logs "$name-smoke-validate.err")
$validation = Get-Content -LiteralPath $report -Raw | ConvertFrom-Json
if ($validation.status -ne 'pass' -or $validation.checkedFrames -ne 2) {
    throw "The two-facing Hobilar smoke did not validate exactly two real frames: $report"
}
Write-Output "Hobilar two-facing semantic smoke PASS: $report"
Write-Output 'Full semantic bake is paused for a target-specific 2,080-slot Knight plan; no atlas or install was made.'
