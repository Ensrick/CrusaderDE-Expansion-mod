<#
.SYNOPSIS
  AI-06 headless stage: AI lords' own Archer purchases converted into Rangers (scope
  'ai-carrier-conversion'). Separate runner on purpose: scripts/test-headless.ps1 is the SE-01
  harness under repair and is not edited by this stage.

.DESCRIPTION
  Same safety contract as test-headless.ps1: refuses an existing game, Steam must already run, the
  BepInEx console must be off, hidden batch launch, only the specifically identified test PID is
  ever stopped. The plugin's "-ranger-ai-conversion-test" driver starts a stock skirmish against
  Richard and Rat with an in-process policy override (Ranger share 0.5 for both, [AI] cfg not
  needed), waits for one exact converted AI Ranger (paid, tagged, transformed) beside one ordinary
  AI Archer purchase, and writes the result JSON. Needs the build with the stage INSTALLED.
#>
param(
    [string]$GamePath = 'C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition',
    [int]$TimeoutSeconds = 540,
    [switch]$NoGraphics,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
$expectedScope = 'ai-carrier-conversion'
$processName = 'Stronghold Crusader Definitive Edition'
if (Get-Process -Name $processName -ErrorAction SilentlyContinue) {
    throw 'SHCDE is already running. This test will not attach to, close, or change an existing game.'
}
$steamPath = (Get-ItemProperty -LiteralPath 'HKCU:\Software\Valve\Steam' -Name SteamPath).SteamPath
$steamExe = Join-Path $steamPath 'steam.exe'
if (-not (Get-Process -Name steam -ErrorAction SilentlyContinue)) {
    throw 'Steam must already be running; this runner will not open its login interface.'
}
$bepConfig = Get-Content -LiteralPath (Join-Path $GamePath 'BepInEx\config\BepInEx.cfg') -Raw
$consoleSection = [regex]::Match($bepConfig, '(?ms)^\[Logging\.Console\]\s*\r?\n(?<body>(?:(?!^\[).)*)').Groups['body'].Value
if ($consoleSection -notmatch '(?m)^Enabled\s*=\s*false\s*$') {
    throw 'BepInEx console is not confirmed disabled. Refusing a potentially visible launch.'
}
$logs = Join-Path (Split-Path $PSScriptRoot -Parent) 'output\headless-tests'
New-Item -ItemType Directory -Path $logs -Force | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
# Keep the user's last play-session evidence: the game truncates the live log on every start.
$sessions = Join-Path (Split-Path $PSScriptRoot -Parent) 'output\play-sessions'
New-Item -ItemType Directory -Path $sessions -Force | Out-Null
$liveBepLog = Join-Path $GamePath 'BepInEx\LogOutput.log'
if (Test-Path -LiteralPath $liveBepLog) {
    $kept = Join-Path $sessions ((Get-Item $liveBepLog).LastWriteTime.ToString('yyyyMMdd-HHmmss') + '-bepinex.log')
    if (-not (Test-Path -LiteralPath $kept)) { Copy-Item -LiteralPath $liveBepLog -Destination $kept }
}
$playerLog = Join-Path $env:USERPROFILE 'AppData\LocalLow\Firefly Studios\Stronghold Crusader Definitive Edition\Player.log'
if (Test-Path -LiteralPath $playerLog) {
    $kept = Join-Path $sessions ((Get-Item $playerLog).LastWriteTime.ToString('yyyyMMdd-HHmmss') + '-player.log')
    if (-not (Test-Path -LiteralPath $kept)) { Copy-Item -LiteralPath $playerLog -Destination $kept }
}
$unityLog = Join-Path $logs ($stamp + '-unity.log')
$resultPath = Join-Path $logs ($stamp + '-result.json')
$launchArgs = @('-silent', '-applaunch', '3024040', '-batchmode', '-nosound',
    '-silent-crashes', '-ranger-smoke-test', '-ranger-smoke-result', ('"' + $resultPath + '"'), '-logFile', ('"' + $unityLog + '"'),
    '-ranger-ai-conversion-test')
if ($NoGraphics) { $launchArgs += '-nographics' }
if ($DryRun) {
    Write-Output ($steamExe + ' ' + ($launchArgs -join ' '))
    exit 0
}
$launchedAt = Get-Date
$ownedProcess = $null
try {
    Start-Process -FilePath $steamExe -ArgumentList $launchArgs -WindowStyle Hidden | Out-Null
    $deadline = $launchedAt.AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (-not $ownedProcess) {
            $candidates = @(Get-CimInstance Win32_Process -Filter "Name='Stronghold Crusader Definitive Edition.exe'" |
                Where-Object { $_.CommandLine -match '-ranger-ai-conversion-test' -and $_.CommandLine -match '-batchmode' -and
                    $_.CommandLine -match [regex]::Escape($resultPath) })
            if ($candidates.Count -eq 1) {
                $ownedProcess = Get-Process -Id $candidates[0].ProcessId
                $ownedProcess.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal
            }
        }
        if (Test-Path -LiteralPath $resultPath) {
            $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
            if ($result.scope -ne $expectedScope) {
                throw ('AI conversion stage returned the wrong scope: ' + $result.scope + '. Result: ' + $resultPath)
            }
            if ($result.pass -and $result.batchMode) {
                Write-Output ('PASS: ' + $result.scope + '. Result: ' + $resultPath)
                exit 0
            }
            throw ('Headless AI conversion stage failed: ' + $result.details + '. Result: ' + $resultPath)
        }
        if ($ownedProcess) {
            $ownedProcess.Refresh()
            if ($ownedProcess.HasExited) { throw ('Headless game exited before PASS. Log: ' + $unityLog) }
            if ($ownedProcess.MainWindowHandle -ne [IntPtr]::Zero) {
                throw 'Headless test unexpectedly created a main window; stopping this test process.'
            }
        }
        Start-Sleep -Milliseconds 500
    }
    throw ('Headless AI conversion stage timed out; no normal-window fallback. Log: ' + $unityLog)
}
finally {
    if ($ownedProcess) {
        $ownedProcess.Refresh()
        if (-not $ownedProcess.HasExited) { $null = $ownedProcess.WaitForExit(5000) }
        $ownedProcess.Refresh()
        if (-not $ownedProcess.HasExited) { Stop-Process -Id $ownedProcess.Id -Force }
    }
    $bepLog = Join-Path $GamePath 'BepInEx\LogOutput.log'
    if (Test-Path -LiteralPath $bepLog) {
        Copy-Item -LiteralPath $bepLog -Destination (Join-Path $logs ($stamp + '-bepinex.log'))
    }
}
