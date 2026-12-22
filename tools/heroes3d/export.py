"""python export.py <who> <out dir> [--mesh]: writes <who>.glb, <who>.blend, a UV guide, <who>.json and preview renders;
--mesh: no renders, and only the avatar pose as animation"""
import json, os, sys
import poses
from build import *
from PIL import Image, ImageDraw

def uv_guide(o, path, N=2048):
    im = Image.new('RGB', (N, N), (28, 28, 30)); d = ImageDraw.Draw(im); me = o.data; uv = me.uv_layers[0].data
    for p in me.polygons:
        c = me.materials[p.material_index].diffuse_color; c = tuple(int(255 * min(1, x) ** (1 / 2.2)) for x in c[:3])
        d.polygon([(uv[l].uv[0] * N, (1 - uv[l].uv[1]) * N) for l in p.loop_indices], fill=c, outline=(0, 0, 0))
    im.save(path)

def action(rig, name, frames, m, h):
    ad = rig.animation_data or rig.animation_data_create(); a = bpy.data.actions.new(f'{h}_{name}'); a.use_fake_user = True; ad.action = a
    for f, w in enumerate(frames): apply_pose(rig, m.sk, w, m.S, frame=1 + f * 2)
    t = ad.nla_tracks.new(); t.name = name; t.strips.new(name, 1, a); t.mute = True; ad.action = None

if __name__ == '__main__':
    h, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True); m, rig, o, ps = make(h); S = m.S; G = poses.CA; mesh_only = '--mesh' in sys.argv; who = people.file_name(h)
    bpy.context.scene.render.fps = 30
    action(rig, 'avatar_pose', [fk(m.sk, m.POSE)], m, h)
    if not mesh_only: action(rig, 'idle', [poses.world(h, 12, m.sk)], m, h)
    for n, base in (('walk', G.WALK_BASE), ('run', G.RUN_BASE)) if not mesh_only else (): action(rig, n, [poses.world(h, base + k % 16, m.sk) for k in range(17)], m, h)
    for pb in rig.pose.bones: pb.matrix_basis = Matrix()
    for x in bpy.context.selected_objects: x.select_set(False)
    for x in [rig, o] + ps: x.select_set(True)
    bpy.ops.export_scene.gltf(filepath=f'{out}/{who}.glb', export_format='GLB', use_selection=True, export_animation_mode='NLA_TRACKS', export_skins=True, export_yup=True, export_apply=False, export_materials='EXPORT', export_tangents=False)
    bpy.ops.wm.save_as_mainfile(filepath=f'{out}/{who}.blend', compress=True)
    uv_guide(o, f'{out}/{who}_uv.png')
    info = dict(hero=h, triangles={x.name: tri_count(x) for x in [o] + ps}, vertices=len(o.data.vertices), height_m=round(max(v.co.z for v in o.data.vertices), 3), materials=[x.name for x in o.data.materials], prop_materials={x.name: [y.name for y in x.data.materials] for x in ps})
    json.dump(info, open(f'{out}/{who}.json', 'w'))
    if mesh_only: sys.exit()
    v = m.VIEW; c = (0, 0, v['cy'] * S); H = v['h'] * S; pt = v.get('pitch', 4); T = {b: rest_rot(m.sk, b) if b.startswith('arm') else np.eye(3) for b in BONES}
    apply_pose(rig, m.sk, fk(m.sk, m.POSE), S); shot(f'{out}/{h}_avatar.png', v['yaw'], c, H, 700, 1000, pitch=pt, spp=20)
    for x in ps: x.hide_render = True
    ims = []
    for n, f in (('walk', G.WALK_BASE), ('run', G.RUN_BASE), ('aim', G.GUN1_IDLE), ('rifle', G.GUN2_IDLE), ('punch', G.PUNCH_BASE + 1), ('sit', 13)):
        apply_pose(rig, m.sk, poses.world(h, f, m.sk), S); shot(f'{out}/{h}_p.png', 50, (0, 0, .53 * S), 1.24 * S, 420, 560, spp=8); ims.append(Image.open(f'{out}/{h}_p.png').convert('RGB'))
    W = Image.new('RGB', (420 * len(ims), 560)); [W.paste(i, (420 * k, 0)) for k, i in enumerate(ims)]; W.save(f'{out}/{h}_poses.png'); os.remove(f'{out}/{h}_p.png')
    for x in ps: x.hide_render = False
    clay = bpy.data.materials.new('clay'); clay.use_nodes = True; next(n for n in clay.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.55, .55, .55, 1)
    ob = [o] + ps
    for q in ob:
        for i in range(len(q.data.materials)): q.data.materials[i] = clay
        w = q.modifiers.new('w', 'WIREFRAME'); w.thickness = .0016; w.use_replace = False; w.use_even_offset = False; w.material_offset = 1; k = len(q.data.materials)
        blk = bpy.data.materials.get('wire') or bpy.data.materials.new('wire'); blk.use_nodes = True; next(n for n in blk.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.02, .02, .02, 1)
        q.data.materials.append(blk); w.material_offset = k
    apply_pose(rig, m.sk, fk(m.sk, T), S)
    shot(f'{out}/{h}_wire.png', 25, c, H, 700, 1000, pitch=4, spp=12)
