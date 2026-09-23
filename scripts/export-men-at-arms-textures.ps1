param(
    [string]$Destination = [System.IO.Path]::Combine(
        [Environment]::GetFolderPath('UserProfile'),
        'Downloads',
        'MenAtArms_Textures_2026-09-23'
    )
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$targetRoot = [System.IO.Path]::GetFullPath($Destination)
if (Test-Path -LiteralPath $targetRoot) {
    throw "Refusing to overwrite existing texture export: $targetRoot"
}

$files = @(
    @{ Source = 'output/shc2-men-at-arms/2d-sources-v1/man_of_arms.colour.dds'; Target = 'body/original/man_of_arms.colour.dds' },
    @{ Source = 'output/shc2-men-at-arms/2d-sources-v1/man_of_arms.normals.dds'; Target = 'body/original/man_of_arms.normals.dds' },
    @{ Source = 'output/shc2-men-at-arms/2d-sources-v1/man_of_arms-unaltered-decode.png'; Target = 'body/original/man_of_arms-unaltered-decode.png' },
    @{ Source = 'output/shc2-men-at-arms/2d-sources-v1/man_of_arms-rgb-alpha-contact.png'; Target = 'body/original/man_of_arms-rgb-alpha-contact.png' },
    @{ Source = 'output/shc2-men-at-arms/2d-candidates/maa-team-source-v1/maa-neutral-diffuse.png'; Target = 'body/edit/maa-neutral-diffuse.png' },
    @{ Source = 'output/shc2-men-at-arms/2d-candidates/maa-team-source-v1/maa-team-uvmask.png'; Target = 'body/edit/maa-team-uvmask.png' },
    @{ Source = 'output/shc2-men-at-arms/2d-candidates/maa-team-source-v1/maa-team-review-contact.png'; Target = 'body/reference/maa-team-review-contact.png' },
    @{ Source = 'output/shc2-men-at-arms/uv-guide-v1/semantic-uv-contact.png'; Target = 'body/reference/semantic-uv-contact.png' },
    @{ Source = 'output/shc2-men-at-arms/uv-guide-v1/tunic_front-uvmask.png'; Target = 'body/reference/tunic_front-uvmask.png' },
    @{ Source = 'output/shc2-men-at-arms/uv-guide-v1/tunic_back-uvmask.png'; Target = 'body/reference/tunic_back-uvmask.png' },
    @{ Source = 'output/shc2-men-at-arms/uv-guide-v1/sleeve_x_positive-uvmask.png'; Target = 'body/reference/sleeve_x_positive-uvmask.png' },
    @{ Source = 'output/shc2-men-at-arms/uv-guide-v1/sleeve_x_negative-uvmask.png'; Target = 'body/reference/sleeve_x_negative-uvmask.png' },
    @{ Source = 'output/shc2-men-at-arms/uv-guide-v1/trouser_x_positive-uvmask.png'; Target = 'body/reference/trouser_x_positive-uvmask.png' },
    @{ Source = 'output/shc2-men-at-arms/uv-guide-v1/trouser_x_negative-uvmask.png'; Target = 'body/reference/trouser_x_negative-uvmask.png' },
    @{ Source = 'output/shc2-men-at-arms/shield-source-v1/1K/Kite_shield_low_Kite_Shield_BaseColor.tga'; Target = 'shield/original/Kite_Shield_BaseColor.tga' },
    @{ Source = 'output/shc2-men-at-arms/shield-source-v1/1K/Kite_shield_low_Kite_Shield_Normal.tga'; Target = 'shield/original/Kite_Shield_Normal.tga' },
    @{ Source = 'output/shc2-men-at-arms/shield-source-v1/1K/Kite_shield_low_Kite_Shield_Roughness.tga'; Target = 'shield/original/Kite_Shield_Roughness.tga' },
    @{ Source = 'output/shc2-men-at-arms/shield-source-v1/1K/Kite_shield_low_Kite_Shield_Metallic.tga'; Target = 'shield/original/Kite_Shield_Metallic.tga' },
    @{ Source = 'output/shc2-men-at-arms/shield-source-v1/1K/Kite_shield_low_Kite_Shield_Height.tga'; Target = 'shield/original/Kite_Shield_Height.tga' },
    @{ Source = 'output/shc2-men-at-arms/2d-candidates/shield-team-cross-v1/kite-shield-neutral-basecolor.png'; Target = 'shield/edit/kite-shield-neutral-basecolor.png' },
    @{ Source = 'output/shc2-men-at-arms/2d-candidates/shield-team-cross-v1/kite-shield-cross-team-mask.png'; Target = 'shield/edit/kite-shield-cross-team-mask.png' },
    @{ Source = 'output/shc2-men-at-arms/2d-candidates/shield-team-cross-v1/kite-shield-cross-contact.png'; Target = 'shield/reference/kite-shield-cross-contact.png' }
)

foreach ($entry in $files) {
    $source = Join-Path $root $entry.Source
    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
        throw "Missing source texture: $source"
    }
}

New-Item -ItemType Directory -Path $targetRoot -ErrorAction Stop | Out-Null
$records = @()
foreach ($entry in $files) {
    $source = Join-Path $root $entry.Source
    $target = Join-Path $targetRoot $entry.Target
    $parent = Split-Path -Path $target -Parent
    if (-not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent -Force -ErrorAction Stop | Out-Null
    }
    Copy-Item -LiteralPath $source -Destination $target -ErrorAction Stop
    $records += [ordered]@{
        path = $entry.Target
        sha256 = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant()
        bytes = (Get-Item -LiteralPath $target).Length
    }
}

$readme = @'
# Men-at-Arms local texture editing pack

This is a local copy for Photoshop or other image tools. It is not a mod install or a
redistribution package. Do not publish the original Firefly DDS files or the original
CGTrader shield texture/model as standalone assets.

BODY: Edit body/edit/maa-team-uvmask.png to change the team-colour selection. It is a
1024 x 1024 grayscale mask: white selects full team tint; black leaves the texture
neutral; gray allows partial tint. The front chest cross is approximately UV pixels
x=276..389, y=692..830. The same mask also selects sleeves and trousers, so leave those
parts alone if only reshaping the cross. body/reference/tunic_front-uvmask.png shows the
front-only UV region; tunic_back-uvmask.png shows what should remain unselected.
Keep the exact canvas size, alignment and grayscale values; save as PNG without scaling.
Edit body/edit/maa-neutral-diffuse.png only if the neutral cloth itself needs repainting.
Its source alpha is meaningful and should stay unchanged. The original donor texture is
in body/original and the front/back visual comparison is in body/reference.

SHIELD: For the held shield, edit
shield/edit/kite-shield-cross-team-mask.png for its cross selection. The matching neutral
BaseColor is beside it. These files have their own UV atlas; do not combine them with the
body mask. The shield source is by bucklerowe under CGTrader's Royalty Free License
(no AI): https://www.cgtrader.com/free-3d-models/military/armor/wankel-coffin-kite-medieval-shields

When done, send back the edited PNG(s), not just a flattened preview. The manifest pins
each starting file's SHA-256 so the edit can be compared to the known baseline.
'@
Set-Content -LiteralPath (Join-Path $targetRoot 'README.md') -Value $readme -Encoding utf8
$manifest = [ordered]@{
    schema = 'men-at-arms-local-texture-export-v1'
    sourceRepository = $root
    status = 'local editable copy only; not installed'
    files = $records
}
$manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $targetRoot 'manifest.json') -Encoding utf8
Write-Output $targetRoot
