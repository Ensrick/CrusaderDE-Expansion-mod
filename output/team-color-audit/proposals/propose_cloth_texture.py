"""Bounded material-source proposals; preserve donor alpha and non-cloth islands.

The polygons are semantic supports for the original 256x256 Ranger UV atlas;
within them a smooth low-chroma selector rejects leather straps and trim.
No installed file or render scene is modified.
"""
from pathlib import Path
import hashlib,json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
SOURCE=ROOT/'source-assets/textures/characters/ranger/ranger.colour.dds'
src=np.asarray(Image.open(SOURCE).convert('RGBA'))
assert src.shape==(256,256,4)
rgb=src[:,:,:3].astype(float)/255
mx=rgb.max(axis=2);mn=rgb.min(axis=2)
sat=(mx-mn)/np.maximum(mx,1/255)
def smooth(a,b,x):
 t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
# Covers sleeve, cowl and tunic/skirt islands. Excludes every hand, face,
# quiver, boot and bottom bow island before colour classification occurs.
polygons=[[(5,95),(31,66),(66,63),(96,80),(76,112),(38,121)],
 [(168,84),(198,73),(228,73),(255,94),(255,108),(226,126),(184,117)],
 [(73,148),(84,116),(99,123),(126,139),(160,123),(177,149),(164,176),(148,180),(88,179)],
 [(0,167),(37,171),(72,173),(108,187),(145,184),(181,174),(214,172),(255,167),(255,247),(213,246),(159,235),(117,220),(77,239),(1,245)]]
support=Image.new('L',(256,256));dr=ImageDraw.Draw(support)
for poly in polygons:dr.polygon(poly,fill=255)
support=np.asarray(support)>0
weight=support*(1-smooth(.20,.34,sat))*smooth(.22,.45,mx)
# Linear-light luminance preserves texture fold variation; no flattening,
# threshold whitening or hand-painted detail is introduced.
linear=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
lum=linear@np.array([.2126,.7152,.0722])
def encode(a):return np.where(a<=.0031308,a*12.92,1.055*np.maximum(a,0)**(1/2.4)-.055)
mask=np.rint(weight*255).astype('uint8')
Image.fromarray(mask).save(OUT/'cloth-semantic-mask.png')
overlay=src.copy();overlay[:,:,:3]=np.rint(rgb*255*(1-weight[:,:,None]*.65)+np.array([20,255,200])[None,None,:]*weight[:,:,None]*.65).astype('uint8');overlay[:,:,3]=255
Image.fromarray(overlay).save(OUT/'cloth-mask-overlay.png')
font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',17)
sheet=Image.new('RGB',(1580,595),(32,34,38));d=ImageDraw.Draw(sheet)
variants=[('Source',None),('Neutral white',1.0),('Neutral +8% linear',1.08),('Neutral +16% linear',1.16)]
results=[]
for i,(label,gain) in enumerate(variants):
 if gain is None:out=src.copy()
 else:
  neutral=np.minimum(lum*gain,1)[:,:,None]
  adjusted=linear*(1-weight[:,:,None])+neutral*weight[:,:,None]
  out=src.copy();out[:,:,:3]=np.clip(np.rint(encode(adjusted)*255),0,255).astype('uint8')
  name='ranger-neutral-cloth-'+str(round(gain*100))+'.png'
  Image.fromarray(out).save(OUT/name)
  assert np.array_equal(out[:,:,3],src[:,:,3])
  assert np.array_equal(out[~support],src[~support])
  strong=weight>.9
  delta=out[:,:,:3].astype(int)-src[:,:,:3]
  results.append(dict(file=name,linearLuminanceGain=gain,alphaUnchanged=True,
      pixelsOutsideClothSupportUnchanged=True,pixelsModified=int(np.any(delta,axis=2).sum()),
      strongClothPixels=int(strong.sum()),sourceStrongRGBMean=src[:,:,:3][strong].mean(axis=0).tolist(),
      resultStrongRGBMean=out[:,:,:3][strong].mean(axis=0).tolist(),
      maxAbsoluteChannelChange=int(np.abs(delta).max())))
 image=Image.fromarray(out[:,:,:3]).resize((384,384),Image.Resampling.NEAREST)
 sheet.paste(image,(i*395+5,43));d.text((i*395+8,12),label,font=font,fill='white')
 # A representative enlarged cowl area keeps cloth texture apparent.
 crop=Image.fromarray(out[:,:,:3]).crop((84,121,173,175)).resize((300,150),Image.Resampling.NEAREST)
 sheet.paste(crop,(i*395+46,437))
sheet.save(OUT/'cloth-source-proposals.png')
report=dict(source=str(SOURCE),sourceSHA256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
  supportPolygons256=polygons,maskFormula='semanticSupport * (1-smoothstep(.20,.34,HSV_S)) * smoothstep(.22,.45,HSV_V)',
  neutralFormula='mix(linearRGB, linearLuminance*gain, clothWeight)',variants=results)
(OUT/'cloth-proposal-metrics.json').write_text(json.dumps(report,indent=2))
print(json.dumps(results,indent=2))
