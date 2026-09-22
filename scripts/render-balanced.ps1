$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $root
$pythonLauncher = 'py'
$runDirectory = Join-Path $root 'output\followup-render-run'
New-Item -ItemType Directory -Path $runDirectory -Force | Out-Null
$running = @(Get-CimInstance Win32_Process -Filter "Name='blender.exe'" | Where-Object {
    $_.CommandLine -match '--background' -and $_.CommandLine -match 'output/ranger-balanced-raw'
})
if ($running.Count) { throw 'A balanced Ranger render is already running; do not duplicate it.' }
$renderArgs = @('--background','--threads','2','--python','render_ranger_refinement.py','--',
    '--output','output/ranger-balanced-raw',
    '--mapping','output/color-detail-review/ranger-smooth-visual-mapping.json',
    '--extra-plan','output/stab-recovery-review/recovery-visual-plan.json',
    '--reuse-geometry','output/ranger-final-raw/frames.json','--render-threads','2',
    '--samples','64','--no-denoise','--pixel-filter','.75','--lighting','balanced-v6',
    '--colour-texture','output/team-color-audit/proposals/ranger-neutral-cloth-512-shoulder20-cool.png',
    '--sword-profile','readable-v3','--resume')
$renderProcess = Start-Process -FilePath 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' `
    -ArgumentList $renderArgs -WorkingDirectory $root -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $runDirectory 'balanced-final-render.log') `
    -RedirectStandardError (Join-Path $runDirectory 'balanced-final-render.err') -PassThru
$renderProcess.PriorityClass = 'BelowNormal'
$renderProcess.Id | Set-Content -LiteralPath (Join-Path $runDirectory 'balanced-render.pid')
Write-Output "Hidden two-thread BelowNormal final render PID $($renderProcess.Id)"
$renderProcess.WaitForExit()
if ($renderProcess.ExitCode -ne 0) { throw 'Balanced render stopped or failed' }
& $pythonLauncher -3.13 finish_ranger_refinement.py --input output/ranger-balanced-raw --output output/ranger-balanced-frames
if ($LASTEXITCODE -ne 0) { throw 'Balanced finisher failed' }
& $pythonLauncher -3.13 pack_ranger_atlas.py --input output/ranger-balanced-frames --output output/ranger-atlas-balanced --mapping output/color-detail-review/ranger-smooth-visual-mapping.json --pixels-per-unit 82
if ($LASTEXITCODE -ne 0) { throw 'Balanced packer failed' }
& $pythonLauncher -3.13 validate_ranger_refinement.py --input output/ranger-balanced-frames --atlas output/ranger-atlas-balanced --mapping output/color-detail-review/ranger-smooth-visual-mapping.json
if ($LASTEXITCODE -ne 0) { throw 'Balanced atlas validation failed' }
& $pythonLauncher -3.13 validate_ranger_colour.py --input output/ranger-balanced-raw --finished output/ranger-balanced-frames --atlas output/ranger-atlas-balanced --allow-blade-refinement
if ($LASTEXITCODE -ne 0) { throw 'Balanced color/geometry validation failed' }
Write-Output 'Balanced atlas rendered, packed and validated; nothing installed.'
