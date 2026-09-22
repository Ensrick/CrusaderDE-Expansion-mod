import bpy,json
from pathlib import Path
root=Path(r'C:/Users/danjo/source/repos/ranger-sprite-prototype')
bpy.ops.wm.open_mainfile(filepath=str(root/'output/ranger-sword-actions.blend'))
records=[]
for objname in ('Ranger','RangerBow'):
    ob=bpy.data.objects[objname]
    for mat in ob.data.materials:
        for node in mat.node_tree.nodes:
            if node.type!='TEX_IMAGE':continue
            img=node.image
            values=list(img.pixels)
            candidates=[]
            for i in range(0,len(values),4):
                if values[i+3]<.1 and max(values[i:i+3])>.15:
                    candidates.append(dict(x=(i//4)%img.size[0],y=(i//4)//img.size[0],rgba=values[i:i+4]))
                    if len(candidates)>=5:break
            records.append(dict(object=objname,image=img.name,alphaMode=img.alpha_mode,
                colourSpace=img.colorspace_settings.name,size=list(img.size),
                links=[str(l.from_node.name)+'.'+l.from_socket.name+' -> '+l.to_node.name+'.'+l.to_socket.name for l in mat.node_tree.links],
                candidates=candidates))
(root/'output/team-color-audit/blender-image-alpha.json').write_text(json.dumps(records,indent=2))
print('ALPHA_AUDIT',json.dumps(records))
