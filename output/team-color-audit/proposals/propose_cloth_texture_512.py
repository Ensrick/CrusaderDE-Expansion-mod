"""Cloth-only proposals from the actual ultrahigh 512 DDS, never a resized256 source."""
from pathlib import Path
import hashlib,json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
SOURCE=ROOT/'output/normal-map-audit/ranger.colour.dds'
OLD=ROOT/'source-assets/textures/characters/ranger/ranger.colour.dds'
src=np.asarray(Image.open(SOURCE).convert('RGBA'));assert src.shape==(512,512,4)
old=np.asarray(Image.open(OLD).convert('RGBA'));assert old.shape==(256,256,4)
down=np.asarray(Image.fromarray(src).resize((256,256),Image.Resampling.BOX))
layout={'rgbCorrelation':float(np.corrcoef(old[:,:,:3].ravel(),down[:,:,:3].ravel())[0,1]),
        'alphaCorrelation':float(np.corrcoef(old[:,:,3].ravel(),down[:,:,3].ravel())[0,1]),
        'downsampleRGBMeanAbsoluteError':float(np.abs(old[:,:,:3].astype(float)-down[:,:,:3]).mean())}
assert layout['rgbCorrelation']>.97 and layout['alphaCorrelation']>.97,layout
rgb=src[:,:,:3].astype(float)/255
mx=rgb.max(axis=2);mn=rgb.min(axis=2);sat=(mx-mn)/np.maximum(mx,1/255)
def smooth(a,b,x):
    t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
polygons=[[(5,95),(31,66),(66,63),(96,80),(76,112),(38,121)],
 [(168,84),(198,73),(228,73),(255,94),(255,108),(226,126),(184,117)],
 [(73,148),(84,116),(99,123),(126,139),(160,123),(177,149),(164,176),(148,180),(88,179)],
 [(0,167),(37,171),(72,173),(108,187),(145,184),(181,174),(214,172),(255,167),(255,247),(213,246),(159,235),(117,220),(77,239),(1,245)]]
support_image=Image.new('L',(512,512));draw=ImageDraw.Draw(support_image)
for poly in polygons:draw.polygon([(2*x,2*y) for x,y in poly],fill=255)
support=np.asarray(support_image)>0
weight=support*(1-smooth(.20,.34,sat))*smooth(.22,.45,mx)
linear=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
lum=linear@np.array([.2126,.7152,.0722])
def encode(a):return np.where(a<=.0031308,a*12.92,1.055*np.maximum(a,0)**(1/2.4)-.055)
Image.fromarray(src).save(OUT/'ranger-ultrahigh-source-512.png')
Image.fromarray(np.rint(weight*255).astype('uint8')).save(OUT/'cloth-semantic-mask-512.png')
overlay=src.copy();overlay[:,:,:3]=np.rint(rgb*255*(1-weight[:,:,None]*.65)+np.array([20,255,200])[None,None,:]*weight[:,:,None]*.65).astype('uint8');overlay[:,:,3]=255
Image.fromarray(overlay).save(OUT/'cloth-mask-overlay-512.png')
variants=[('Neutral116','ranger-neutral-cloth-512-116.png',None),
 ('Shoulder20 cool','ranger-neutral-cloth-512-shoulder20-cool.png',.20),
 ('Shoulder28 cool','ranger-neutral-cloth-512-shoulder28-cool.png',.28)]
results=[];images=[('Original ultrahigh512',src)]
strong=weight>.9
for label,name,a in variants:
    if a is None:
        targetY=np.minimum(lum*1.16,1);target=np.repeat(targetY[:,:,None],3,axis=2)
        formula='Ytarget=min(1,1.16*Y); neutral RGB=Ytarget'
    else:
        targetY=lum+a*np.sin(np.pi*lum)
        target=np.repeat(targetY[:,:,None],3,axis=2)
        target[:,:,2]=targetY*(1+.09*np.sin(np.pi*targetY))
        formula=f'Ytarget=Y+{a}*sin(pi*Y); R=G=Ytarget; B=Ytarget*(1+.09*sin(pi*Ytarget))'
        assert target.min()>=0 and target.max()<=1+1e-12
        # The shoulder's derivative is positive and endpoints stay black/white.
        probe=np.linspace(0,1,10001);curve=probe+a*np.sin(np.pi*probe)
        assert (np.diff(curve)>0).all() and abs(curve[-1]-1)<1e-12
    adjusted=linear*(1-weight[:,:,None])+target*weight[:,:,None]
    out=src.copy();out[:,:,:3]=np.clip(np.rint(encode(adjusted)*255),0,255).astype('uint8')
    assert np.array_equal(out[:,:,3],src[:,:,3])
    assert np.array_equal(out[~support],src[~support])
    assert np.array_equal(out[weight==0],src[weight==0])
    Image.fromarray(out).save(OUT/name);images.append((label,out))
    delta=out[:,:,:3].astype(int)-src[:,:,:3].astype(int)
    bright=strong&(lum>=.7)
    results.append({'file':name,'formulaLinear':formula,'alphaUnchanged':True,
       'outsideClothSupportUnchanged':True,'zeroWeightPixelsUnchanged':True,
       'pixelsModified':int(np.any(delta,axis=2).sum()),'strongClothPixels':int(strong.sum()),
       'sourceStrongRGBMean':src[:,:,:3][strong].mean(axis=0).tolist(),
       'resultStrongRGBMean':out[:,:,:3][strong].mean(axis=0).tolist(),
       'sourceStrongRGBMedian':np.median(src[:,:,:3][strong],axis=0).tolist(),
       'resultStrongRGBMedian':np.median(out[:,:,:3][strong],axis=0).tolist(),
       'sourceStrongAnyChannel255':int((src[:,:,:3][strong].max(axis=1)==255).sum()),
       'resultStrongAnyChannel255':int((out[:,:,:3][strong].max(axis=1)==255).sum()),
       'sourceStrongAllChannels255':int((src[:,:,:3][strong].min(axis=1)==255).sum()),
       'resultStrongAllChannels255':int((out[:,:,:3][strong].min(axis=1)==255).sum()),
       'strongHighlightPixelsSourceYAtLeastPoint7':int(bright.sum()),
       'strongHighlightResultRGBMean':out[:,:,:3][bright].mean(axis=0).tolist() if bright.any() else None,
       'maxAbsoluteChannelChange':int(np.abs(delta).max()),'pngSHA256':hashlib.sha256((OUT/name).read_bytes()).hexdigest()})
font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',20)
sheet=Image.new('RGB',(4*522,825),(32,34,38));d=ImageDraw.Draw(sheet)
for i,(label,arr) in enumerate(images):
    d.text((i*522+8,10),label,font=font,fill='white')
    sheet.paste(Image.fromarray(arr[:,:,:3]),(i*522+5,42))
    crop=Image.fromarray(arr[:,:,:3]).crop((168,242,346,350)).resize((445,270),Image.Resampling.NEAREST)
    sheet.paste(crop,(i*522+38,555))
sheet.save(OUT/'cloth-source-proposals-512.png')
report={'source':str(SOURCE),'sourceSHA256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
 'size':[512,512],'original256LayoutCheck':layout,'supportPolygons256ScaledExactly2':polygons,
 'maskFormula':'support512*(1-smoothstep(.20,.34,saturation512))*smoothstep(.22,.45,value512)',
 'variants':results}
(OUT/'cloth-proposal-metrics-512.json').write_text(json.dumps(report,indent=2))
print(json.dumps({'layout':layout,'variants':results},indent=2))
