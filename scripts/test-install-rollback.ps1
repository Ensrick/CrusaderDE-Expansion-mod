<#
.SYNOPSIS
  Offline fixture for the installer's file-copy transaction. Does not build or launch SHCDE.
#>
$ErrorActionPreference = 'Stop'
$installer = Join-Path $PSScriptRoot 'install.ps1'
$tokens = $null
$parseErrors = $null
$syntax = [System.Management.Automation.Language.Parser]::ParseFile(
    $installer, [ref]$tokens, [ref]$parseErrors)
if ($parseErrors.Count -gt 0) { throw "Installer has PowerShell syntax errors: $parseErrors" }
$copyFunction = $syntax.Find({ param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
    $node.Name -eq 'Invoke-InstallFileCopy'
}, $true)
if ($null -eq $copyFunction) { throw 'Installer copy transaction function is missing.' }
Invoke-Expression $copyFunction.Extent.Text
function Get-Sha([string]$path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash }
function Assert([bool]$condition, [string]$message) { if (-not $condition) { throw $message } }

$fixture = Join-Path ([IO.Path]::GetTempPath()) ('hobilar-install-rollback-' + [guid]::NewGuid().ToString('N'))
$sourceDir = Join-Path $fixture 'source'
$destination = Join-Path $fixture 'installed'
$hobilarDir = Join-Path $destination 'HobilarAtlas'
$backupDir = Join-Path $fixture 'backup'
$oldDll = Join-Path $destination 'RangerPrototype.dll'
$newDll = Join-Path $sourceDir 'RangerPrototype.dll'
$newAtlas = Join-Path $sourceDir 'atlas.json'
$installedAtlas = Join-Path $hobilarDir 'atlas.json'
$extra = Join-Path $destination 'existing-extra.txt'
$backedUpDll = Join-Path $backupDir 'RangerPrototype.dll'
$fixtureFiles = @($oldDll, $newDll, $newAtlas, $installedAtlas, $extra, $backedUpDll)

try {
    foreach ($directory in @($sourceDir, $destination, $hobilarDir, $backupDir)) {
        New-Item -ItemType Directory -Path $directory -Force | Out-Null
    }
    [IO.File]::WriteAllText($oldDll, 'approved Ranger 0.8.4')
    [IO.File]::WriteAllText($newDll, 'proposed Ranger plus Hobilar')
    [IO.File]::WriteAllText($newAtlas, 'validated Hobilar atlas fixture')
    [IO.File]::WriteAllText($extra, 'pre-existing extra must survive')
    Copy-Item -LiteralPath $oldDll -Destination $backedUpDll
    $oldHash = Get-Sha $oldDll
    $extraHash = Get-Sha $extra
    $plan = @(
        [pscustomobject]@{ relativePath = 'RangerPrototype.dll'; source = $newDll;
            sha256 = (Get-Sha $newDll); state = 'changed' },
        [pscustomobject]@{ relativePath = 'HobilarAtlas\atlas.json'; source = $newAtlas;
            sha256 = 'intentional-verification-failure'; state = 'new' }
    )
    $backedUp = @([pscustomobject]@{ relativePath = 'RangerPrototype.dll'; sha256 = $oldHash })

    $rejected = $false
    try { Invoke-InstallFileCopy $plan $destination $backupDir $backedUp }
    catch {
        $rejected = $true
        Assert ($_.Exception.Message -match 'Installed file verification failed') 'Expected post-copy verification failure.'
    }
    Assert $rejected 'A failed new Hobilar file unexpectedly passed.'
    Assert ((Get-Sha $oldDll) -eq $oldHash) 'The approved DLL was not restored.'
    Assert (-not (Test-Path -LiteralPath $installedAtlas)) 'A new Hobilar file remained after failure.'
    Assert ((Get-Sha $extra) -eq $extraHash) 'A pre-existing extra was changed.'

    # The target was absent when planned, but appeared before the copy. It must remain untouched.
    [IO.File]::WriteAllText($installedAtlas, 'late owner file')
    $lateHash = Get-Sha $installedAtlas
    $plan[1].sha256 = Get-Sha $newAtlas
    $rejected = $false
    try { Invoke-InstallFileCopy $plan $destination $backupDir $backedUp }
    catch {
        $rejected = $true
        Assert ($_.Exception.Message -match 'appeared after planning') 'Expected late-target refusal.'
    }
    Assert $rejected 'A late-arriving target was overwritten.'
    Assert ((Get-Sha $oldDll) -eq $oldHash) 'The approved DLL was not restored after late-target refusal.'
    Assert ((Get-Sha $installedAtlas) -eq $lateHash) 'The late-arriving target was changed or removed.'
    Assert ((Get-Sha $extra) -eq $extraHash) 'A pre-existing extra was changed after late-target refusal.'

    Remove-Item -LiteralPath $installedAtlas -Force
    Invoke-InstallFileCopy $plan $destination $backupDir $backedUp
    Assert ((Get-Sha $oldDll) -eq (Get-Sha $newDll)) 'Successful copy did not install the new DLL.'
    Assert ((Get-Sha $installedAtlas) -eq (Get-Sha $newAtlas)) 'Successful copy did not install the new atlas.'
    Assert ((Get-Sha $extra) -eq $extraHash) 'Successful copy changed a pre-existing extra.'
    Write-Output 'PASS: failed copy restores the old DLL, removes only new files, preserves extras and late targets; successful copy still works.'
}
finally {
    # All test paths were created under one unique temp directory. Remove files individually;
    # no recursive delete is needed or permitted by this repository's operating rules.
    foreach ($file in $fixtureFiles) {
        if (Test-Path -LiteralPath $file -PathType Leaf) { Remove-Item -LiteralPath $file -Force }
    }
    foreach ($directory in @($hobilarDir, $sourceDir, $destination, $backupDir, $fixture)) {
        if ((Test-Path -LiteralPath $directory -PathType Container) -and
            @(Get-ChildItem -LiteralPath $directory -Force).Count -eq 0) {
            Remove-Item -LiteralPath $directory
        }
    }
}
