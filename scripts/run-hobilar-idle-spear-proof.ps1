param(
    [Parameter(Mandatory = $true)][ValidatePattern('^[a-z0-9-]+$')][string]$Name,
    [ValidateRange(55, 70)][double]$Angle = 62,
    [ValidateRange(8, 32)][int]$Samples = 16
)

$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) {
    throw 'Use PowerShell 7 for the guarded hidden Blender runner.'
}
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
if (-not (Test-Path -LiteralPath $blender -PathType Leaf)) { throw "Missing Blender: $blender" }
if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
    throw 'SHCDE is running; defer the offline idle-spear proof.'
}
& py -3.13 -c 'import PIL'
if ($LASTEXITCODE -ne 0) { throw 'Python 3.13 Pillow is required for the proof sheet.' }
$out = Join-Path $repo "output\sh2-hobilar\idle-spear-proof-$Name"
if (Test-Path -LiteralPath $out) { throw "Proof output already exists: $out" }
$logs = Join-Path $repo 'output\sh2-hobilar\idle-spear-proof-logs'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$stdout = Join-Path $logs "$Name.log"
$stderr = Join-Path $logs "$Name.err"
if ((Test-Path -LiteralPath $stdout) -or (Test-Path -LiteralPath $stderr)) {
    throw "Proof log name already exists: $Name"
}
function Quote-Arg([string]$value) {
    if ($value.Contains('"')) { throw 'Unsupported quote in path argument.' }
    return '"' + $value + '"'
}
$renderArgs = @('--background', '--factory-startup', '--threads', '2', '--python-exit-code', '1',
    '--python', 'scripts\render-hobilar-idle-spear-proof.py', '--',
    '--out', (Quote-Arg $out), '--angle', ([string]$Angle), '--samples', ([string]$Samples))
$worker = Start-Process -FilePath $blender -ArgumentList $renderArgs -WorkingDirectory $repo `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
try {
    $worker.PriorityClass = 'BelowNormal'
    while (-not $worker.WaitForExit(1000)) {
        if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
            Stop-Process -Id $worker.Id -Force -ErrorAction SilentlyContinue
            throw 'SHCDE started; stopped only the hidden idle-spear proof worker.'
        }
    }
    $worker.WaitForExit()
    $worker.Refresh()
    if ($null -eq $worker.ExitCode -or $worker.ExitCode -ne 0) {
        throw "Idle-spear Blender exit $($worker.ExitCode); inspect $stdout and $stderr"
    }
}
finally { $worker.Dispose() }
$manifest = Join-Path $out 'manifest.json'
if (-not (Test-Path -LiteralPath $manifest -PathType Leaf)) {
    throw "Idle-spear manifest missing; inspect $stdout and $stderr"
}
Write-Output "Hobilar upright-idle proof: $manifest"
