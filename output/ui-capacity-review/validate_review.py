"""Validate source dimensions and offline artifact structure without launching a browser."""
from pathlib import Path
import hashlib,json,re,subprocess,xml.etree.ElementTree as ET
from PIL import Image
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
source=ROOT/'vendor/runtime-research/Serpens66/_inspect/CrusaderDE-Native-Baseline/sem/FBCB9319/resources/xaml/Assets/GUI/XAMLResources/HUD_Buildings.xaml'
grid=next(n for n in ET.parse(source).iter() if n.attrib.get('Name')=='BarracksPanel')
commands=[n.attrib for n in grid if n.attrib.get('Command')=='{Binding ButtonCreateTroopCommand}']
recruit=[n for n in commands if n.get('CommandParameter','').startswith('CHIMP_TYPE_')]
rally=[n for n in commands if n.get('CommandParameter','').startswith('MAPPER_PLACE_ASSEMBLY_POINT')]
assert len(recruit)==7 and len(rally)==7
assert [int(n['Width']) for n in recruit]==[53]+[72]*6
assert [int(n['Margin'].split(',')[0]) for n in recruit]==[19,89,167,246,323,400,474]
assert all(n['Height']=='120' for n in recruit)
ET.parse(OUT/'layout-comparison.svg')
markup=(OUT/'index.html').read_text(encoding='utf8')
js=re.search(r'<script>([\s\S]*?)</script>',markup).group(1)
(OUT/'review-script.js').write_text(js,encoding='utf8')
subprocess.run(['C:/Program Files/nodejs/node.exe','--check',str(OUT/'review-script.js')],check=True,capture_output=True,text=True)
report=(ROOT/'UI_CAPACITY_RESEARCH.md').read_text(encoding='utf8')
links=re.findall(r'\]\((C:/[^)]+)\)',report)
assert not [p for p in links if not Path(re.sub(r':\d+$','',p)).exists()]
records=json.loads((OUT/'reference-assets.json').read_text(encoding='utf8'))
ranger=next(r for r in records if r['name']=='ranger-preview')
source_icon=Path(ranger['source'])
assert hashlib.sha256(source_icon.read_bytes()).hexdigest()==ranger['sourceSha256']
derived=Image.open(OUT/'assets/ranger-preview.png').convert('RGBA')
original=Image.open(source_icon).convert('RGBA')
assert derived.tobytes()==original.crop(ranger['cropBounds']).tobytes()
def opaque_display_height(im,w=46,h=70):
    scale=min(w/im.width,h/im.height)
    rendered=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.LANCZOS)
    bbox=rendered.getchannel('A').point(lambda a:255 if a>=230 else 0).getbbox()
    return bbox[3]-bbox[1]
ranger_heights={'originalPadded':opaque_display_height(original),'derivedPortrait':opaque_display_height(derived),
                'nativeSwordsman':opaque_display_height(Image.open(OUT/'assets/swordsman.png').convert('RGBA'))}
result={'sourceBarracksPanel':dict(grid.attrib),'nativeRecruitButtons':recruit,'nativeRallyButtons':rally,
        'logicalRosterWidths':{'ten':10*52+9*2,'sixteen':8*64+7*4},'svgXmlValid':True,
        'javascriptSyntaxValid':True,'reportLinksExist':len(links),'gameOrBrowserLaunched':False,
        'rangerSourceUnchanged':True,'previewIsExactSourceCrop':True,'singleRowOpaquePortraitHeights':ranger_heights}
(OUT/'source-layout.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps({'passed':True,'nativeRecruitButtons':len(recruit),'nativeRallyButtons':len(rally),'reportLinks':len(links),'portraitHeights':ranger_heights}))
