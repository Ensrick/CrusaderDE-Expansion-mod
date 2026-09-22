"""Read-only idle diagnosis and existing-frame review; never edits runtime or input art."""
from pathlib import Path
import sys, json, struct, hashlib
from types import SimpleNamespace
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

FRAME_DIR = ROOT / 'output/ranger-balanced-frames'
GAME = Path(r'C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Definitive Edition')
binary = GAME/'Stronghold Crusader Definitive Edition_Data/Plugins/x86_64/CrusaderDE.dll'
native_data = binary.read_bytes()
pe = struct.unpack_from('<I',native_data,0x3c)[0]
count = struct.unpack_from('<H',native_data,pe+6)[0]
optional_size = struct.unpack_from('<H',native_data,pe+20)[0]
sections=[]
for i in range(count):
    p=pe+24+optional_size+40*i
    size,rva,raw_size,raw=struct.unpack_from('<IIII',native_data,p+8)
    sections.append((rva,max(size,raw_size),raw))
def read_native(rva,length):
    for start,size,raw in sections:
        if start<=rva<start+size:
            offset=raw+rva-start
            return native_data[offset:offset+length]
    raise ValueError(hex(rva))
native=SimpleNamespace(data=native_data,read=read_native)
INSTALLED = GAME / 'BepInEx/plugins/RangerPrototype/RangerAtlas'
manifest = json.loads((FRAME_DIR/'frames.json').read_text())
frames = {f['key']:f for f in manifest['frames']}
atlas = json.loads((INSTALLED/'atlas.json').read_text())
installed = {f['name']:f for f in atlas['frames']}
atlas_image = Image.open(INSTALLED/'atlas.png').convert('RGBA')
clips = json.loads((ROOT/'output/ranger-animations.json').read_text())['clips']
tables = {'idle8_odd':0x32d890, 'idle8_even':0x32d8d0, 'rest_enter101':0x32da28,
          'rest_loop106':0x32db68, 'rest_loop107':0x32de20, 'rest_exit100':0x32dcb8}
tables.update({'idle11_slot'+str(i):rva for i,rva in enumerate(
    [0x32d910,0x32d9a0,0x32da50,0x32dae0,0x32dba0,0x32dc30,0x32dce0,0x32dd70])})
result = {'nativeDllSha256':hashlib.sha256(native.data).hexdigest(),
          'installedAtlasSha256':hashlib.sha256((INSTALLED/'atlas.json').read_bytes()).hexdigest(),
          'tables':{}, 'tracks':{}, 'preview':{'simulationRateAssumed':50, 'gameCapture':False,
             'interpolatedOrNewPixels':False, 'input':'approved balanced frames checked against installed atlas'}}
for name,rva in tables.items():
    values = list(struct.unpack('<512b',native.read(rva,512)))
    values = values[:values.index(0)]
    result['tables'][name] = {'rva':hex(rva),'values':values,'count':len(values)}

font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',16)
small = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',13)
title = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',20)
images = {}
for track,clip,start in [('idle_native','idle_01',688),('rest_feedback','idle_02',704)]:
    records = [frames[f'{track}_d00_f{i:02d}'] for i in range(16)]
    matches = []
    for i,f in enumerate(records):
        image = Image.open(FRAME_DIR/f['image']).convert('RGBA')
        rectangle = installed[f'body_archer-{start+i}']['rect']
        x,y,w,h = (int(rectangle[k]) for k in ('x','y','w','h'))
        crop = atlas_image.crop((x,atlas_image.height-y-h,x+w,atlas_image.height-y))
        source = image.crop(image.getchannel('A').getbbox())
        matches.append(source.size == crop.size and source.tobytes() == crop.tobytes())
        images[(track,i)] = image
    result['tracks'][track] = {'clip':clip,'duration':clips['soldier.ranger.'+clip]['duration'],
        'rotationKeys':len(clips['soldier.ranger.'+clip]['rotations']),
        'sourceTimes':[f['seconds'] for f in records], 'all16MatchInstalledPixels':all(matches),
        'installedFrameRange':[start,start+15]}
assert all(t['all16MatchInstalledPixels'] for t in result['tracks'].values()), 'Preview source differs from installed art.'

sheet = Image.new('RGB',(1280,840),(49,54,45))
draw = ImageDraw.Draw(sheet)
draw.text((18,12),'Installed Ranger idle samples: source time, not native playback order',font=title,fill='white')
for row,track in enumerate(['idle_native','rest_feedback']):
    for i in range(16):
        col=i%8; line=i//8; x=col*160; y=50+row*390+line*190
        image=images[(track,i)]
        sheet.paste(image,(x-16,y-11),image)
        draw.text((x+7,y+150),f'{track} {i:02}',font=small,fill=(240,240,225))
        draw.text((x+7,y+168),f'source {i*.375:.3f}s',font=small,fill=(205,212,195))
sheet.save(OUT/'idle-source-contact.png')

def draw_frame(track,sample,label,subtext):
    canvas=Image.new('RGB',(390,300),(92,99,79))
    d=ImageDraw.Draw(canvas)
    d.text((14,13),label,font=title,fill='white')
    d.text((14,43),subtext,font=small,fill=(235,237,220))
    sprite=images[(track,sample)].resize((288,288),Image.Resampling.NEAREST)
    canvas.paste(sprite,(51,-4),sprite)
    d.text((14,273),f'pose {sample:02}; donor {sample*.375:.3f}s',font=font,fill='white')
    return canvas

def compare(name,track,phases,phase_ms,caption):
    sequence=[]
    for tick in range(150):
        ms=tick*40
        phase=phases[(ms//phase_ms)%len(phases)]-1
        candidate=min(15,int(ms/375))
        left=draw_frame(track,phase,'Installed table order',caption)
        right=draw_frame(track,candidate,'Sequential donor-time sketch','Existing 16 poses only; still sparse; not a fix')
        pair=Image.new('RGB',(800,342),(35,40,32));pair.paste(left,(0,0));pair.paste(right,(410,0))
        ImageDraw.Draw(pair).text((14,315),'OFFLINE illustration | assumed 50 simulation Hz | no game launch / no changes installed',font=small,fill='white')
        sequence.append(pair)
    sequence[0].save(OUT/name,save_all=True,append_images=sequence[1:],duration=40,loop=0,optimize=False)

compare('front-idle-table-vs-donor.gif','idle_native',result['tables']['idle8_even']['values'],120,
        'state8 even slot; 6 updates/phase @ assumed50Hz')
compare('arms-crossed-state11-vs-donor.gif','idle_native',result['tables']['idle11_slot0']['values'],100,
        'state11 slot0; 5 updates/phase; no interruption')
# Enter + one of each native rest loop + exit, showing their incompatible source ordering.
rest_phases=sum([result['tables'][k]['values'] for k in ['rest_enter101','rest_loop106','rest_loop107','rest_exit100']],[])
compare('standing-rest-table-vs-donor.gif','rest_feedback',rest_phases,60,
        'state11 example enter/loops/exit; 3 updates/phase')
result['preview']['restSequence'] = 'one enter101 + one loop106 + one loop107 + exit100; illustrative scheduling'
(OUT/'idle-evidence.json').write_text(json.dumps(result,indent=2))
print(json.dumps({'tracks':result['tracks'],'tableCounts':{k:v['count'] for k,v in result['tables'].items()},'output':str(OUT)},indent=2))
