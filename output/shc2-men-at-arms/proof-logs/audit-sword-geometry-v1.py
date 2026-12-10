import bpy
from collections import Counter
from mathutils import Vector

bpy.ops.import_scene.fbx(
    filepath=r'C:\Users\danjo\source\repos\ranger-sprite-prototype\output\shc2-men-at-arms\sword-source-v1\source\arming sword 241012.fbx',
    use_image_search=False,
)
for obj in bpy.data.objects:
    if obj.type != 'MESH':
        continue
    points = [obj.matrix_world @ v.co for v in obj.data.vertices]
    minimum = tuple(round(min(p[i] for p in points), 5) for i in range(3))
    maximum = tuple(round(max(p[i] for p in points), 5) for i in range(3))
    normals = Counter(tuple(round(c, 1) for c in p.normal) for p in obj.data.polygons)
    print('SWORD_PART', obj.name, 'verts', len(points), 'faces', len(obj.data.polygons),
          'bounds', minimum, maximum, 'normals', normals.most_common(12))
