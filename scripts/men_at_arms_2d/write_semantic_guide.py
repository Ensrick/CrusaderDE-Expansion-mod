"""Record verified source/model/mask geometry for the Men-at-Arms art handoff."""
from pathlib import Path
import hashlib,json

here=Path(__file__).resolve().parents[2]/'output/shc2-men-at-arms/uv-guide-v1'
source=here.parent/'2d-sources-v1'
islands=json.loads((here/'clothing-islands.json').read_text())
torso=json.loads((here/'torso-overlap.json').read_text())
grid=json.loads((here/'front-chest-world-to-uv.json').read_text())['sampleGrid']

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
groups={}
for name,datum in islands['groups'].items():
    mask=here/(name+'-uvmask.png')
    groups[name]={**datum,'mask':str(mask),'maskSha256':sha(mask)}
frontmask=here/'tunic_front-uvmask.png'
backmask=here/'tunic_back-uvmask.png'
edge=here/'tunic_edge-uvmask.png'
guide={
 'schema':'sc2-men-at-arms-semantic-uv-guide-v1',
 'status':'offline bind-pose UV/source-art audit only; no new diffuse, mask, shield, render, or game integration',
 'model':{'source':'installed Stronghold Crusader 2 assets/assets.v:meshes/characters/man_of_arms/man_of_arms.high.model',
          'extractedPath':str(here/'man_of_arms.high.model'),
          'sha256':sha(here/'man_of_arms.high.model'),
          'parsedPath':str(here/'man_of_arms-model.json'),
          'parsedSha256':sha(here/'man_of_arms-model.json'),
          'vertices':1616,'triangles':1693,'bones':23},
 'diffuse':{'path':str(source/'man_of_arms-unaltered-decode.png'),
            'sha256':sha(source/'man_of_arms-unaltered-decode.png'),
            'size':[1024,1024],
            'alphaNote':'original packed material channel; preserve RGBA alpha exactly in edits'},
 'axis':{'x':'body left/right width; use x-positive/x-negative instead of anatomical labels',
         'y':'body front is negative y, back is positive y',
         'z':'body height'},
 'semanticGroups':groups,
 'uvOverlap':{'betweenAnySemanticGroups':islands['overlapPixels'],
              'summary':'all group-pair 1024px mask overlaps are zero; no shared/mirrored UV islands between opposite sleeves/legs or boots/gloves/tunic',
              'tunicFrontVsBackAtRasterBoundaryPixels':torso['overlap']['tunic_front x tunic_back'],
              'tunicFrontVsEdgeAtRasterBoundaryPixels':torso['overlap']['tunic_front x tunic_edge'],
              'interpretation':'front/back/edge are adjacent zones in one tunic island; 20 and 312 pixels are raster boundary contacts, not area-scale UV mirroring'},
 'frontTunic':{
    'faceSelection':'tunic faces 928..1107 with outward normal y < -0.25 (86 faces)',
    'mask':str(frontmask),'maskSha256':sha(frontmask),
    'uvBoundsXY':[30,618,499,906],
    'backMask':str(backmask),'backMaskSha256':sha(backmask),
    'backUvBoundsXY':[496,609,958,914],
    'edgeMask':str(edge),'edgeMaskSha256':sha(edge),
    'geometryToUvSamplePixelXY':{
       'center_x0_z155':grid['155']['0']['textureXY'],
       'vertical_top_x0_z170':grid['170']['0']['textureXY'],
       'vertical_bottom_x0_z140':grid['140']['0']['textureXY'],
       'horizontal_left_xminus15_z155':grid['155']['-15']['textureXY'],
       'horizontal_right_xplus15_z155':grid['155']['15']['textureXY'],
    },
    'suggestedCrossGuideOnly':{
       'anchorXZ':[0,157],
       'verticalBar':{'xRange':[-3.5,3.5],'zRange':[140,170]},
       'horizontalBar':{'xRange':[-16,16],'zRange':[153,160]},
       'approxTextureBoundsXY':[276,692,389,830],
       'placementReason':'centered on front chest below neck opening and above waist belt',
       'textureConflict':'dark front chest laces currently run along center line and intersect proposed vertical bar; source-art edit should deliberately remove/inpaint them or retain them as a raised detail. No cross was painted in this guide.'},
    'teamColorFeasibility':'paint cross in front diffuse UV and corresponding normal team-color mask, preserving original alpha; per-face runtime selector is not needed for front/back isolation on this donor'},
 'contact':{'path':str(here/'semantic-uv-contact.png'),'sha256':sha(here/'semantic-uv-contact.png')},
 'fullMapping':{'path':str(here/'front-chest-world-to-uv.json'),'sha256':sha(here/'front-chest-world-to-uv.json')},
 'limitations':['Bind pose and texture-space only; no real 3D lighting, animation deformation, or game sprite QA.',
                'An existing right-hip 44-face brown vertical prop resembles a short sheath, but its intended donor function needs 3D/animation confirmation.',
                'Mask rasterizer includes edge texels; keep team-color cross away from tunic UV border for a clean result.']
}
path=here/'semantic-uv-guide.json'
path.write_text(json.dumps(guide,indent=2)+'\n')
print(path)
print('model',guide['model']['sha256'])
print('diffuse',guide['diffuse']['sha256'])
print('front mask',guide['frontTunic']['maskSha256'])
print('contact',guide['contact']['sha256'])
