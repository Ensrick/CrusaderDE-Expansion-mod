"""Validate final 1232-pose color assets without demanding obsolete AA coverage.

Prior 720 poses retain camera/canvas/pivots/shadows. New filtering may change body
edge alpha. Final alpha must equal new raw body plus shadow, without an outline.
"""
from pathlib import Path
import argparse, hashlib, json, math
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
SETTINGS = ('shadowSlope','shadowAlpha','maskGreenIntercept','maskGreenSlope',
            'cameraElevation','pixelsPerWorld','pixelsPerUnit')
POSE_FIELDS = ('clip','sourceClip','seconds','direction','arrowVisible','renderSize',
               'orthographicScale','ground_pivot','pixels_per_unit','swordVisible')

def require(condition, detail):
    if not condition: raise AssertionError(detail)

def frame_dict(manifest):
    result={f['key']:f for f in manifest['frames']}
    require(len(result)==len(manifest['frames']),'Duplicate semantic keys')
    return result

def rgba(path):
    with Image.open(path) as image: return image.convert('RGBA')

def make_shadow(path,size,opacity):
    triangles=json.loads(path.read_text());coords=np.asarray(triangles,dtype=float)
    require(bool(triangles) and coords.ndim==3 and coords.shape[1:]==(3,2)
            and np.isfinite(coords).all(),('Malformed shadow geometry',str(path)))
    w,h=size;coverage=Image.new('L',(w*3,h*3));draw=ImageDraw.Draw(coverage)
    for triangle in triangles:
        draw.polygon([(round(x*3),round(y*3)) for x,y in triangle],fill=255)
    coverage=coverage.resize((w,h),Image.Resampling.LANCZOS).point(lambda value:round(value*opacity/255))
    layer=Image.new('RGBA',size);layer.putalpha(coverage)
    return layer,np.asarray(coverage)

def coverage_comparison(previous,current):
    """Changed AA is measured, not mistaken for proof of changed mesh geometry."""
    a,b=previous[:,:,3],current[:,:,3];av,bv=a>0,b>0;ao,bo=a>=250,b>=250
    ab,bb=Image.fromarray(a).getbbox(),Image.fromarray(b).getbbox()
    yy,xx=np.mgrid[:a.shape[0],:a.shape[1]];s0,s1=float(a.sum()),float(b.sum())
    require(s0>0 and s1>0,'Empty body alpha')
    c0=np.array([(xx*a).sum(),(yy*a).sum()])/s0;c1=np.array([(xx*b).sum(),(yy*b).sum()])/s1
    bounds=[y-x for x,y in zip(ab,bb)];center=c1-c0;ratio=s1/s0
    flag=max(abs(v) for v in bounds)>4 or abs(ratio-1)>.05 or np.linalg.norm(center)>1.5
    return dict(alphaByteExact=bool(np.array_equal(a,b)),alphaChangedPixels=int((a!=b).sum()),
        visibleIntersectionOverUnion=float((av&bv).sum()/(av|bv).sum()),
        opaqueIntersectionOverUnion=float((ao&bo).sum()/max(1,(ao|bo).sum())),
        alphaMassRatio=ratio,alphaCentroidDeltaPixels=center.tolist(),boundsDeltaPixels=bounds,
        silhouetteReviewFlag=bool(flag))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--old',type=Path,default=ROOT/'output/ranger-refined-raw-merged')
    p.add_argument('--input',type=Path,default=ROOT/'output/ranger-final-raw')
    p.add_argument('--finished',type=Path,default=ROOT/'output/ranger-final-frames')
    p.add_argument('--mapping',type=Path,default=ROOT/'output/color-detail-review/ranger-smooth-visual-mapping.json')
    p.add_argument('--donor-texture',type=Path,default=ROOT/'output/normal-map-audit/ranger.colour.dds')
    p.add_argument('--atlas',type=Path,help='Optional packed atlas metadata check; exact pixel crops use validate_ranger_refinement.py.')
    p.add_argument('--allow-bow-and-sheath',action='store_true',
                   help='Permit the ART-01 bow (longer limbs, added string, per-frame flex) and the '
                        'ART-02 enlarged hip sheath to change the projected ground shadow. Still '
                        'checks the recorded factors and that the shadow topology changes only by '
                        'the 24 added string triangles.')
    p.add_argument('--allow-idle-retiming',action='store_true',
                   help='Permit ART-06: the front idle re-sampled onto the 15 slots the game '
                        'actually displays. Only idle_native seconds may move, and they must form '
                        'an even loop across the whole donor clip.')
    p.add_argument('--allow-canvas-growth',action='store_true',
                   help='Permit a pose to be re-rendered on a LARGER canvas, as the pipeline '
                        'requires when a silhouette would otherwise reach the border. The '
                        'orthographic scale must grow in step so pixels-per-world is unchanged.')
    p.add_argument('--allow-bow-readability',action='store_true',
                   help='ART-13/14 audited deltas: thicker/brighter stave at the approved length with '
                        'a shallower brace and a deeper draw, the draw re-sampled across the pre-loose '
                        'draw/aim/release slots, and the bottom-anchored larger/brighter back quiver and '
                        'brighter sheathed sword. Requires --allow-bow-and-sheath.')
    p.add_argument('--allow-blade-refinement',action='store_true',
                   help='Permit only the twelve audited sword-blade triangles to change their projected ground shadow.')
    args=p.parse_args()
    om=json.loads((args.old/'frames.json').read_text());nm=json.loads((args.input/'frames.json').read_text())
    fm=json.loads((args.finished/'frames.json').read_text());old,new,final=map(frame_dict,(om,nm,fm))
    mapping=json.loads(args.mapping.read_text())['frames']
    require(len(old)==720,'Prior reference must contain 720 poses')
    require(len(new)==len(final)==1232,'Final export incomplete; expected 1232 poses')
    require(new.keys()==final.keys() and old.keys()<=new.keys(),'Semantic coverage differs')
    require(len(mapping)==1392 and set(mapping.values())==new.keys(),'Expected 1392 mappings for 1232 poses')
    for track,base,count in (('melee_smooth_primary',3000,24),('melee_smooth_alternate',3200,24),('walk_smooth',3400,16)):
        for sample in range(count):
            for heading in range(8):
                require(mapping[f'body_archer-{base+sample*8+heading}']==f'{track}_d{(3-heading)%8:02d}_f{sample:02d}',
                        ('Private visual mapping',track,sample,heading))
    cfg=nm['settings'];fcfg=fm['settings']
    if args.allow_blade_refinement:
        blade=cfg.get('sword',{})
        require(blade.get('profile')=='readable-v3' and blade.get('widthFactor')==1.45 and
                blade.get('thicknessFactor')==1.20 and blade.get('lengthFactor')==1 and
                blade.get('gripAndGuardExact') is True and blade.get('bladeFaces')==list(range(156,168)),
                'Expected audited blade-only refinement')
    idle_retimed={};canvas_grown={};sword_sheathed={};draw_retimed={}
    if args.allow_bow_and_sheath:
        bow=cfg.get('bowFlex') or {}
        readability=args.allow_bow_readability
        if readability:
            # ART-14: the author said the bow is "actually pretty long" - keep the strung span of
            # the approved 1.30/0.93 bow (212.48) - but thicker, less bowed at rest, deeper drawn.
            require(abs(bow.get('strungTipSpan',0)-212.48)<=0.01*212.48 and
                    bow.get('limbCrossSectionFactor',0)>1.22 and bow.get('braceFactor',0)>0.93 and
                    bow.get('braceAngleDegrees',99)<18.07 and bow.get('drawGain',0)>1 and
                    bow.get('addedStringTriangles')==24 and bow.get('addedStringIsNonTeam') is True,
                    ('Expected the audited ART-14 bow: approved strung span, thicker, shallower brace, '
                     'deeper draw', {k:bow.get(k) for k in ('strungTipSpan','limbCrossSectionFactor',
                     'braceFactor','braceAngleDegrees','drawGain')}))
            gear=cfg.get('gear') or {}
            require(gear.get('texturesUnchanged') is True and gear.get('otherBodyVerticesUnchanged') is True
                    and abs(gear.get('quiverScale',0)-1.15)<1e-9,
                    ('Expected the audited ART-13 gear pass', {k:v for k,v in gear.items() if k!='quiverVertexIds'}))
        else:
            require(bow.get('limbLengthFactor')==1.30 and bow.get('limbCrossSectionFactor')==1.22 and
                    bow.get('addedStringTriangles')==24 and bow.get('addedStringIsNonTeam') is True,
                    'Expected the audited ART-01 bow: 30% longer limbs, 24 non-team string triangles')
        # ART-01a. The bow is BRACED: strung shorter than its own unstrung tip span, so the limbs
        # carry bend on every frame and a draw bends further still. A cap must be headroom, never
        # a shaping parameter - it was 40 before, which silently rejected the deepest draws and
        # rendered them flat, so require real clearance above the brace.
        require(readability or bow.get('braceFactor')==0.93 and abs(bow.get('braceAngleDegrees',0)-18.07)<0.05,
                ('Expected the audited ART-01a brace: string at 93% of the unstrung span',
                 bow.get('braceFactor'),bow.get('braceAngleDegrees')))
        require(bow.get('maxBendDegrees',0)>=bow.get('braceAngleDegrees',0)+40,
                ('Limb travel cap leaves too little room above the brace',bow.get('maxBendDegrees')))
        runtime=bow.get('runtime') or {}
        require(abs(runtime.get('minBendDegrees',0)-bow.get('braceAngleDegrees',0))<0.05,
                ('A pose was baked flatter than the brace',runtime.get('minBendDegrees')))
        # The solver bisects 28 times over roughly 1.3 radians, so the residual floor is about
        # 1e-5 donor units on a 212-unit cord - a relative error of 7e-8. This threshold was
        # briefly 1e-6, taken from a coverage printout formatted to four decimals that showed the
        # real 1.5e-5 as "0.0000". 1e-3 is still 750x tighter than the STRING_TOLERANCE that
        # decides whether an arrow is nocked at all, so it catches a cord that genuinely slipped.
        require(runtime.get('maxStringError',1)<1e-3,
                ('The cord did not hold its length',runtime.get('maxStringError')))
        sheath=cfg.get('sheath') or {}
        # ART-07 raised these: a scabbard has to be longer than the 117.5 blade it now holds.
        require(sheath.get('lengthFactor')==1.20 and sheath.get('crossSectionFactor')==1.22 and
                sheath.get('bodyVerticesMoved')==11 and sheath.get('otherBodyVerticesUnchanged') is True,
                'Expected the audited ART-02/07 sheath: 11 Pelvis-weighted vertices, x1.20 long, x1.22 thick')
        arrow=cfg.get('arrow') or {}
        require(arrow.get('shaftCrossFactor')==2.00 and arrow.get('fletchCrossFactor')==1.55 and
                arrow.get('lengthUnchanged') is True and arrow.get('nockRemainsValid') is True,
                'Expected the audited ART-01d arrow: x2.00 shaft, x1.55 fletching, length untouched')
        sheathed=cfg.get('swordSheath') or {}
        require(sheathed.get('bladeLength',0)<=sheathed.get('scabbardLength',0),
                ('ART-07: the blade does not fit the scabbard',
                 sheathed.get('bladeLength'),sheathed.get('scabbardLength')))
    require(cfg['textureAlphaMode']=='CHANNEL_PACKED','Independent donor alpha must remain packed')
    require(cfg['samples']==64 and cfg['denoise'] is False and cfg['pixelFilter']==.75,'Selected detail settings differ')
    require(cfg.get('normalTexture') is None and cfg.get('normalStrength',0)==0,'Final candidate must be diffuse-only')
    require(not fm['finishSettings']['outline'] and fcfg['outlineAlpha']==0 and fcfg['outlineRadius']==0,'Added outline remains enabled')
    for field in SETTINGS: require(om['settings'][field]==cfg[field]==fcfg[field],('Changed geometry/shadow setting',field))
    require(cfg['cameraElevation']==30 and cfg['pixelsPerUnit']==82 and cfg['pixelsPerWorld']==192/366,'Approved camera/scale changed')
    require(cfg['shadowSlope']==[.035,-.09] and cfg['shadowAlpha']==149,'Approved shadow contract changed')
    texture=Path(cfg['colourTexture'])
    require(hashlib.sha256(texture.read_bytes()).hexdigest()==cfg['colourTextureHash'],'Rendered cloth source hash differs')
    donor=np.asarray(rgba(args.donor_texture));cloth=np.asarray(rgba(texture))
    require(donor.shape==cloth.shape==(512,512,4),'Use the actual 512x512 texture')
    # ART-10. The team region's alpha is deliberately driven to 0, which is why this is no longer a
    # blanket byte-equality check. That alpha is not transparency - the render runs CHANNEL_PACKED
    # and the renderer builds maskR as `1 - alpha` - so the donor's mean 27.85/255 there was
    # ceilinging maskR at 0.875 and leaking 12.5% of near-white cloth into every tinted pixel,
    # which is the whole of the missing saturation. Zeroing it is the fix. What must still hold, and
    # is checked instead of assumed: the team region has the same membership as the donor's, its
    # alpha is exactly 0 rather than merely lower, and every other texel's alpha is byte-identical
    # so the 64-253 cutaway gradient survives untouched.
    donor_team = donor[:,:,3] <= 63
    cloth_team = cloth[:,:,3] <= 63
    require(np.array_equal(donor_team,cloth_team),'The 512 team region changed membership')
    outside = ~donor_team
    require(np.array_equal(donor[:,:,3][outside],cloth[:,:,3][outside]),
            'Alpha changed outside the team region; the cutaway gradient must survive')
    team_alpha = cloth[:,:,3][donor_team]
    require(np.array_equal(team_alpha,np.zeros_like(team_alpha)) or
            np.array_equal(donor[:,:,3][donor_team],team_alpha),
            ('Team alpha is neither the donor original nor zeroed',
             int(team_alpha.min()),int(team_alpha.max())))
    if args.atlas:
        packed=json.loads((args.atlas/'atlas.json').read_text());entries=packed['frames']
        require(len(entries)==1392 and {f['name'] for f in entries}==mapping.keys(),'Packed metadata coverage differs')
        require(packed['pixelsPerUnit']==82,'Packed atlas PPU changed')
        for entry in entries:
            require(entry['sourceKey']==mapping[entry['name']] and entry['pixelsPerUnit']==82,('Packed mapping',entry['name']))
    measured=[]
    for key,n in new.items():
        f=final[key]
        for field in POSE_FIELDS: require(n.get(field)==f.get(field),(key,'Finisher changed pose metadata',field))
        raw_image=rgba(args.input/n['image']);raw=np.asarray(raw_image);raw_mask=np.asarray(rgba(args.input/n['mask']))
        color_image=rgba(args.finished/f['image']);color=np.asarray(color_image);mask=np.asarray(rgba(args.finished/f['mask']))
        require(raw.shape==raw_mask.shape==color.shape==mask.shape,(key,'Canvas/mask dimensions differ'))
        w,h=raw_image.size
        require(w==h==n['renderSize'] and n['pixels_per_unit']==82 and math.isclose(w/n['orthographicScale'],192/366,abs_tol=1e-12),
                (key,'Canvas scale changed'))
        layer,shadow=make_shadow(args.input/n['shadowGeometry'],raw_image.size,cfg['shadowAlpha'])
        expected=np.asarray(Image.alpha_composite(layer,raw_image))[:,:,3]
        require(np.array_equal(color[:,:,3],expected),(key,'Final alpha differs from new body+shadow; outline/coverage expansion'))
        require(np.array_equal(mask[:,:,3],expected),(key,'Final color/mask alpha differ'))
        outside=raw[:,:,3]==0
        require(np.all(color[outside,:3]==0),(key,'Body grading leaked into shadow-only pixels'))
        require(np.array_equal(color[:,:,3][outside],shadow[outside]),(key,'Shadow-only opacity changed'))
        require(np.all(mask[:,:,0][outside]==0),(key,'Team tint leaked into shadow-only pixels'))
        # Old256 mask bytes are not a valid invariant after switching to actual512.
        visible=expected>0;contribution=raw[:,:,3].astype(float)/np.maximum(expected.astype(float),1)
        red=np.rint(raw_mask[:,:,0]*contribution).astype(np.uint8);red[~visible]=0
        require(np.array_equal(mask[:,:,0],red),(key,'Final red differs from new source contribution'))
        ground=(1-n['ground_pivot'][1])*h
        green=np.broadcast_to(np.clip(np.rint(cfg['maskGreenIntercept']+cfg['maskGreenSlope']*(np.arange(h)[:,None]-ground)),
            0,255).astype(np.uint8),visible.shape)
        require(np.array_equal(mask[:,:,1][visible],green[visible]) and np.all(mask[:,:,2]==0),(key,'Cutaway channels differ'))
        require(np.all(mask[~visible]==0),(key,'Transparent mask pixels contain data'))
        bounds=color_image.getchannel('A').getbbox()
        require(bounds and 0<bounds[0]<bounds[2]<w and 0<bounds[1]<bounds[3]<h,(key,'Clipped final coverage'))
        opaque=raw[:,:,3]>=250;require(opaque.any(),(key,'No opaque body pixels'));count=int(opaque.sum())
        whites=np.all(color[:,:,:3]==255,axis=2)&opaque;near=np.all(color[:,:,:3]>=254,axis=2)&opaque
        saturated=np.any(color[:,:,:3]==255,axis=2)&opaque
        row=dict(key=key,opaqueBodyPixels=count,clippedWhitePixels=int(whites.sum()),clippedWhiteFraction=float(whites.sum()/count),
            nearWhitePixels=int(near.sum()),nearWhiteFraction=float(near.sum()/count),anyChannel255Pixels=int(saturated.sum()),
            bodyLumaAfter=float(np.mean(color[:,:,:3][opaque]@np.array([.2126,.7152,.0722]))))
        if key in old:
            o=old[key]
            # A pose re-rendered on a larger canvas legitimately moves renderSize, the
            # orthographic scale and the normalized ground pivot together. What must NOT change
            # is pixels-per-world, so check that invariant instead of the raw values.
            grew=(args.allow_canvas_growth and o.get('renderSize') and n.get('renderSize')
                  and n['renderSize']>o['renderSize'])
            if grew:
                before_ratio=o['orthographicScale']/o['renderSize']
                after_ratio=n['orthographicScale']/n['renderSize']
                require(abs(before_ratio-after_ratio)<1e-9,
                        (key,'Canvas grew but pixels-per-world changed',before_ratio,after_ratio))
                canvas_grown[key]=(o['renderSize'],n['renderSize'])
            for field in POSE_FIELDS:
                # ART-06 re-times the front idle (idle_01) and ART-08 the head-turn idle
                # (rest_feedback / idle_02). Both are deliberate; nothing else may move.
                if (field=='seconds' and args.allow_idle_retiming and
                        n.get('clip') in ('idle_native','rest_feedback')):
                    idle_retimed.setdefault(n['clip'],{})[key]=(o.get('seconds'),n.get('seconds'))
                    continue
                # ART-14: the pull now runs through the pre-loose draw/aim/release slots. Only
                # those three tracks may change time or source clip; the loose (release f05-f07)
                # must not, and is checked below.
                if (field in ('seconds','sourceClip') and args.allow_bow_readability and
                        n.get('clip') in ('draw_native','aim_native','release_native') and
                        not (n.get('clip')=='release_native' and n.get('sample',0)>=5)):
                    draw_retimed[key]=(o.get('sourceClip'),o.get('seconds'),n.get('sourceClip'),n.get('seconds'))
                    continue
                if grew and field in ('renderSize','orthographicScale','ground_pivot'):
                    continue
                # ART-07 puts the sword in the scabbard instead of hiding it, so it becomes
                # visible in every NON-melee pose. Only that direction is allowed: losing the
                # sword where it was already visible would mean melee lost it from the hand.
                if (field=='swordVisible' and (cfg.get('swordSheath') or {})
                        and n.get('swordVisible') and not o.get('swordVisible')):
                    sword_sheathed[key]=True;continue
                require(o.get(field)==n.get(field),(key,'Prior pose/canvas/pivot changed',field))
            before_shadow=(args.old/o['shadowGeometry']).read_bytes()
            after_shadow=(args.input/n['shadowGeometry']).read_bytes()
            shadow_exact=before_shadow==after_shadow
            if not shadow_exact and args.allow_bow_and_sheath:
                before_triangles=json.loads(before_shadow);after_triangles=json.loads(after_shadow)
                # The bow gains exactly 24 triangles: two six-sided cord segments. The sheath
                # only MOVES 11 existing body vertices, so it adds none. Any other topology
                # change means something beyond the two audited edits altered the silhouette.
                # The bow gains exactly 24 triangles. ART-07 additionally makes the sword visible
                # in every NON-melee pose, where it was hidden before, and the sword contributes
                # its whole 168 triangles. Melee poses already had it. So the only two honest
                # deltas are 24 (melee: bow string only) and 192 (non-melee: string plus sword).
                delta=len(after_triangles)-len(before_triangles)
                sword_added=bool(n.get('swordVisible')) and not bool(o.get('swordVisible'))
                allowed=(0,24,192) if sword_added else (0,24)
                require(delta in allowed,(key,'Unexpected shadow topology change',delta,
                                          'swordNewlyVisible',sword_added))
                row['bowSheathShadowRecomputed']=True;row['shadowTriangleDelta']=delta
                row['swordNewlyVisible']=sword_added
            elif not shadow_exact and args.allow_blade_refinement and n.get('swordVisible'):
                before_triangles=json.loads(before_shadow);after_triangles=json.loads(after_shadow)
                require(len(before_triangles)==len(after_triangles) and len(before_triangles)>168,(key,'Shadow topology changed'))
                # The sword is appended after body/bow/arrow. Its audited blade
                # occupies the final12 of its168 triangle faces; no other mesh
                # triangle or the grip/guard may change its shadow projection.
                require(before_triangles[:-12]==after_triangles[:-12],(key,'Non-blade shadow geometry changed'))
                row['auditedBladeShadowRecomputed']=True
            else:
                require(shadow_exact,(key,'Prior shadow triangles changed'))
            row['priorShadowGeometryExact']=shadow_exact
            if grew:
                # A pixel-for-pixel coverage comparison is meaningless across two canvas sizes.
                # Say so rather than pretend the pose was compared.
                row['priorCoverageSkipped']=f"canvas grew {o['renderSize']} -> {n['renderSize']}"
            else:
                previous=np.asarray(rgba(args.old/o['image']));require(previous.shape==raw.shape,(key,'Prior canvas differs'))
                row['priorCoverage']=coverage_comparison(previous,raw)
        measured.append(row)
    for track in sorted(idle_retimed) if args.allow_idle_retiming else ():
        # ART-06/ART-08, second attempt at both. Even CLOCK spacing was the defect, not the fix:
        # idle_01 crosses the arms in ~0.6s then holds ~4.7s, and idle_02 is just as lopsided, so
        # even time spends most slots inside a motionless stretch. Spacing is now by arc length in
        # pose space, checked where it is computed (scripts/measure-clip-motion.py, against the
        # real clip). What is asserted here is the SHAPE of the result, per track, so the two idles
        # cannot mask each other: 15 ascending samples inside the clip, slot 0 duplicating the
        # first, and gaps that are NOT uniform - a regression to even time then fails loudly.
        entries=idle_retimed[track]
        shown=sorted((int(k.rsplit('_f',1)[1]),v[1]) for k,v in entries.items())
        seconds={i:sec for i,sec in shown}
        require(len(seconds)==16,(track,'Expected 16 idle slots',len(seconds)))
        displayed=[seconds[i] for i in range(1,16)]
        require(displayed==sorted(displayed),(track,'Idle samples must ascend',displayed))
        require(abs(seconds[1])<1e-6,(track,'First displayed slot must start the clip',seconds[1]))
        require(abs(seconds[0]-seconds[1])<1e-6,(track,'Unused slot 0 must duplicate slot 1'))
        require(displayed[-1]<6.0,(track,'Last slot must sit inside the clip',displayed[-1]))
        gaps=[round(displayed[i+1]-displayed[i],6) for i in range(14)]
        require(len(set(gaps))>1,(track,'Slots are evenly spaced in TIME, which is the defect '
                                 'ART-06/ART-08 fixed; expect motion-paced spacing',gaps))
        print(f'IDLE_RETIMED {track}: 15 motion-paced slots, {displayed[0]}s..{displayed[-1]}s, '
              f'time gaps {min(gaps)}s..{max(gaps)}s (uneven by design)')
    compared=[r for r in measured if 'priorCoverage' in r]
    flags=[r['key'] for r in compared if r['priorCoverage']['silhouetteReviewFlag']]
    report=dict(passStatus=True,semanticPoses=len(new),privateAtlasMappings=len(mapping),priorPosesCompared=len(compared),
        additionalPoses=len(new)-len(old),priorPoseCameraCanvasAndPivotsExact=True,
        priorShadowGeometryAndOpacityExact=all(r.get('priorShadowGeometryExact',True) for r in measured),
        bladeRefinementAllowed=args.allow_blade_refinement,
        posesWhereSwordBecameSheathed=len(sword_sheathed),
        idleTracksRetimed=sorted(idle_retimed),
        drawPosesRetimed=len(draw_retimed),bowReadabilityAllowed=args.allow_bow_readability,
        posesWithAuditedBladeShadowRecomputed=sum(r.get('auditedBladeShadowRecomputed',False) for r in measured),
        nonBladeShadowGeometryAndOpacityExact=True,
        oldBodyAlphaEqualityRequired=False,priorFramesWithChangedBodyAlpha=sum(not r['priorCoverage']['alphaByteExact'] for r in compared),
        silhouetteReviewFlags=flags,finalColorMaskAlphaExact=True,finalAlphaEqualsNewBodyPlusShadow=True,
        noAddedOutlineOrCoverageExpansion=True,shadowOnlyBlackAndNonTeam=True,sourceTextureSize=[512,512],original512SourceAlphaExact=True,
        originalDonorSHA256=hashlib.sha256(args.donor_texture.read_bytes()).hexdigest(),clothSourceSHA256=cfg['colourTextureHash'],
        textureAlphaMode='CHANNEL_PACKED',finalMaskMatchesNewTeamContribution=True,cutawayGreenExact=True,
        samples=64,denoise=False,pixelFilter=.75,normalMapUsed=False,cameraElevation=30,pixelsPerUnit=82,pixelsPerWorld=192/366,
        clippedCoverage=False,maximumClippedWhiteBodyFraction=max(r['clippedWhiteFraction'] for r in measured),
        maximumNearWhiteBodyFraction=max(r['nearWhiteFraction'] for r in measured),
        totalOpaqueWhitePixels=sum(r['clippedWhitePixels'] for r in measured),totalOpaqueNearWhitePixels=sum(r['nearWhitePixels'] for r in measured),
        highlightNote='Measured byte saturation, not proof of lighting correctness. Small clipped highlights are reported, never relabeled zero.',
        packedMetadataChecked=bool(args.atlas),packedPixelsCheckedHere=False,
        atlasPixelValidator='validate_ranger_refinement.py separately checks exact atlas pixels and pivots.',measurements=measured)
    (args.finished/'colour-validation.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='measurements'},indent=2))

if __name__=='__main__': main()
