param(
    [Parameter(Mandatory = $true)][ValidatePattern('^[a-z0-9-]+$')][string]$Name,
    [string]$Candidate = 'output\sh2-hobilar\candidates\hobilar-knight-target-v2-20260923',
    [ValidateRange(8, 64)][int]$Samples = 24,
    [ValidateRange(15, 35)][double]$Elevation = 25
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$candidatePath = (Resolve-Path -LiteralPath $Candidate).Path
$candidateRoot = (Resolve-Path -LiteralPath (Join-Path $repo 'output\sh2-hobilar\candidates')).Path
if (-not $candidatePath.StartsWith($candidateRoot + [IO.Path]::DirectorySeparatorChar,
                                   [StringComparison]::OrdinalIgnoreCase)) {
    throw "Candidate must be under $candidateRoot"
}
if (-not (Test-Path -LiteralPath (Join-Path $candidatePath 'job.json') -PathType Leaf)) {
    throw "Missing frozen Hobilar job: $candidatePath"
}
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
if (Get-Process -ErrorAction SilentlyContinue |
        Where-Object { $_.ProcessName -eq 'Stronghold Crusader Definitive Edition' }) {
    throw 'SHCDE is running; flank-cloth preview refused.'
}
$out = Join-Path $repo "output\sh2-hobilar\flank-drape-proof-$Name"
if (Test-Path -LiteralPath $out) { throw "Preview output already exists: $out" }
$logs = Join-Path $repo 'output\sh2-hobilar\flank-drape-logs'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$stdout = Join-Path $logs "$Name.log"
$stderr = Join-Path $logs "$Name.err"
if ((Test-Path -LiteralPath $stdout) -or (Test-Path -LiteralPath $stderr)) {
    throw "Preview log name already exists: $Name"
}
$renderArgs = @('--background', '--factory-startup', '--threads', '2',
    '--python', 'scripts\render-hobilar-flank-drape-proof.py', '--',
    '--candidate', $candidatePath, '--out', $out,
    '--samples', "$Samples", '--elevation', "$Elevation")
$worker = Start-Process -FilePath $blender -ArgumentList $renderArgs -WorkingDirectory $repo `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
$worker.PriorityClass = 'BelowNormal'
try {
    while (-not $worker.HasExited) {
        Start-Sleep -Seconds 1
        if (Get-Process -ErrorAction SilentlyContinue |
                Where-Object { $_.ProcessName -eq 'Stronghold Crusader Definitive Edition' }) {
            Stop-Process -Id $worker.Id -ErrorAction SilentlyContinue
            throw 'SHCDE started; stopped only this hidden preview worker.'
        }
        $worker.Refresh()
    }
    if ($worker.ExitCode -ne 0) {
        throw "Flank preview failed with exit $($worker.ExitCode); inspect $stdout and $stderr"
    }
    $manifest = Join-Path $out 'manifest.json'
    if (-not (Test-Path -LiteralPath $manifest -PathType Leaf)) {
        throw "Preview worker exited without a manifest: $manifest"
    }
    Write-Output $manifest
}
finally { $worker.Dispose() }
