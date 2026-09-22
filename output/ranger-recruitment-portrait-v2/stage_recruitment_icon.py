"""Stage the selected donor pose for Barracks QA; never installs it."""
from pathlib import Path
import hashlib,json,math
from PIL import Image,ImageDraw,ImageFont,ImageOps
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
source=OUT/'B_raised-red.png'
destination=ROOT/'ui-research/Assets/ranger-recruitment-icon.png'
proof=json.loads((OUT/'provenance.json').read_text())
pose=next(f for f in proof['frames'] if f['key']=='B_raised')
image=Image.open(source).convert('RGBA')
original_crop=pose['alphaCrop']
required=[pose['grips'][side][kind] for side in ('R','L') for kind in ('weaponBounds','handBounds')]
# Keep both entire held weapons and hands, with six raw pixels below the lowest
# projected point. Only lower legs are cropped; no stretching or pixel repaint.
bottom=min(original_crop[3],math.ceil(max(b[3] for b in required))+6)
crop=(0,0,image.width,bottom-original_crop[1])
for b in required:
    assert original_crop[0]<=b[0] and original_crop[1]<=b[1]
    assert original_crop[0]+crop[2]>=b[2] and original_crop[1]+crop[3]>=b[3]
compact=image.crop(crop)
compact.save(OUT/'B_raised-card-compact-red.png')
old_hash=hashlib.sha256(destination.read_bytes()).hexdigest() if destination.exists() else None
compact.save(destination)
staged_hash=hashlib.sha256(destination.read_bytes()).hexdigest()
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',16)
bold=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',21)
sheet=Image.new('RGB',(920,440),(43,53,43));draw=ImageDraw.Draw(sheet)
draw.text((16,12),'Staged Ranger recruitment portrait / actual donor render',font=bold,fill='white')
draw.text((16,42),'B: normal attack, three-quarter view. Full sword, bow and both hands retained.',font=font,fill='white')
def card(pic):
    c=Image.new('RGBA',(64,58),(69,87,60,255));d=ImageDraw.Draw(c);d.rectangle((0,0,63,57),outline=(117,130,107,255))
    p=ImageOps.contain(pic,(54,38),Image.Resampling.LANCZOS)
    c.alpha_composite(p,(5+(54-p.width)//2,3+(38-p.height)//2))
    f=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',10);d.text((16,42),'Ranger',font=f,fill=(230,231,211,255))
    return c
for x,label,pic in [(20,'Full figure',image),(260,'Compact staged',compact)]:
    draw.text((x,86),label,font=bold,fill='white')
    c=card(pic);sheet.paste(c,(x+24,122),c)
    draw.text((x,192),'Native 64 x 58 card',font=font,fill='white')
    double=c.resize((128,116),Image.Resampling.NEAREST);sheet.paste(double,(x+24,225),double)
    draw.text((x,354),'2x nearest-neighbour',font=font,fill='white')
detail=ImageOps.contain(compact,(350,310),Image.Resampling.LANCZOS)
sheet.paste(detail,(550+(350-detail.width)//2,90),detail)
draw.text((550,404),'Transparent source crop, aspect preserved',font=font,fill='white')
sheet.save(OUT/'staged-card-review.png')
report=dict(source=str(source),sourceSHA256=hashlib.sha256(source.read_bytes()).hexdigest(),
    sourceSize=list(image.size),sourcePose=pose['key'],sourceClip=proof['sourceClip'],sourceSeconds=pose['seconds'],
    yaw=pose['yaw'],compactCropWithinSource=list(crop),stagedSize=list(compact.size),
    stagingPath=str(destination),previousStagedSHA256=old_hash,stagedSHA256=staged_hash,
    fullWeaponAndHandBoundsRetained=True,pixelsRepainted=False,pixelsResampledForStagedAsset=False,
    palette='native red',productionWorldAssetsChanged=False,installed=False,
    previewNote='Offline Pillow card fit, not a captured Noesis/game screenshot',
    attachmentCorrection=proof['portraitOnlyBowAttachment'])
(OUT/'staged-icon-provenance.json').write_text(json.dumps(report,indent=2))
print(json.dumps(dict(staged=str(destination),size=list(compact.size),sha256=staged_hash)))
