param([string]$GamePath = 'C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
if (Get-Process -Name 'Stronghold Crusader Definitive Edition' -ErrorAction SilentlyContinue) {
    throw 'The game is running. This script will not close it or change its files.'
}
$baselineDll = Join-Path $GamePath 'BepInEx\plugins\RangerPrototype\RangerPrototype.dll'
$expectedHash = '0F8A60D8F40CA10A019221D5CF6A938BABEE14F8307A7C439957265B7F25721D'
if ((Get-FileHash -LiteralPath $baselineDll -Algorithm SHA256).Hash -ne $expectedHash) {
    throw 'This isolated editor QA layer requires the exact previously accepted Ranger build.'
}
& dotnet build (Join-Path $projectRoot 'editor-ui-qa\RangerEditorUiQA.csproj') -c Release -v minimal
if ($LASTEXITCODE -ne 0) { throw 'Editor UI build failed; nothing installed.' }
$destination = Join-Path $GamePath 'BepInEx\plugins\RangerEditorUiQA'
New-Item -ItemType Directory -Path $destination -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $projectRoot 'editor-ui-qa\bin\Release\net481\RangerEditorUiQA.dll') -Destination $destination
Copy-Item -LiteralPath (Join-Path $projectRoot 'editor-ui-qa\info.json') -Destination $destination
if ((Get-FileHash -LiteralPath $baselineDll -Algorithm SHA256).Hash -ne $expectedHash) { throw 'Unexpected baseline DLL change.' }
Write-Output 'Installed the isolated editor UI layer. Ranger core, artwork, audio, Barracks recruitment, AI and stats are unchanged.'
