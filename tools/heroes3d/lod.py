"""python lod.py <hero> ...: assets/heroes3d/<hero>.glb -> <hero>_lod2.glb and <hero>_lod1.glb, the game's middle and far meshes.
Same rig, materials and mesh names as the full model, fewer triangles, no animations."""
import os, sys
import bpy

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'assets', 'heroes3d')
TRIANGLES = {2: 2100, 1: 760}                 # body only; the props shrink by the same ratio, down to 32 triangles

def tris(o): return sum(len(p.vertices) - 2 for p in o.data.polygons)

for hero in sys.argv[1:]:
    for level, target in TRIANGLES.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=os.path.join(DIR, hero + '.glb'))
        meshes = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith(hero)]
        for o in [o for o in bpy.data.objects if o.type == 'MESH' and o not in meshes]: bpy.data.objects.remove(o)      # the importer's bone widget
        body = next(o for o in meshes if o.name.endswith('_body'))
        ratio = target / tris(body)
        for o in meshes:
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.mesh.remove_doubles(threshold=1e-6)                         # glTF splits vertices at every UV seam and hard edge
            bpy.ops.object.mode_set(mode='OBJECT')
            m = o.modifiers.new('lod', 'DECIMATE'); m.ratio = ratio if o == body else min(1., max(ratio, 32 / tris(o))); m.use_collapse_triangulate = True
            if o == body:                                                       # small round pupils would be the first thing to go
                keep = {v for p in o.data.polygons if o.data.materials[p.material_index].name.endswith(('_Iris', '_Pupil')[level == 1:]) for v in p.vertices}
                g = o.vertex_groups.new(name='reduce'); g.add([v.index for v in o.data.vertices if v.index not in keep], 1., 'REPLACE')
                m.vertex_group = 'reduce'; m.vertex_group_factor = 1000
            bpy.ops.object.modifier_move_to_index(modifier='lod', index=0); bpy.ops.object.modifier_apply(modifier='lod')
        if 'reduce' in body.vertex_groups: body.vertex_groups.remove(body.vertex_groups['reduce'])
        for x in bpy.data.objects: x.select_set(x.type == 'ARMATURE' or x in meshes)
        bpy.ops.export_scene.gltf(filepath=os.path.join(DIR, f'{hero}_lod{level}.glb'), export_format='GLB', use_selection=True, export_animations=False,
                                  export_skins=True, export_yup=True, export_tangents=False)
        print(hero, level, {o.name: tris(o) for o in meshes})
