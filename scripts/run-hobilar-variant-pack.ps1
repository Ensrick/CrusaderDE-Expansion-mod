param(
    [string]$SharedName = 'hobilar-variants-v5-shared-v1',
    [switch]$AllowPlainAlphaReport
)
# UNIT-05m/p after the 8-variant bake: finish + pack + full-target validate each variant with the
# v5 tools (split attack variants, shield-moved gate), then pack all eight onto one shared geometry
# and run validate-hobilar-variant-pack.py. Resumable: finished/packed steps are skipped. No install.
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $repo
$variants = 'brown-pennant', 'grey-pennant', 'white-pennant', 'black-pennant',
            'brown-plain', 'grey-plain', 'white-plain', 'black-plain'
$manifest = [ordered]@{}
$report = [ordered]@{}
foreach ($variant in $variants) {
    $rebake = "output\sh2-hobilar\rebake-v5-variant-$variant"
    $pack = "output\sh2-hobilar\candidates\hobilar-knight-atlas-v5-variant-$variant"
    if (-not (Test-Path (Join-Path $rebake 'rebake-overlay.json'))) {
        & py -3 scripts\finish-hobilar-rebake-v3.py --rebake $rebake
        if ($LASTEXITCODE -ne 0) { throw "finish failed: $variant" }
    }
    if (-not (Test-Path (Join-Path $pack 'validation.json'))) {
        & py -3 scripts\pack-hobilar-rebake-v3.py --rebake $rebake --output $pack --split-attack-variants --gate shield-moved
        if ($LASTEXITCODE -ne 0) { throw "pack failed: $variant" }
    }
    $validation = Get-Content (Join-Path $pack 'validation.json') -Raw | ConvertFrom-Json
    if (-not $validation.fullTargetValidation) {
        & py -3 scripts\validate-hobilar-rebake-pack.py --pack $pack --rebake $rebake
        $code = $LASTEXITCODE
        $validation = Get-Content (Join-Path $pack 'validation.json') -Raw | ConvertFrom-Json
        if ($code -ne 0 -and -not ($variant -like '*-plain' -and $AllowPlainAlphaReport)) {
            throw "full-target validation failed: $variant (see $pack\validation.json)"
        }
    }
    $full = $validation.fullTargetValidation
    $report[$variant] = [ordered]@{ status = $full.status; errors = @($full.errors).Count; pack = $pack }
    $manifest[$variant] = (Resolve-Path $pack).Path
    Write-Output ("{0}: full-target {1}, {2} errors" -f $variant, $full.status, @($full.errors).Count)
}
$manifestPath = "output\sh2-hobilar\candidates\$SharedName.manifest.json"
$manifest | ConvertTo-Json | Set-Content -LiteralPath $manifestPath -Encoding utf8NoBOM
$shared = "output\sh2-hobilar\candidates\$SharedName"
if (-not (Test-Path (Join-Path $shared 'validation.json'))) {
    & py -3 scripts\pack-hobilar-variant-atlases.py --manifest $manifestPath --output $shared
    if ($LASTEXITCODE -ne 0) { throw 'shared variant pack failed' }
}
& py -3 scripts\validate-hobilar-variant-pack.py --pack $shared --manifest $manifestPath `
    --base output\sh2-hobilar\candidates\hobilar-knight-atlas-rebake-v5-two-attacks-v1
if ($LASTEXITCODE -ne 0) { throw 'shared variant validation failed' }
$report | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath "$shared-single-pack-report.json" -Encoding utf8NoBOM
Write-Output "VARIANT_PACK_DONE $shared"
