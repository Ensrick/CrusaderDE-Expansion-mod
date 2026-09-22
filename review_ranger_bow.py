"""Review only: real bow/quiver renders, native comparisons and an illustrative GIF."""
from pathlib import Path
import json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont

ROOT=Path(__file__).resolve().parent;OUT=ROOT/'output/ranger-bow-preview'
BG=(104,110,89);PPU=128
FONT=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',15)
TITLE=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',21)
folders={'approved':ROOT/'output/ranger-balanced-frames','bow':OUT/'bow-frames','quiver':OUT/'quiver-frames','sheath':OUT/'sheath-frames'}
manifests={k:json.loads((v/'frames.json').read_text()) for k,v in folders.items()}
frames={k:{f['key']:f for f in m['frames']} for k,m in manifests.items()}
native_folder=ROOT/'output/de-archer-ordered'
native={r['name']:r for r in json.loads((native_folder/'metadata.json').read_text()) if not r['alt']}
report={'scope':'Isolated preview, not installed or gameplay-captured. GIF timing is illustrative.',
 'fixedWorldPixelsPerUnit':PPU,'frames':{},'nativeSource':'Locally extracted original body_archer sprites',
 'geometryReports':['bow-geometry-report.json','quiver-geometry-report.json','sheath-geometry-report.json']}

def get(group,key):
 r=frames[group][key];image=Image.open(folders[group]/r['image']).convert('RGBA')
 return image,r['ground_pivot'],r['pixels_per_unit']

def get_native(index):
 key=f'body_archer-{index}';r=native[key]
 return Image.open(native_folder/(key+'.png')).convert('RGBA'),[r['pivot']['x'],r['pivot']['y']],r['ppu']

def place(sheet,sprite,ground):
 image,pivot,ppu=sprite
 image=image.resize((round(image.width*PPU/ppu),round(image.height*PPU/ppu)),Image.Resampling.NEAREST)
 at=(round(ground[0]-pivot[0]*image.width),round(ground[1]-(1-pivot[1])*image.height))
 bb=image.getchannel('A').getbbox();visible=[bb[0]+at[0],bb[1]+at[1],bb[2]+at[0],bb[3]+at[1]]
 assert visible[0]>=0 and visible[1]>=0 and visible[2]<=sheet.width and visible[3]<=sheet.height,visible
 sheet.paste(image,at,image)

for group in ['bow','quiver','sheath']:
 m=manifests[group];baseline=manifests['approved']
 assert m['finishSettings']==baseline['finishSettings']
 for key in ('cameraElevation','pixelsPerUnit','pixelsPerWorld','lighting','keyLocation','keyEnergy','keySize',
             'fillLocation','fillEnergy','fillSize','ambient','samples','denoise','pixelFilter','colourTextureHash',
             'shadowSlope','shadowAlpha','maskGreenIntercept','maskGreenSlope','outlineRadius'):
  assert m['settings'][key]==baseline['settings'][key],(group,key)
 checks=[]
 for r in m['frames']:
  color=np.array(Image.open(folders[group]/r['image']).convert('RGBA'))
  mask=np.array(Image.open(folders[group]/r['mask']).convert('RGBA'))
  assert np.array_equal(color[:,:,3],mask[:,:,3]),r['key']
  raw=np.array(Image.open(OUT/(group+'-raw')/r['image']).convert('RGBA'))
  shadow_only=(raw[:,:,3]==0)&(color[:,:,3]>0)
  assert np.all(color[:,:,:3][shadow_only]==0) and np.all(mask[:,:,0][shadow_only]==0)
  assert np.all(mask[:,:,2]==0) and np.all(mask[color[:,:,3]==0]==0)
  checks.append({'key':r['key'],'alphaExact':True,'shadowOnlyBlackNonTeam':True,
                 'visibleBounds':Image.fromarray(color[:,:,3]).getbbox()})
 report['frames'][group]=checks

contact_steps=[('Rest','bow_preview_rest',0,'walk_01',0,0),
               ('Loading / early draw','bow_preview_draw',4,'draw_native',4,256+4*8),
               ('Full draw','bow_preview_draw',7,'draw_native',7,312),
               ('Loose','bow_preview_release',2,'release_native',5,424)]
for direction in [0,3]:
 sheet=Image.new('RGB',(1160,1000),BG);d=ImageDraw.Draw(sheet)
 d.text((14,10),f'Bow prototype / donor facing{direction} / 2x native world scale',font=TITLE,fill='white')
 d.text((14,39),'Original native Archer is a style reference; its authored poses and proportions differ.',font=FONT,fill='white')
 for row,label in enumerate(['Native Archer','Approved Ranger','Bow prototype: larger / lighter / flexing']):
  d.text((14,70+row*300),label,font=TITLE,fill='white')
  for col,(stage,clip,sample,oldclip,oldsample,nindex) in enumerate(contact_steps):
   x=col*290;y=70+row*300
   sprite=(get_native(nindex+(3-direction)%8) if row==0 else
     get('approved',f'{oldclip}_d{direction:02d}_f{oldsample:02d}') if row==1 else
     get('bow',f'{clip}_d{direction:02d}_f{sample:02d}'))
   place(sheet,sprite,(x+145,y+258));d.text((x+15,y+275),stage,font=FONT,fill='white')
 sheet.save(OUT/f'bow-comparison-d{direction:02d}.png')

# Short GIF: one stable canvas/ground anchor, two directions, no bbox normalization.
sequence=[('bow_preview_rest',0,500)]+[('bow_preview_draw',i,130 if i<7 else 300) for i in range(8)]+[
 ('bow_preview_release',0,180),('bow_preview_release',1,40),('bow_preview_release',2,70),('bow_preview_release',3,240)]
gif_frames=[];durations=[]
for index,(clip,sample,delay) in enumerate(sequence):
 panel=Image.new('RGB',(640,430),BG);d=ImageDraw.Draw(panel)
 d.text((14,9),'Bow flex preview / illustrative timing, not game capture',font=TITLE,fill='white')
 for col,direction in enumerate([0,3]):
  place(panel,get('bow',f'{clip}_d{direction:02d}_f{sample:02d}'),(160+col*320,320))
  d.text((col*320+15,405),f'Facing{direction} / pose{index+1:02d}',font=FONT,fill='white')
 gif_frames.append(panel);durations.append(delay)
swatch=Image.new('RGB',(640,430*len(gif_frames)))
for i,frame in enumerate(gif_frames):swatch.paste(frame,(0,430*i))
palette=swatch.quantize(colors=256,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
indexed=[frame.quantize(palette=palette,dither=Image.Dither.NONE) for frame in gif_frames]
gif=OUT/'bow-flex-preview.gif'
indexed[0].save(gif,save_all=True,append_images=indexed[1:],duration=durations,loop=0,optimize=False,disposal=2)
with Image.open(gif) as image:
 assert image.n_frames==len(sequence)
 actual=[]
 for i in range(image.n_frames):image.seek(i);actual.append(image.info['duration'])
 assert actual==durations
report['gif']={'frames':len(sequence),'durationMilliseconds':sum(durations),'durations':durations,
               'nativeCadenceClaimed':False,'sharedPalette':True,'fixedGroundAnchors':True}
filmstrip=Image.new('RGB',(1280,1290),BG)
for index,frame in enumerate([6,7,8,9,10,11]):filmstrip.paste(gif_frames[frame],((index%2)*640,(index//2)*430))
filmstrip.save(OUT/'bow-draw-loose-filmstrip.png')

sheet=Image.new('RGB',(1120,650),BG);d=ImageDraw.Draw(sheet)
d.text((14,10),'Optional back quiver enlargement / not a verified sword sheath',font=TITLE,fill='white')
d.text((14,40),'Only the quiver shell is enlarged; arrows, bow, torso, camera and lighting stay unchanged.',font=FONT,fill='white')
for row,(group,label) in enumerate([('approved','Approved Ranger'),('quiver','Optional quiver: +12%width / +6%length')]):
 d.text((14,70+row*280),label,font=TITLE,fill='white')
 for col,direction in enumerate([0,3,4,6]):
  key=f'walk_01_d{direction:02d}_f00' if group=='approved' else f'quiver_preview_rest_d{direction:02d}_f00'
  place(sheet,get(group,key),(col*280+140,305+row*280))
  d.text((col*280+15,325+row*280),f'Facing{direction}',font=FONT,fill='white')
sheet.save(OUT/'optional-quiver-comparison.png')
sheet=Image.new('RGB',(1120,650),BG);d=ImageDraw.Draw(sheet)
d.text((14,10),'Hip sheath / scabbard enlargement',font=TITLE,fill='white')
d.text((14,40),'Actual separate hip mesh component: +12%cross-section / +6%length, anchoredatbelt.',font=FONT,fill='white')
for row,(group,label) in enumerate([('approved','Approved Ranger'),('sheath','Sheath-only prototype; quiver and bow unchanged')]):
 d.text((14,70+row*280),label,font=TITLE,fill='white')
 for col,direction in enumerate([0,3,4,6]):
  key=f'walk_01_d{direction:02d}_f00' if group=='approved' else f'sheath_preview_rest_d{direction:02d}_f00'
  place(sheet,get(group,key),(col*280+140,305+row*280))
  d.text((col*280+15,325+row*280),f'Facing{direction}',font=FONT,fill='white')
sheet.save(OUT/'sheath-comparison.png')
geometry=json.loads((OUT/'bow-geometry-report.json').read_text())
max_error=max(abs(p['stringLengthError']) for p in geometry['poses'])
assert max_error<.001,'String constraint failed'
release=next(p for p in geometry['poses'] if p['action'].endswith('shoot_bow_end_01') and abs(p['seconds']-.03)<1e-6)
assert not release['nockAttachedToArrow'] and release['extraTipBendDegrees']==0,'Release boundary must be relaxed'
report['bowGeometry']={'maximumStringLengthError':max_error,'maximumExtraTipBendDegrees':max(p['extraTipBendDegrees'] for p in geometry['poses']),
 'releaseThresholdMatchesArrowVisibility':True,'baseSceneHashUnchanged':geometry['sourceSceneUnmodified'],
 'bodyVertexChanges':geometry['bodyVertexChanges'],'newCordNonTeam':geometry['addedStringIsNonTeam']}
assert not geometry['bodyVertexChanges']
(OUT/'preview-validation.json').write_text(json.dumps(report,indent=2))
print('BOW_REVIEW_PASS',len(report['frames']['bow']),len(report['frames']['quiver']),len(report['frames']['sheath']),len(sequence))
