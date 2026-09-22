"""Offline drawing of the implemented roster dimensions. Does not render or launch Noesis."""
from pathlib import Path
import argparse,hashlib,json,re,xml.etree.ElementTree as ET
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--snapshot',type=Path,required=True,help='Actual CaptureRecruitmentUiState .map.hud.json')
args=p.parse_args()
snapshot_path=args.snapshot.resolve()
snapshot=json.loads(snapshot_path.read_text())
assert snapshot['LayoutMeasured'] and snapshot['BoundsInsideNativePanel'] and snapshot['InsideNativeBarracksPanel']
assert snapshot['NativeFrameRetained'] and snapshot['RangerPortraitLoaded']
assert (snapshot['RootWidth'],snapshot['RootHeight'])==(800,195)
source=(ROOT/'ui-research/EuropeanBarracksCatalog.cs').read_text(encoding='utf8')
native=re.findall(r'Native\("([^"]+)", "([^"]+)", "([^"]+)", "([^"]+)", "([^"]+)", (\d+), (\d+), (\d+)\)',source)
planned=re.findall(r'Planned\("([^"]+)", "([^"]+)", "([^"]+)"',source)
assert len(native)==7 and len(planned)==6
entries=[dict(key='native:'+k,name=n,label=l,kind='native',command='CHIMP_TYPE_'+c,hover=h,rally='MAPPER_PLACE_ASSEMBLY_POINT'+r)
         for k,n,l,c,h,i,a,r in native]
entries+=[dict(key='shc2:ranger',name='Ranger',label='Ranger',kind='ranger')]
entries += [dict(key='planned:'+k,name=n,label=l.replace('\\n','\n'),kind='planned') for k,n,l in planned]
entries += [dict(key='reserved:'+str(i),name='Reserved',label='Reserved',kind='reserved') for i in (15,16)]
by_key={e['key']:e for e in entries}
actual=sorted(snapshot['Entries'],key=lambda e:e['Position'])
assert [e['Position'] for e in actual]==list(range(16))
assert set(by_key)=={e['Key'] for e in actual}
entries=[]
for record in actual:
    e=dict(by_key[record['Key']],gold=record['GoldCost'],equipment=record['EquipmentRequirementCount'],
           enabled=record['Enabled'],status=record['Status'],x=record['X'],y=record['Y'],
           width=record['Width'],height=record['Height'],position=record['Position'])
    assert record['Measured'] and record['InsideNativePanel']
    if e['kind']=='native':
        assert e['command']==record['NativeCommand'] and e['rally']==record['RallyCommand']
    if record['Implemented']:assert e['gold']>=0 and e['equipment']>=0
    entries.append(e)
live=[e for e in entries if e['kind'] in ('native','ranger')]
assert live==sorted(live,key=lambda e:(e['gold'],e['equipment'],e['key']))
xml=ROOT/'vendor/runtime-research/Serpens66/_inspect/CrusaderDE-Native-Baseline/sem/FBCB9319/resources/xaml/Assets/GUI/XAMLResources/HUD_Buildings.xaml'
panel=next(e for e in ET.parse(xml).iter() if e.attrib.get('Name')=='BarracksPanel')
native_commands={e.attrib.get('CommandParameter') for e in panel if e.attrib.get('CommandParameter','').startswith('CHIMP_TYPE_')}
native_rally={e.attrib.get('CommandParameter') for e in panel if e.attrib.get('CommandParameter','').startswith('MAPPER_PLACE_ASSEMBLY_POINT')}
assert native_commands=={e['command'] for e in entries if e['kind']=='native'}
assert native_rally=={e['rally'] for e in entries if e['kind']=='native'}
S=2;im=Image.new('RGB',(1664,930),'#10171b');d=ImageDraw.Draw(im)
def font(size,bold=False):return ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf' if bold else 'C:/Windows/Fonts/segoeui.ttf',round(size*S))
def text(x,y,value,size=11,color='#e6e7d3',bold=False):d.multiline_text((round(x*S),round(y*S)),value,font=font(size,bold),fill=color,spacing=0)
def rect(x,y,w,h,fill,stroke=None):d.rectangle(tuple(round(v*S) for v in (x,y,x+w,y+h)),fill=fill,outline=stroke,width=1)
def portrait(path,x,y,w,h,native=False,opacity=1):
    pic=Image.open(path).convert('RGBA');viewport_h=h
    if native:h=61.3
    ratio=min(w/pic.width,h/pic.height);pw,ph=round(pic.width*ratio*S),round(pic.height*ratio*S)
    scaled=pic.resize((pw,ph),Image.Resampling.LANCZOS)
    if opacity!=1:scaled.putalpha(scaled.getchannel('A').point(lambda a:round(a*opacity)))
    viewport=Image.new('RGBA',(round(w*S),round(viewport_h*S)))
    viewport.alpha_composite(scaled,((viewport.width-pw)//2,0 if native else (viewport.height-ph)//2))
    im.paste(viewport,(round(x*S),round(y*S)),viewport)
def center(x,y,w,s,size=10,color='#e6e7d3'):
    f=font(size)
    for line in s.split('\n'):
        width=d.textlength(line,font=f)/S;text(x+(w-width)/2,y,line,size,color);y+=size+1

text(16,9,'European Barracks — implemented MVP layout',20,bold=True)
text(16,36,'Offline reconstruction from recorded layout/prices, 2× scale. Not an in-game screenshot.',11,'#a9bdc6')
X,Y=16,64
background=Image.open(OUT/'assets/barracks-background.png').convert('RGBA').resize((800*S,195*S),Image.Resampling.LANCZOS)
background=Image.alpha_composite(background,Image.new('RGBA',background.size,(24,23,19,72)))
im.paste(background,(X*S,Y*S),background)
text(X+12,Y+5,'EUROPEAN BARRACKS',11,'#f7e7b8',True)
for title,x,w,active in [('Expanded',572,96,True),('Standard',674,110,False)]:
    rect(X+x,Y+3,w,23,'#637746' if active else '#34422f','#748562');center(X+x,Y+6,w,title,11)
ranger=ROOT/'ui-research/Assets/ranger-recruitment-icon.png'
for i,e in enumerate(entries):
    x,y=X+e['x'],Y+e['y']
    live=e['kind'] in ('native','ranger')
    rect(x,y,e['width'],e['height'],'#45573c' if e['enabled'] else '#2e392f','#75826b')
    if live:
        path=ranger if e['kind']=='ranger' else OUT/'assets'/(e['key'].split(':')[1]+'.png')
        portrait(path,x+5,y+3,54,38,native=e['kind']=='native',opacity=1 if e['enabled'] else .58)
        center(x+2,y+42,60,e['label'],10)
    else:
        rect(x+26,y+3,12,10,'#2e392f','#93a293')
        center(x+2,y+15,60,e['label'],10)
        center(x+2,y+44,60,'Coming later' if e['kind']=='planned' else 'Future slot',8.5,'#d4cb99')
ranger_state=next(e for e in entries if e['kind']=='ranger')
text(X+12,Y+158,'Ranger — '+ranger_state['status'],11)
text(X+572,Y+33,'Ranger',15,'#f7e7b8',True)
portrait(ranger,X+572,Y+62,54,76)
text(X+634,Y+62,'Recorded cost:\n'+str(ranger_state['gold'])+' gold\n'+str(ranger_state['equipment'])+' equipment items\n+ 1 peasant',12)
text(16,272,'Editor / European Units tab only',13,bold=True)
text(108,303,'One 56×57 placement button.\n64×65 popup; 76×20 toggle.\nHidden on Buildings, Terrain and gameplay tabs.',11,'#a9bdc6')
rect(22,295,64,65,'#232a1e','#70826a');rect(26,299,56,57,'#4f5b30','#748562')
portrait(OUT/'assets/ranger.png',30,300,48,38)
center(26,339,56,'Ranger',10)
rect(16,362,76,20,'#4f5b30','#748562');center(16,364,76,'− Custom',11)
text(446,284,'Standard keeps the original seven units, equipment and rally flags.',10,'#a9bdc6')
text(446,302,'Future cards are disabled; the shapes do not represent new models.',10,'#a9bdc6')
text(446,320,'Household Knight source remains provisional: Stronghold 3 swordsman.',10,'#a9bdc6')
text(446,338,'Order, cost and enabled states come from the completed headless fixture.',10,'#a9bdc6')
text(446,355,'The detail cost is summarized; snapshot does not contain its UI text.',10,'#a9bdc6')
text(16,395,'Recorded live costs: gold / equipment count',12,bold=True)
for i,e in enumerate([e for e in entries if e['kind'] in ('native','ranger')]):
    text(16+(i%4)*204,418+(i//4)*20,e['name']+': '+str(e['gold'])+' / '+str(e['equipment']),11,'#a9bdc6')
# Include the whole compact editor toggle in the preview canvas.
out=OUT/'expanded-barracks-mvp.png';im.save(out)
(OUT/'expanded-barracks-mvp.json').write_text(json.dumps({'panel':[800,195],'card':[64,58],'capacity':16,
  'named':14,'implemented':8,'planned':6,'reserved':2,'entries':entries,
  'nativeCommandsMatchStockXaml':True,'nativeRallyCommandsMatchStockXaml':True,
  'editorTab':{'MEMode':1,'SubMode':26,'buildScreenID':16},'editorCard':[56,57],
  'editorPopup':[64,65],'editorToggle':[76,20],'previewIsNotNoesisScreenshot':True},indent=2),encoding='utf8')
proof=json.loads((OUT/'expanded-barracks-mvp.json').read_text())
proof.update(snapshot=str(snapshot_path),snapshotSHA256=hashlib.sha256(snapshot_path.read_bytes()).hexdigest(),
             portrait=str(ranger),portraitSHA256=hashlib.sha256(ranger.read_bytes()).hexdigest(),
             exactRecordedOrder=True,exactRecordedCardBounds=True,exactRecordedCostAndEnabledState=True,
             originalNativeFrameUsed=True,detailCostTextSummarized=True,actualFramebufferUnavailable=True)
(OUT/'expanded-barracks-mvp.json').write_text(json.dumps(proof,indent=2),encoding='utf8')
print(json.dumps({'output':str(out),'named':14,'stockCommandsValidated':7,'stockRallyValidated':7}))
