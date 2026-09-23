param(
    [Parameter(Mandatory = $true)][string]$Candidate,
    [string]$Plan = '',
    [int]$Samples = 64,
    [double]$PennantScale = 1.0,
    [string]$ArtQaFile = '',
    [string]$SmokeSlots = 'body_knight-0x,body_knight-1x',
    [switch]$Smoke,
    [switch]$Full,
    [switch]$Execute,
    [switch]$Resume
)

$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) {
    throw 'Use PowerShell 7: pwsh -NoProfile -File scripts\run-hobilar-knight-target.ps1 ... (Windows PowerShell 5 does not reliably report this Blender worker exit code).'
}
$repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$gameProcessName = 'Stronghold Crusader Definitive Edition'
if (-not $Plan) { $Plan = Join-Path $repository 'output\sh2-hobilar\knight-target-plan-20260922-camera-orbit-corrected.json' }
$planPath = (Resolve-Path -LiteralPath $Plan).Path
$candidatePath = [System.IO.Path]::GetFullPath($Candidate)
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
if ($Smoke -and $Full) { throw 'Choose smoke or full target render.' }
if ($Execute -and -not ($Smoke -or $Full)) { throw '-Execute requires -Smoke or -Full.' }
if ($Resume -and -not $Execute) { throw '-Resume applies only to an execute run.' }
if ($Full -and -not $ArtQaFile) {
    throw 'The 944-render batch needs a separate approved shield/direction/transition art QA file.'
}
$mode = if ($Full) { 'full' } else { 'smoke' }

function Quote-Arg([string]$value) {
    if ($value.Contains('"')) { throw 'A path or argument contains an unsupported quote.' }
    return '"' + $value + '"'
}

$prepareArgs = @(
    '-3.13', (Join-Path $PSScriptRoot 'prepare-hobilar-knight-target.py'),
    '--plan', $planPath, '--candidate', $candidatePath,
    '--samples', "$Samples", '--pennant-scale', "$PennantScale", '--mode', $mode,
    '--smoke-slots', $SmokeSlots
)
if ($ArtQaFile) { $prepareArgs += @('--art-qa', (Resolve-Path -LiteralPath $ArtQaFile).Path) }
if ($Execute) {
    if (Get-Process -Name $gameProcessName -ErrorAction SilentlyContinue) {
        throw 'SHCDE is running. This target renderer will not compete with the game.'
    }
    $prepareArgs += '--execute'
    if ($Resume) { $prepareArgs += '--resume' }
}
& py @prepareArgs
if ($LASTEXITCODE -ne 0) { throw 'Hobilar Knight target job preparation failed.' }
if (-not $Execute) { return }

$logs = Join-Path $candidatePath 'logs'
New-Item -ItemType Directory -Path $logs -Force | Out-Null
$job = Get-Content -LiteralPath (Join-Path $candidatePath 'job.json') -Raw | ConvertFrom-Json
$python = (Get-Command py).Source

function Invoke-HiddenGuarded([string]$file, [string[]]$arguments, [string]$log, [string]$err) {
    if (Get-Process -Name $gameProcessName -ErrorAction SilentlyContinue) {
        throw 'SHCDE started; refusing the next target render step.'
    }
    $process = Start-Process -FilePath $file -ArgumentList $arguments `
        -WorkingDirectory $repository -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput $log -RedirectStandardError $err
    try {
        $process.PriorityClass = 'BelowNormal'
        while (-not $process.WaitForExit(5000)) {
            if (Get-Process -Name $gameProcessName -ErrorAction SilentlyContinue) {
                Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
                throw 'SHCDE started; stopped only this hidden target worker. Resume later.'
            }
        }
        $process.WaitForExit()
        $process.Refresh()
        if (-not $process.HasExited) { throw "Target worker did not exit cleanly. See $err" }
        $exitCode = $process.ExitCode
        Write-Output "Target worker exit code: $exitCode"
        if ($null -eq $exitCode) { throw "Target worker exit code unavailable. See $err" }
        if ($exitCode -ne 0) {
            throw "Target worker failed with exit code $exitCode. See $err"
        }
    }
    finally { $process.Dispose() }
}

if ($Smoke) {
    $actions = @('lc_walk')
    $keys = [string]::Join(',', [string[]]$job.smokeRenderKeys)
}
else {
    $targetPlan = Get-Content -LiteralPath $planPath -Raw | ConvertFrom-Json
    $actions = @($targetPlan.records | Select-Object -ExpandProperty donorClip -Unique)
    $keys = ''
}
foreach ($action in $actions) {
    $blenderArgs = @(
        '--background', '--factory-startup', '--threads', '2', '--python-exit-code', '1',
        '--python', 'scripts\render-hobilar-knight-target.py', '--',
        '--candidate', (Quote-Arg $candidatePath), '--action', $action
    )
    if ($Smoke) { $blenderArgs += @('--keys', $keys) }
    Invoke-HiddenGuarded $blender $blenderArgs `
        (Join-Path $logs "$action-blender.log") (Join-Path $logs "$action-blender.err")
    $finishArgs = @(
        '-3.13', 'scripts\finish-hobilar-knight-target.py',
        '--candidate', (Quote-Arg $candidatePath), '--action', $action
    )
    if ($Smoke) { $finishArgs += @('--keys', $keys) }
    Invoke-HiddenGuarded $python $finishArgs `
        (Join-Path $logs "$action-finish.log") (Join-Path $logs "$action-finish.err")
    Write-Output "Finished exact target action: $action"
}

$aliasArgs = @('-3.13', 'scripts\build-hobilar-knight-aliases.py', (Quote-Arg $candidatePath))
$validateArgs = @('-3.13', 'scripts\validate-hobilar-knight-target.py', (Quote-Arg $candidatePath))
if ($Smoke) {
    $aliasArgs += '--allow-partial'
    $validateArgs += '--allow-partial'
}
Invoke-HiddenGuarded $python $aliasArgs `
    (Join-Path $logs 'aliases.log') (Join-Path $logs 'aliases.err')
$report = Join-Path $candidatePath $(if ($Smoke) { 'target-smoke-validation.json' } else { 'target-validation.json' })
if (-not (Test-Path -LiteralPath $report)) { $validateArgs += @('--report', (Quote-Arg $report)) }
Invoke-HiddenGuarded $python $validateArgs `
    (Join-Path $logs 'target-validate.log') (Join-Path $logs 'target-validate.err')
$validation = Get-Content -LiteralPath $report -Raw | ConvertFrom-Json
if ($validation.status -ne 'pass') { throw "Target validation did not pass: $report" }
if ($Smoke -and ($validation.uniqueRendersChecked -ne 2 -or $validation.nativeAliasesChecked -lt 2)) {
    throw "Two-slot target smoke did not validate both exact poses: $report"
}
if ($Full -and ($validation.uniqueRendersChecked -ne 944 -or $validation.nativeAliasesChecked -ne 2080)) {
    throw "Full target did not validate 944 unique poses and 2,080 native aliases: $report"
}
Write-Output "Hobilar Knight target validation PASS: $report"
Write-Output 'No game launch, atlas packing or installation was performed.'
