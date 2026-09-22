param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Edited', 'Angle15')]
    [string]$Candidate,
    [string]$GamePath = 'C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$gameProcess = 'Stronghold Crusader Definitive Edition'
if (Get-Process -Name $gameProcess -ErrorAction SilentlyContinue) {
    throw 'Close the game before changing Ranger portrait art; this script will not touch a running game.'
}
$assets = Join-Path $GamePath 'BepInEx\plugins\RangerPrototype\Assets'
$installedInfo = Join-Path $GamePath 'BepInEx\plugins\RangerPrototype\info.json'
if (!(Test-Path -LiteralPath $installedInfo)) { throw 'RangerPrototype installation is missing.' }
$info = Get-Content -LiteralPath $installedInfo -Raw | ConvertFrom-Json
if ($info.Version -ne '0.2.5') { throw "Expected the reviewed GUI build 0.2.5, found $($info.Version)." }
$candidates = @{
    Edited = @('ranger-user-barracks.png', 'ranger-user-barracks-hover.png')
    Angle15 = @('ranger-15deg-barracks.png', 'ranger-15deg-barracks-hover.png')
}
$sources = @($candidates[$Candidate] | ForEach-Object { Join-Path $root (Join-Path 'output\ranger-user-icon' $_) })
$targets = @(@('ranger-barracks-fullbody.png', 'ranger-barracks-fullbody-hover.png') |
    ForEach-Object { Join-Path $assets $_ })
foreach ($path in $sources + $targets) {
    if (!(Test-Path -LiteralPath $path)) { throw "Required art file is missing: $path" }
}
$expected = @(
    '31CFD5CA670BAC24D4FAABD4A7678C6F6423BA7C6F1ECCC50B4AB5087DEEE65C',
    '4402901EBD2355350504F617694F2E7E1D786FA7DCBC411F6D3E99E0AC1815DF'
)
for ($index = 0; $index -lt $targets.Count; $index++) {
    if ((Get-FileHash -LiteralPath $targets[$index] -Algorithm SHA256).Hash -ne $expected[$index]) {
        throw "Installed Ranger icon differs from the reviewed 0.2.5 baseline: $($targets[$index])"
    }
}
if (Get-Process -Name $gameProcess -ErrorAction SilentlyContinue) {
    throw 'The game opened during verification; nothing changed.'
}
$backup = Join-Path $root ('output\pre-ranger-icon-qa-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $backup | Out-Null
for ($index = 0; $index -lt $targets.Count; $index++) {
    Copy-Item -LiteralPath $targets[$index] -Destination (Join-Path $backup (Split-Path $targets[$index] -Leaf))
    if ((Get-FileHash -LiteralPath $targets[$index] -Algorithm SHA256).Hash -ne
        (Get-FileHash -LiteralPath (Join-Path $backup (Split-Path $targets[$index] -Leaf)) -Algorithm SHA256).Hash) {
        throw 'Icon backup verification failed; nothing installed.'
    }
}
for ($index = 0; $index -lt $targets.Count; $index++) {
    Copy-Item -LiteralPath $sources[$index] -Destination $targets[$index]
    if ((Get-FileHash -LiteralPath $sources[$index] -Algorithm SHA256).Hash -ne
        (Get-FileHash -LiteralPath $targets[$index] -Algorithm SHA256).Hash) {
        throw "Installed icon verification failed: $($targets[$index])"
    }
}
$manifest = [pscustomobject]@{
    candidate = $Candidate
    version = $info.Version
    backup = $backup
    normalSha256 = (Get-FileHash -LiteralPath $targets[0] -Algorithm SHA256).Hash
    hoverSha256 = (Get-FileHash -LiteralPath $targets[1] -Algorithm SHA256).Hash
    worldArtChanged = $false
    dllChanged = $false
}
$manifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $root 'output\ranger-icon-installed-choice.json') -Encoding utf8
Write-Output ("Installed Ranger icon candidate $Candidate. Backup: $backup")
