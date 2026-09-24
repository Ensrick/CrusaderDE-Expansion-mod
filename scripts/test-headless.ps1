param(
    [string]$GamePath = 'C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition',
    [int]$TimeoutSeconds = 90,
    [switch]$Editor,
    [switch]$HobilarEditor,
    [switch]$EditorUi,
    [switch]$Recruitment,
    [switch]$HobilarRecruitment,
    [switch]$DeathOnly,
    [switch]$NativeControl,
    [switch]$NoGraphics,
    [switch]$PacingExperiment,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
if ($NativeControl) { $Recruitment = $true }
if ($DeathOnly) { $Recruitment = $true }
if ($HobilarEditor -and ($Editor -or $EditorUi -or $Recruitment -or $HobilarRecruitment -or $DeathOnly -or $NativeControl)) {
    throw 'Choose -HobilarEditor by itself for the isolated editor identity and save/load audit.'
}
if ($Editor -and $Recruitment) { throw 'Choose either -Editor or -Recruitment for an isolated test run.' }
if ($EditorUi -and ($Editor -or $Recruitment)) { throw 'Choose -EditorUi by itself for the isolated editor UI QA layer.' }
if ($HobilarRecruitment -and ($Editor -or $EditorUi -or $Recruitment -or $DeathOnly -or $NativeControl)) {
    throw 'Choose -HobilarRecruitment by itself for the isolated stable-free Hobilar recruitment audit.'
}
if ($EditorUi) {
    throw '-EditorUi has no matching plugin test driver; refusing an initialization-only false PASS.'
}
if ($HobilarRecruitment -and -not $PSBoundParameters.ContainsKey('TimeoutSeconds')) {
    # The stable-free fixture builds a freebuild map and waits for a ready peasant.
    $TimeoutSeconds = 540
}
if (($Editor -or $HobilarEditor) -and -not $PSBoundParameters.ContainsKey('TimeoutSeconds')) {
    # Stock sprite loading, editor save/load, and the optional combat audit can exceed 90s.
    $TimeoutSeconds = 210
}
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
# Preserve whatever is already in the live BepInEx log BEFORE launching. The game truncates it
# on every start, so a test run destroys the user's last play-session evidence - which is how a
# real windowed hook failure nearly got lost. Unity's own Player.log survives because this
# runner redirects it with -logFile, so keep a dated copy of that too.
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
# Steam receives Unity's headless options directly. There is no normal-window fallback,
# no keyboard/mouse automation, no focus/minimize calls, and no display-setting edits.
$launchArgs = @('-silent', '-applaunch', '3024040', '-batchmode', '-nosound',
    '-silent-crashes', '-ranger-smoke-test', '-ranger-smoke-result', ('"' + $resultPath + '"'), '-logFile', ('"' + $unityLog + '"'))
# Noesis/SE can require a graphics device even when Unity displays no window.
if ($NoGraphics) { $launchArgs += '-nographics' }
if ($Editor) { $launchArgs += '-ranger-editor-test' }
if ($HobilarEditor) { $launchArgs += '-hobilar-editor-test' }
if ($EditorUi) { $launchArgs += '-ranger-editor-ui-test' }
if ($Recruitment) { $launchArgs += '-ranger-recruitment-test' }
if ($HobilarRecruitment) { $launchArgs += '-hobilar-recruitment-test' }
if ($DeathOnly) { $launchArgs += '-ranger-death-only' }
if ($NativeControl) { $launchArgs += '-ranger-native-control' }
# SE-01. The plugin's pacing probe logs RANGER_TICK_PACING every 5s in every headless mode; this
# switch additionally steps through its logged mitigation phases (A: re-apply the configured
# engine rate, B: lift the 30 FPS render cap, C: restore it) once a map is running.
if ($PacingExperiment) { $launchArgs += '-ranger-pacing-experiment' }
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
                Where-Object { $_.CommandLine -match '-ranger-smoke-test' -and $_.CommandLine -match '-batchmode' -and
                    $_.CommandLine -match [regex]::Escape($resultPath) })
            if ($candidates.Count -eq 1) {
                $ownedProcess = Get-Process -Id $candidates[0].ProcessId
                # Leave foreground work ahead of this owned background test in CPU scheduling.
                $ownedProcess.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal
            }
        }
        if (Test-Path -LiteralPath $resultPath) {
            $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
            if ($HobilarEditor -and $result.scope -ne 'hobilar-editor-identity-save-load') {
                throw ('Hobilar editor audit returned the wrong scope: ' + $result.scope + '. Result: ' + $resultPath)
            }
            if ($result.pass -and $result.batchMode) {
                if ($HobilarRecruitment -and $result.scope -ne 'hobilar-stable-free-recruitment') {
                    throw ('Hobilar audit returned the wrong scope: ' + $result.scope + '. Result: ' + $resultPath)
                }
                if ($Editor -and $result.scope -ne 'editor-integration-combat') {
                    throw ('Editor audit returned the wrong scope: ' + $result.scope + '. Result: ' + $resultPath)
                }
                Write-Output ('PASS: ' + $result.scope + '. Result: ' + $resultPath)
                exit 0
            }
            throw ('Headless test failed: ' + $result.details + '. Result: ' + $resultPath)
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
    throw ('Headless test timed out; no normal-window fallback. Log: ' + $unityLog)
}
finally {
    # Only the specifically identified test PID belongs to this runner.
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
    # SE-01. SE 2.8.0's native crash handler writes a ~188 MB minidump plus a .log for EVERY access
    # violation, and every managed NullReferenceException starts as one. A run that leaves many pairs
    # behind spent ~1s per pair on the Unity main thread, which starves the native engine (three ticks
    # per frame at most) and times out every stage. The plugin's RANGER_BATCH_GUARD removes the known
    # per-frame source; this report is the tripwire for a new one. SE trims the folder to
    # MaxNativeCrashDumpFiles on its next start; nothing is deleted here.
    $dumpDir = Join-Path $GamePath 'BepInEx\crashdumps'
    if (Test-Path -LiteralPath $dumpDir) {
        $dumps = @(Get-ChildItem -LiteralPath $dumpDir -File | Where-Object { $_.LastWriteTime -ge $launchedAt })
        if ($dumps.Count -gt 0) {
            $dumpMB = [math]::Round(($dumps | Measure-Object Length -Sum).Sum / 1MB)
            $note = ('SE crash handler wrote {0} file(s) ({1} MB) during this run: {2}' -f $dumps.Count, $dumpMB, $dumpDir)
            if ($dumps.Count -gt 10) { Write-Warning ($note + '. That many means a per-frame exception is starving the engine (SE-01).') }
            else { Write-Output $note }
        }
    }
}
