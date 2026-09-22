"""Read-only donor/native team-colour measurements and native-palette previews.

No renderer, runtime or installed file is changed. Run with NumPy and Pillow.
Preview multiplication is in encoded byte space, labelled as a shader-contract
preview rather than an in-game screenshot.
"""
from pathlib import Path
import json
import re
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'output/team-color-audit'
OUT.mkdir(parents=True, exist_ok=True)
NATIVE = ROOT / 'output/vanilla-style-reference'
CURRENT = ROOT / 'output/ranger-refined-frames'
RAW = ROOT / 'output/ranger-refined-raw-merged'
palette = {
    'Untinted reference': (1, 1, 1),
    'Native red': (.8, .109, .219),
    'Native blue': (.058, .572, .831),
    'Native yellow': (1, .823, .137),
}
native_palette=[(.69,.59,.17),(.8,.109,.219),(.058,.572,.831),(.945,.478,.121),
    (1,.823,.137),(.654,.156,.764),(.435,.435,.435),(.274,.992,.984),(.301,.831,.129),(.435,.435,.435)]
(OUT/'native-palette.json').write_text(json.dumps(dict(
    source='Installed Assembly-CSharp.dll: spriteLoader.defaultColours; SpriteMapping.SetBodySprite -> remapColours -> GetGMMaterial',
    colours=[dict(index=i,rgb=c) for i,c in enumerate(native_palette)],
    shcRemapColours=[0,1,3,4,2,6,5,7,8],
    caution='Player settings and loaded map can remap these IDs; do not hardcode player owner -> palette index.'),indent=2))

def read_pair(path, name):
    return (np.asarray(Image.open(path / (name + '.png')).convert('RGBA')),
            np.asarray(Image.open(path / (name + '_m.png')).convert('RGBA')))

def stats(name, a, m):
    # Opaque body excludes the alpha149 ground shadow and AA fringe.
    valid = (a[:, :, 3] >= 250) & (a[:, :, :3].max(axis=2) > 2)
    r = m[:, :, 0].astype(float) / 255
    luma = a[:, :, :3].astype(float) @ np.array([.2126, .7152, .0722])
    team = valid & (r >= .75)
    weak = valid & (r > .05)
    return dict(name=name, bodyPixels=int(valid.sum()),
        tintedBodyPercent=round(100 * weak.sum() / valid.sum(), 3),
        strongTeamPercent=round(100 * team.sum() / valid.sum(), 3),
        maskMeanOnBody=round(float(r[valid].mean()), 5),
        maskMeanOnTeam=round(float(r[team].mean()), 5) if team.any() else None,
        bodyLuma=round(float(luma[valid].mean()), 3),
        teamLuma=round(float(luma[team].mean()), 3) if team.any() else None,
        teamChannelMeans=[round(float(v), 3) for v in a[:, :, :3][team].mean(axis=0)] if team.any() else [],
        untintedLuma=round(float(luma[valid & ~weak].mean()), 3))

native_stats = [stats('body_archer-' + str(i), *read_pair(NATIVE, 'body_archer-' + str(i))) for i in range(8)]
ranger_stats = [stats('walk_01_d%02d_f00' % i, *read_pair(CURRENT, 'walk_01_d%02d_f00' % i)) for i in range(8)]
summary = {}
for label, data in [('native', native_stats), ('ranger', ranger_stats)]:
    summary[label] = {key: round(float(np.mean([f[key] for f in data])), 4)
                      for key in ('tintedBodyPercent', 'strongTeamPercent', 'maskMeanOnBody', 'bodyLuma', 'teamLuma', 'untintedLuma')}

def tint(a, m, rgb):
    result = a.copy()
    r = m[:, :, :1].astype(float) / 255
    result[:, :, :3] = np.clip(np.rint(a[:, :, :3] * ((1-r) + r*np.asarray(rgb))), 0, 255).astype('uint8')
    return Image.fromarray(result)

font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 16)
title = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 24)
sheet = Image.new('RGB', (1500, 1050), (114, 121, 89)); d = ImageDraw.Draw(sheet)
d.text((18, 12), 'Actual native palette: Archer and current Ranger team regions', font=title, fill='white')
d.text((18, 43), 'Shader-contract preview: native RGB multipliers; approximate encoded-space display; 2x game-relative size.', font=font, fill='white')
for ci, (label, rgb) in enumerate(palette.items()):
    x = 100 + ci*350
    d.text((x, 78), label, font=title, fill='white')
    for row, (path, name, ppu) in enumerate([(NATIVE, 'body_archer-3', 64), (CURRENT, 'walk_01_d00_f00', 82), (CURRENT, 'walk_01_d03_f00', 82)]):
        a,m = read_pair(path,name); im=tint(a,m,rgb); im=im.crop(im.getchannel('A').getbbox())
        factor=2*64/ppu
        im=im.resize((round(im.width*factor),round(im.height*factor)),Image.Resampling.NEAREST)
        sheet.paste(im,(x+(230-im.width)//2,145+row*280+(240-im.height)),im)
for row,text in enumerate(['Native\nArcher','Ranger\nfront','Ranger\nback']):d.text((10,225+row*280),text,font=font,fill='white')
d.text((18,1015),'Team colour is already supported; lighting and neutral cloth brightness govern how visible it becomes.',font=font,fill='white')
sheet.save(OUT/'native-palette-comparison.png')

# Show donor diffuse RGB separately from semantic team selection: alpha is data,
# not transparency. The white parts of inverse alpha are the tinted regions.
source=Image.open(ROOT/'source-assets/textures/characters/ranger/ranger.colour.dds').convert('RGBA')
source_array=np.asarray(source); mask=255-source_array[:,:,3]
texture_sheet=Image.new('RGB',(1060,570),(45,45,45));td=ImageDraw.Draw(texture_sheet)
td.text((16,12),'Donor diffuse RGB',font=title,fill='white');td.text((546,12),'Donor 1-alpha = team selection',font=title,fill='white')
texture_sheet.paste(source.convert('RGB').resize((512,512)),(12,48))
texture_sheet.paste(Image.fromarray(mask).convert('RGB').resize((512,512)),(536,48))
texture_sheet.save(OUT/'donor-team-texture.png')
body,mask_image=read_pair(CURRENT,'walk_01_d00_f00')
strong=mask_image[:,:,0]>=192
mask_art=body.copy();mask_art[:,:,:3]=np.where(strong[:,:,None],np.array([255,20,190]),body[:,:,:3]//3)
mask_art=Image.fromarray(mask_art);mask_art=mask_art.crop(mask_art.getchannel('A').getbbox())
mask_art.resize((mask_art.width*4,mask_art.height*4),Image.Resampling.NEAREST).save(OUT/'ranger-team-regions.png')
result=dict(shader='mainRGB*((1-mask.R)+mask.R*playerRGB)',
    measurement='opaque (alpha>=250) visible body only; eight first walking facings; gamma-byte luma proxy',
    palette=palette,summary=summary,native=native_stats,ranger=ranger_stats,
    donorAlpha=dict(min=int(source_array[:,:,3].min()),max=int(source_array[:,:,3].max()),
       texturePixels=int(mask.size),teamPixels=int((mask>=192).sum()),
       strongTeamRGBMean=[float(x) for x in source_array[:,:,:3][mask>=192].mean(axis=0)]))
(OUT/'measurements.json').write_text(json.dumps(result,indent=2))
print(json.dumps(summary,indent=2))
preview_results={}
for dirname in ('ranger-packed-preview','ranger-full-light-preview'):
    directory=ROOT/'output'/dirname
    if not directory.exists():continue
    samples=[stats('walk_01_d%02d_f00'%i,*read_pair(directory,'walk_01_d%02d_f00'%i))
             for i in range(8) if (directory/('walk_01_d%02d_f00.png'%i)).exists()]
    if not samples:continue
    preview_results[dirname]=dict(samples=len(samples),summary={key:round(float(np.mean([f[key] for f in samples])),4)
        for key in ('tintedBodyPercent','strongTeamPercent','maskMeanOnBody','bodyLuma','teamLuma','untintedLuma')},frames=samples)
(OUT/'preview-measurements.json').write_text(json.dumps(preview_results,indent=2))
print(json.dumps({k:v['summary'] for k,v in preview_results.items()},indent=2))
