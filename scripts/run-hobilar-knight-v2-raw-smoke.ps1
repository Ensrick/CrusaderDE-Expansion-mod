param([Parameter(Mandatory = $true)][string]$Candidate)

$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) { throw 'Use pwsh 7 for guarded Blender execution.' }
$repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$candidatePath = (Resolve-Path -LiteralPath $Candidate).Path
$job = Get-Content -LiteralPath (Join-Path $candidatePath 'job.json') -Raw | ConvertFrom-Json
if ($job.artVariant -ne 'hobilar-v2-white-cross-tip-banner' -or $job.mode -ne 'full') {
    throw 'Expected frozen full v2 target job.'
}
$keys = [string]::Join(',', [string[]]$job.smokeRenderKeys)
if (([string[]]$job.smokeRenderKeys).Count -ne 2) { throw 'Expected exactly two frozen smoke keys.' }
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
    throw 'SHCDE is running; defer bounded v2 target smoke.'
}
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
$logs = Join-Path $candidatePath 'logs'
New-Item -ItemType Directory -Path $logs -Force | Out-Null
if ($candidatePath.Contains('"')) { throw 'Unsupported quote in candidate path.' }
$args = @('--background', '--factory-startup', '--threads', '2', '--python-exit-code', '1',
    '--python', 'scripts\render-hobilar-knight-target-v2.py', '--',
    '--candidate', ('"' + $candidatePath + '"'), '--action', 'lc_walk', '--keys', $keys)
$log = Join-Path $logs 'v2-raw-smoke-blender.log'
$err = Join-Path $logs 'v2-raw-smoke-blender.err'
$worker = Start-Process -FilePath $blender -ArgumentList $args -WorkingDirectory $repository `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $log -RedirectStandardError $err
try {
    $worker.PriorityClass = 'BelowNormal'
    while (-not $worker.WaitForExit(5000)) {
        if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
            Stop-Process -Id $worker.Id -Force -ErrorAction SilentlyContinue
            throw 'SHCDE started; stopped only the hidden two-key v2 smoke.'
        }
    }
    $worker.WaitForExit()
    $worker.Refresh()
    if (-not $worker.HasExited -or $null -eq $worker.ExitCode -or $worker.ExitCode -ne 0) {
        throw "V2 raw smoke failed ($($worker.ExitCode)); see $err"
    }
}
finally { $worker.Dispose() }
foreach ($key in [string[]]$job.smokeRenderKeys) {
    if (-not (Test-Path -LiteralPath (Join-Path $candidatePath "raw\meta\$key.json") -PathType Leaf)) {
        throw "Missing bounded v2 raw smoke key: $key"
    }
}
Write-Output "V2 raw smoke PASS: $keys"
