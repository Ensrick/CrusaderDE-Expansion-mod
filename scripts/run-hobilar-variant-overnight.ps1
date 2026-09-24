param([int]$MaxRetries = 30, [int]$MinFreeGB = 8)
# UNIT-05m/p unattended driver: review renders, then the full 8-variant bake. Both steps resume.
# When a step stops (SHCDE started, another Blender, low RAM), wait in the foreground until the
# machine is clear again (no game, no Blender, >= MinFreeGB free) and retry, up to MaxRetries.
$ErrorActionPreference = 'Stop'
$game = 'Stronghold Crusader Definitive Edition'
$attempt = 0
while ($true) {
    try {
        & (Join-Path $PSScriptRoot 'run-hobilar-variant-review-renders.ps1') -MinFreeGB $MinFreeGB
        & (Join-Path $PSScriptRoot 'run-hobilar-variant-bake.ps1') -MinFreeGB $MinFreeGB -WaitMinutesPerStep 240
        Write-Output ("{0:HH:mm:ss} OVERNIGHT_DONE" -f (Get-Date))
        break
    }
    catch {
        $attempt++
        Write-Output ("{0:HH:mm:ss} step stopped ({1}): {2}" -f (Get-Date), $attempt, $_.Exception.Message)
        if ($attempt -ge $MaxRetries) { throw }
        do {
            Start-Sleep -Seconds 30
            $free = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB
            $busy = (Get-Process -Name $game -ErrorAction SilentlyContinue) -or (Get-Process -Name 'blender' -ErrorAction SilentlyContinue)
        } while ($busy -or $free -lt $MinFreeGB)
        Start-Sleep -Seconds 60  # let a finishing headless run release its files
    }
}
