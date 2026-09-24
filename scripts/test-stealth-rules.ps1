<#
.SYNOPSIS
  STEALTH-01/02 offline test: no game launch, read-only.
.DESCRIPTION
  1. Compiles runtime/RangerStealthRules.cs with Add-Type and runs RangerStealthRules.SelfTest()
     (the same line the plugin logs at load: distance, bands, minimap 2x-Assassin parity, owner,
     reveal, live radii).
  2. If CrusaderDE.dll is present, hashes every hooked native function (RVA/length/SHA256 constants
     parsed from runtime/RangerStealthRuntime.cs) against the installed DLL's file image, so an RVA
     that no longer matches the game build fails here instead of silently disabling a hook in game.
  Prints one bounded line per step; exit 0 = pass, 1 = fail.
#>
param(
    [string]$GameDir = 'C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$failed = $false

Add-Type -Path (Join-Path $root 'runtime\RangerStealthRules.cs')
$line = [RangerPrototype.RangerStealthRules]::SelfTest()
Write-Output $line
if ($line -notmatch 'selftest PASS') { $failed = $true }

$dll = Join-Path $GameDir 'Stronghold Crusader Definitive Edition_Data\Plugins\x86_64\CrusaderDE.dll'
if (-not (Test-Path -LiteralPath $dll)) {
    Write-Output "RANGER_STEALTH fingerprints SKIP (no CrusaderDE.dll at $dll)"
} else {
    $bytes = [System.IO.File]::ReadAllBytes($dll)
    $pe = [BitConverter]::ToInt32($bytes, 0x3C)
    $sectionCount = [BitConverter]::ToUInt16($bytes, $pe + 6)
    $optionalSize = [BitConverter]::ToUInt16($bytes, $pe + 20)
    $sections = for ($i = 0; $i -lt $sectionCount; $i++) {
        $o = $pe + 24 + $optionalSize + 40 * $i
        [pscustomobject]@{ Va = [BitConverter]::ToUInt32($bytes, $o + 12); Size = [BitConverter]::ToUInt32($bytes, $o + 8); Raw = [BitConverter]::ToUInt32($bytes, $o + 20) }
    }
    $source = Get-Content -Raw -LiteralPath (Join-Path $root 'runtime\RangerStealthRuntime.cs')
    $sites = [regex]::Matches($source, 'const int (\w+)Rva = 0x([0-9A-Fa-f]+), \w+Length = 0x([0-9A-Fa-f]+);\s*private const string \w+Sha256 = "([0-9a-f]{64})"')
    $ok = 0; $bad = @()
    $sha = [System.Security.Cryptography.SHA256]::Create()
    foreach ($m in $sites) {
        $rva = [Convert]::ToInt32($m.Groups[2].Value, 16); $len = [Convert]::ToInt32($m.Groups[3].Value, 16)
        $s = $sections | Where-Object { $rva -ge $_.Va -and $rva -lt $_.Va + $_.Size } | Select-Object -First 1
        $hash = if ($s) { ([BitConverter]::ToString($sha.ComputeHash($bytes, [int]($s.Raw + $rva - $s.Va), $len)) -replace '-', '').ToLowerInvariant() } else { '' }
        if ($hash -eq $m.Groups[4].Value) { $ok++ } else { $bad += "$($m.Groups[1].Value)@0x$($m.Groups[2].Value)" }
    }
    if ($sites.Count -eq 0) { $bad += 'no sites parsed' }
    if ($bad.Count -eq 0) {
        Write-Output "RANGER_STEALTH fingerprints PASS $ok/$($sites.Count) against the installed CrusaderDE.dll"
    } else {
        $failed = $true
        Write-Output ("RANGER_STEALTH fingerprints FAIL $ok/$($sites.Count): " + (($bad | Select-Object -First 4) -join ' '))
    }
}
if ($failed) { exit 1 }
exit 0
