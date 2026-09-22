"""Generate an offline, source-dimension UI capacity review; no game process or UI needed."""
from pathlib import Path
import base64, html, json, math
from PIL import Image, ImageDraw, ImageFont

OUT=Path(__file__).resolve().parent
W,H=1080,1040
canvas=Image.new('RGB',(W,H),'#10171b'); draw=ImageDraw.Draw(canvas)
svg=[f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{H}" viewBox="0 0 {W} {H}">']
def rect(x,y,w,h,fill,stroke=None,r=0):
    draw.rounded_rectangle((x,y,x+w,y+h),r,fill,outline=stroke)
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"'+(f' stroke="{stroke}"' if stroke else '')+'/>')
def text(x,y,s,size=15,color='#e9e4d7',bold=False):
    font=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf' if bold else 'C:/Windows/Fonts/segoeui.ttf',size)
    draw.text((x,y),s,font=font,fill=color)
    svg.append(f'<text x="{x}" y="{y+size}" font-family="Segoe UI,Arial,sans-serif" font-size="{size}" fill="{color}"'+(' font-weight="600"' if bold else '')+f'>{html.escape(s)}</text>')
def image(x,y,w,h,path,crop=False):
    im=Image.open(path).convert('RGBA')
    if crop: im=im.crop((0,0,im.width,round(im.height*.62)))
    ratio=min(w/im.width,h/im.height); ww,hh=round(im.width*ratio),round(im.height*ratio)
    xx,yy=x+(w-ww)//2,y+(h-hh)//2
    im=im.resize((ww,hh),Image.Resampling.LANCZOS); canvas.paste(im,(int(xx),int(yy)),im)
    import io
    buf=io.BytesIO(); im.save(buf,format='PNG'); b64=base64.b64encode(buf.getvalue()).decode()
    svg.append(f'<image x="{xx}" y="{yy}" width="{ww}" height="{hh}" xlink:href="data:image/png;base64,{b64}"/>')

names=['Archer','Spearman','Maceman','Crossbowman','Pikeman','Swordsman','Knight','Ranger']
short=['Archer','Spear','Mace','Crossbow','Pike','Sword','Knight','Ranger']
def icon(i,x,y,w,h,crop=False):
    if i<8:image(x,y,w,h,OUT/'assets'/('ranger-preview.png' if i==7 else names[i].lower()+'.png'),crop)
    else:
        rect(x+w/2-13,y+h/2-12,26,24,'#293740','#617580',4)
        text(x+w/2-9,y+h/2-10,f'{i+1:02}',12,'#b0c0ca')

rect(0,0,W,H,'#10171b')
text(34,23,'Room for a larger roster',30,bold=True)
text(34,65,'Offline layout study • Native portraits and dimensions • No game UI has been modified',15,'#a6bbc6')
text(34,103,'A / Current seven-slot recruitment strip',19,bold=True)
text(34,130,'Native panel: 800 × 195 logical units. Recruiting strip: about 540 wide.',14,'#a6bbc6')
px,py=34,163
image(px,py,800,195,OUT/'assets/barracks-background.png')
positions=[10,96,176,249,340,402,477]; heights=[137,110,120,104,125,107,125]
for i,(x,h) in enumerate(zip(positions,heights)):
    icon(i,px+x,py+148-h,63 if i!=5 else 72,h)
    text(px+14+i*77,py+170,short[i],10,'#ebe5d5')
text(862,172,'7 visible',21,bold=True)
text(862,208,'6 × 72 × 120',13,'#a6bbc6')
text(862,228,'Archer: 53 × 120',13,'#a6bbc6')
text(862,266,'Named controls,',13,'#a6bbc6')
text(862,286,'fixed commands.',13,'#a6bbc6')
text(34,372,'B / Smaller single row: a modest expansion',19,bold=True)
text(34,400,'Ten cards fit in the same strip: 10 × 52 + 9 × 2 = 538. New backing + custom bindings required.',14,'#a6bbc6')
px,py=34,434
rect(px,py,800,195,'#29302c','#706d59',4)
text(px+12,py+5,'STANDARD + CUSTOM',11,'#b8c5b1',True)
for i in range(10):
    x=px+12+i*54
    rect(x,py+28,52,96,'#354139','#6c7b65',3); icon(i,x+3,py+31,46,70)
    text(x+4,py+105,short[i] if i<8 else f'Slot {i+1}',10)
text(px+14,py+151,'Shared equipment / cost / peasants strip',12,'#c4cbbb')
text(px+571,py+61,'Selected building',15,'#c4cbbb')
text(px+571,py+86,'context retained',14,'#a6bbc6')
text(862,444,'10 visible',21,bold=True)
text(862,479,'52 × 96 each',13,'#a6bbc6')
text(862,515,'4 pages for',13,'#a6bbc6')
text(862,535,'32–39 entries.',13,'#a6bbc6')
text(34,651,'C / Compact pages: sixteen entries at a time',19,bold=True)
text(34,679,'8 × 2 cards, 64 × 58 each, 4-unit gaps. 540 × 120 grid; compact shared costs below.',14,'#a6bbc6')
px,py=34,713
rect(px,py,800,195,'#25352f','#8a9b73',4)
text(px+12,py+4,'STANDARD',11,'#c4cbbb'); text(px+108,py+4,'CUSTOM',11,'#c4cbbb');rect(px+183,py+3,45,23,'#55694f',r=3); text(px+193,py+4,'ALL',11,bold=True)
text(px+432,py+5,'‹   1 / 2   ›',12)
for i in range(16):
    x=px+12+(i%8)*68; y=py+32+(i//8)*62
    rect(x,y,64,58,'#35473c','#687d62',3);icon(i,x+5,y+2,54,38,crop=i<8)
    text(x+4,y+41,short[i] if i<8 else f'Slot {i+1}',11)
text(px+14,py+166,'Selected: Ranger     24 gold · 1 bow · 1 sword · 1 peasant',11,'#e0e5c7')
text(px+571,py+62,'Selected building',15,'#c4cbbb');text(px+571,py+87,'+ shared details',14,'#a6bbc6')
text(862,723,'16 visible',21,bold=True);text(862,758,'64 × 58 each',13,'#a6bbc6')
text(862,794,'32 total: 2 pages',13,'#a6bbc6');text(862,814,'39 total: 3 pages',13,'#a6bbc6')
text(34,931,'Recommendation: preserve the native seven on a Standard tab; give Custom a paged catalog.',16,bold=True)
text(34,960,'Illustrative portrait crops: Ranger padding trimmed for this preview. Grey slots are future capacity only.',13,'#a6bbc6')
text(34,984,'All rows shown at the same 1:1 logical scale. Final usability depends on the game UI scale and text localization.',13,'#a6bbc6')
svg.append('</svg>')
(OUT/'layout-comparison.svg').write_text('\n'.join(svg),encoding='utf8');canvas.save(OUT/'layout-comparison.png')

page='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Recruitment capacity — offline review</title>
<style>*{box-sizing:border-box}body{margin:0;padding:24px;background:#10171b;color:#e9e4d7;font:15px system-ui,sans-serif;max-width:1160px;margin:auto}h1{font-size:28px}p{color:#b8c7ce;line-height:1.5}.compare{width:100%;height:auto}button,select{font:inherit;color:inherit;background:#34453d;border:1px solid #778975;border-radius:4px;padding:6px 12px;cursor:pointer}button:focus-visible,select:focus-visible{outline:3px solid #cbd7a1}button[aria-pressed=true]{background:#61764e}.controls{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:20px 0}.panel{width:800px;height:195px;display:grid;grid-template-columns:564px 236px;background:#25352f;border:1px solid #829575;border-radius:4px;padding:0;overflow:hidden}.left{padding:4px 12px}.nav{display:flex;gap:6px;height:25px;align-items:center}.nav button{padding:2px 9px;font-size:12px}.pager{margin-left:auto;font-size:12px}.grid{display:grid;grid-template-columns:repeat(8,64px);grid-template-rows:repeat(2,58px);gap:4px;margin-top:3px}.card{position:relative;padding:1px 3px;display:flex;align-items:center;flex-direction:column;font-size:11px;overflow:hidden}.card .pic{height:39px;width:54px;display:flex;align-items:center;justify-content:center;overflow:hidden}.card img{width:auto;height:39px;max-width:54px;object-fit:contain}.card img.portrait{height:63px;max-width:none;align-self:flex-start}.ghost{display:block;padding:8px;color:#b0c0ca}.label{white-space:nowrap;overflow:hidden;max-width:58px;text-overflow:ellipsis}.cost{height:25px;font-size:11px;line-height:23px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.detail{border-left:1px solid #697863;margin:27px 12px 10px 0;padding:9px 12px;font-size:13px}.detail h3{margin:0 0 5px}.detail p{margin:0;font-size:12px}.viewport{overflow:auto;padding-bottom:8px}small{color:#a8bbc5}code{color:#dce9b5}.meter{margin:10px 0;color:#d7dfb9}.notice{border-left:3px solid #829575;padding-left:12px}</style>
<h1>Recruitment capacity</h1><p>Source-derived, offline proposal. These controls explore layout only; they do not recruit or change the installed game.</p>
<img class="compare" src="layout-comparison.svg" alt="Three source-dimension comparisons: native seven slots, smaller ten-slot row, and proposed sixteen-slot paged grid.">
<h2>Try the compact catalog</h2><p>Names below are the existing seven units, Ranger, and numbered future placeholders. Ranger uses a derived alpha-trimmed portrait for equal readability; the original icon is unchanged. The future roster has not been implemented.</p>
<div class="controls"><label>Capacity <select id="total"><option value="32">32 total entries</option><option value="39">7 native + 32 custom = 39</option></select></label><button id="group" aria-pressed="false">Show separate Standard / Custom tabs</button><button id="mode">Switch to building catalog</button></div>
<div class="meter" id="meter"></div><div class="viewport"><div class="panel"><div class="left"><div class="nav"><button id="standard">Standard</button><button id="custom">Custom</button><span class="pager"><button id="prev" aria-label="Previous page">‹</button> <span id="page"></span> <button id="next" aria-label="Next page">›</button></span></div><div class="grid" id="cards"></div><div class="cost" id="cost">Select a card for details. No game action is performed.</div></div><aside class="detail"><h3 id="title">Roster preview</h3><p id="description">Native and custom entries share the visual grid in this illustrative All view. Separate tabs are the safer first implementation.</p></aside></div></div>
<p class="notice">The proposed 540 × 120 grid fits eight 64 × 58 buttons per row. It requires new panel artwork, shared cost/equipment rendering, preserved native hover/affordability bindings, and real custom recruitment callbacks. This is more than a XAML resize.</p><p>Buildings can use the same catalog component with a distinct placement action. Mounted states belong in the selected unit’s actions/details unless they are separately recruitable types. Existing native pages stay available.</p>
<small>Source: installed game atlas UI-MasterAtlas; local native XAML/decompiled managed code; current APIShared source. See <a href="../../UI_CAPACITY_RESEARCH.md">UI_CAPACITY_RESEARCH.md</a> for limitations and source references. No network requests, external scripts, or game connection.</small>
<script>
const names=['Archer','Spearman','Maceman','Crossbowman','Pikeman','Swordsman','Knight','Ranger'];const short=['Archer','Spear','Mace','Crossbow','Pike','Sword','Knight','Ranger'];let page=0,separate=false,tab='all',building=false;const $=id=>document.getElementById(id);function rows(){const total=Number($('total').value);return Array.from({length:total},(_,i)=>({i,label:building?(i===0?'Ranger Barracks':i===1?'Brigand camp':`Building ${i+1}`):(names[i]||`Future ${i+1}`)})).filter(e=>building||!separate||tab==='all'||(tab==='standard'?e.i<7:e.i>=7))}function render(){const data=rows(),pages=Math.max(1,Math.ceil(data.length/16));page=Math.max(0,Math.min(page,pages-1));$('page').textContent=`${page+1} / ${pages}`;$('meter').textContent=`${data.length} entries • 16 per page • ${pages} page${pages===1?'':'s'} • 800 × 195 logical panel`;$('cards').replaceChildren();for(const e of data.slice(page*16,(page+1)*16)){const b=document.createElement('button');b.className='card';b.title=e.label;const pic=document.createElement('span');pic.className='pic';if((!building&&e.i<8)||(building&&e.i===0)){const img=new Image;img.alt='';img.src=`assets/${building?'stone-barracks':e.i===7?'ranger-preview':names[e.i].toLowerCase()}.png`;if(!building&&e.i<8)img.className='portrait';pic.append(img)}else{const n=document.createElement('span');n.className='ghost';n.textContent=String(e.i+1).padStart(2,'0');pic.append(n)}const label=document.createElement('span');label.className='label';label.textContent=building?e.label:(short[e.i]||e.label);b.append(pic,label);b.onclick=()=>{$('title').textContent=e.label;$('description').textContent=building?(e.i===0?'Existing prototype building; this offline card does not place it.':e.i===1?'Concept label only. A camp needs its own building identity, roster and placement rules.':'Future building placeholder. No native type has been assigned.'):(e.i<7?'Existing native unit. Its native command, availability, hover text and rally behavior must be retained.':e.i===7?'Existing custom Ranger. Production purchase requires exact selected-barracks identity.':'Capacity placeholder. No unit, statistics or recruitment callback implemented.');$('cost').textContent=(!building&&e.i===7)?'Ranger: 24 gold · 1 bow · 1 sword · 1 peasant':'Shared costs and availability come from the actual entry provider.'};$('cards').append(b)}$('prev').disabled=page===0;$('next').disabled=page===pages-1;$('standard').hidden=!separate||building;$('custom').hidden=!separate||building;$('standard').setAttribute('aria-pressed',tab==='standard');$('custom').setAttribute('aria-pressed',tab==='custom')}
$('prev').onclick=()=>{page--;render()};$('next').onclick=()=>{page++;render()};$('total').onchange=()=>{page=0;render()};$('standard').onclick=()=>{tab='standard';page=0;render()};$('custom').onclick=()=>{tab='custom';page=0;render()};$('group').onclick=()=>{separate=!separate;tab=separate?'custom':'all';page=0;$('group').setAttribute('aria-pressed',separate);render()};$('mode').onclick=()=>{building=!building;page=0;$('mode').textContent=building?'Switch to recruitment catalog':'Switch to building catalog';render()};render();
</script></html>'''
(OUT/'index.html').write_text(page,encoding='utf8')
print(json.dumps({'comparison':[W,H],'nativeLogicalPanel':[800,195],'denseGrid':[540,120],'cardsPerPage':16,'outputs':['layout-comparison.svg','layout-comparison.png','index.html']}))
