param(
    [Parameter(Mandatory = $true)][string]$Candidate,
    [Parameter(Mandatory = $true)][string]$ArtQaFile,
    [string]$Plan = '',
    [int]$Samples = 64,
    [switch]$Execute,
    [switch]$Resume
)

$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) {
    throw 'Use PowerShell 7: pwsh -NoProfile -File scripts\run-hobilar-knight-target-v2.ps1 ...'
}
$repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$gameProcessName = 'Stronghold Crusader Definitive Edition'
if (-not $Plan) {
    $Plan = Join-Path $repository 'output\sh2-hobilar\knight-target-plan-20260922-camera-orbit-corrected.json'
}
$planPath = (Resolve-Path -LiteralPath $Plan).Path
$artQaPath = (Resolve-Path -LiteralPath $ArtQaFile).Path
$candidatePath = [System.IO.Path]::GetFullPath($Candidate)
if ($Resume -and -not $Execute) { throw '-Resume requires -Execute.' }
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }

function Quote-Arg([string]$value) {
    if ($value.Contains('"')) { throw 'A path or argument contains an unsupported quote.' }
    return '"' + $value + '"'
}

$prepareArgs = @(
    '-3.13', (Join-Path $PSScriptRoot 'prepare-hobilar-knight-target-v2.py'),
    '--plan', $planPath, '--candidate', $candidatePath,
    '--art-qa', $artQaPath, '--samples', "$Samples", '--mode', 'full'
)
if ($Execute) {
    if (Get-Process -Name $gameProcessName -ErrorAction SilentlyContinue) {
        throw 'SHCDE is running; refusing v2 target bake.'
    }
    $prepareArgs += '--execute'
    if ($Resume) { $prepareArgs += '--resume' }
}
& py @prepareArgs
if ($LASTEXITCODE -ne 0) { throw 'Hobilar v2 job preparation failed.' }
if (-not $Execute) { return }

$logs = Join-Path $candidatePath 'logs'
New-Item -ItemType Directory -Path $logs -Force | Out-Null
$python = (Get-Command py).Source

function Invoke-HiddenGuarded([string]$file, [string[]]$arguments, [string]$log, [string]$err) {
    if (Get-Process -Name $gameProcessName -ErrorAction SilentlyContinue) {
        throw 'SHCDE started; refusing the next v2 target step.'
    }
    $process = Start-Process -FilePath $file -ArgumentList $arguments `
        -WorkingDirectory $repository -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput $log -RedirectStandardError $err
    try {
        $process.PriorityClass = 'BelowNormal'
        while (-not $process.WaitForExit(5000)) {
            if (Get-Process -Name $gameProcessName -ErrorAction SilentlyContinue) {
                Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
                throw 'SHCDE started; stopped only this hidden v2 worker. Resume later.'
            }
        }
        $process.WaitForExit()
        $process.Refresh()
        if (-not $process.HasExited) { throw "V2 worker did not exit cleanly. See $err" }
        $exitCode = $process.ExitCode
        Write-Output "V2 worker exit code: $exitCode"
        if ($null -eq $exitCode -or $exitCode -ne 0) {
            throw "V2 worker failed with exit code $exitCode. See $err"
        }
    }
    finally { $process.Dispose() }
}

$targetPlan = Get-Content -LiteralPath $planPath -Raw | ConvertFrom-Json
$actions = @($targetPlan.records | Select-Object -ExpandProperty donorClip -Unique)
if ($actions.Count -ne 5) { throw "Expected exactly five Knight target actions; got $($actions.Count)" }
foreach ($action in $actions) {
    $blenderArgs = @(
        '--background', '--factory-startup', '--threads', '2', '--python-exit-code', '1',
        '--python', 'scripts\render-hobilar-knight-target-v2.py', '--',
        '--candidate', (Quote-Arg $candidatePath), '--action', $action
    )
    Invoke-HiddenGuarded $blender $blenderArgs `
        (Join-Path $logs "$action-blender.log") (Join-Path $logs "$action-blender.err")
    $finishArgs = @(
        '-3.13', 'scripts\finish-hobilar-knight-target.py',
        '--candidate', (Quote-Arg $candidatePath), '--action', $action
    )
    Invoke-HiddenGuarded $python $finishArgs `
        (Join-Path $logs "$action-finish.log") (Join-Path $logs "$action-finish.err")
    Write-Output "Finished v2 exact target action: $action"
}

$aliasArgs = @('-3.13', 'scripts\build-hobilar-knight-aliases.py', (Quote-Arg $candidatePath))
$validateArgs = @('-3.13', 'scripts\validate-hobilar-knight-target.py', (Quote-Arg $candidatePath))
Invoke-HiddenGuarded $python $aliasArgs `
    (Join-Path $logs 'aliases.log') (Join-Path $logs 'aliases.err')
$report = Join-Path $candidatePath 'target-validation.json'
if (-not (Test-Path -LiteralPath $report)) { $validateArgs += @('--report', (Quote-Arg $report)) }
Invoke-HiddenGuarded $python $validateArgs `
    (Join-Path $logs 'target-validate.log') (Join-Path $logs 'target-validate.err')
$validation = Get-Content -LiteralPath $report -Raw | ConvertFrom-Json
if ($validation.status -ne 'pass' -or $validation.uniqueRendersChecked -ne 944 -or
    $validation.nativeAliasesChecked -ne 2080) {
    throw "V2 target validation did not pass all 944/2,080: $report"
}
$v2Args = @('-3.13', 'scripts\validate-hobilar-knight-target-v2.py', (Quote-Arg $candidatePath))
Invoke-HiddenGuarded $python $v2Args `
    (Join-Path $logs 'v2-art-validate.log') (Join-Path $logs 'v2-art-validate.err')
$v2Report = Join-Path $candidatePath 'v2-art-validation.json'
$v2Validation = Get-Content -LiteralPath $v2Report -Raw | ConvertFrom-Json
if ($v2Validation.status -ne 'pass' -or $v2Validation.uniqueRendersChecked -ne 944) {
    throw "V2 art validation did not pass: $v2Report"
}
Write-Output "Hobilar v2 target validation PASS: $report and $v2Report"
Write-Output 'No game launch or installation was performed.'
