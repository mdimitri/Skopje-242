"""Parts -> one skinned Blender mesh + armature + props, UVs, poses, renders and export."""
import importlib, math, os
import numpy as np
import bpy, bmesh
from mathutils import Matrix, Vector
from sdf import rot
from body import BONES, PARENT, rigid, clean
from common import coronal
import people

C = np.array([[1,0,0],[0,0,-1],[0,1,0]], float)     # y-up/+z-facing -> Blender z-up/-y-facing

def lin(h):
    c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c] + [1]

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def material(hero, name, spec):
    n = f'{hero}_{name}'
    if n in bpy.data.materials: return bpy.data.materials[n]
    hexa, rough, metal = (spec + (.6, 0.))[:3] if isinstance(spec, tuple) else (spec, .7, 0.)
    m = bpy.data.materials.new(n)
    if m.node_tree is None: m.use_nodes = True
    b = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = lin(hexa); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    m.diffuse_color = lin(hexa); m.use_backface_culling = True
    return m

def armature(hero, sk, S):
    a = bpy.data.armatures.new(hero + '_rig'); o = bpy.data.objects.new(hero + '_rig', a)
    bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT')
    tail = {'pelvis': sk.J['torso'], 'torso': sk.J['head'], 'head': sk.J['head'] + (0, .25, 0)}
    for s in ('1', '-1'):
        tail |= {'thigh' + s: sk.J['calf' + s], 'calf' + s: sk.J['foot' + s], 'foot' + s: sk.J['foot' + s] + (0, -.02, .08),
                 'arm' + s: sk.J['fore' + s], 'fore' + s: sk.J['hand' + s], 'hand' + s: sk.J['hand' + s] + sk.dir * (int(s), 1, 1) * .08}
    for b in BONES:
        e = a.edit_bones.new(b); e.head = C @ sk.J[b] * S; e.tail = C @ np.asarray(tail[b], float) * S
        e.align_roll(Vector((0, -1, 0)) if not b.startswith('foot') else Vector((0, 0, 1)))
        if PARENT[b]: e.parent = a.edit_bones[PARENT[b]]
    bpy.ops.object.mode_set(mode='OBJECT'); o.show_in_front = True
    return o

def mesh_object(hero, name, parts, mats, S, rig, uvsize=1.):
    V, F, M, W, SM, seams, mode, boost, names = [], [], [], [], [], [], [], [], []
    for p in parts:
        if p.uv == 'head': coronal(p, None, .5 if 'Nose' in p.mat else .42)
        n = len(V); V += list(p.V); W += list(p.W if p.W is not None else rigid(len(p.V), p.bone or 'pelvis'))
        for f, m in zip(p.F, p.mat):
            if m not in names: names.append(m)
            F.append(tuple(i + n for i in f)); M.append(names.index(m)); SM.append(p.smooth); mode.append(p.uv); boost.append(p.boost)
        seams += [frozenset(i + n for i in e) for e in p.seams]
    me = bpy.data.meshes.new(f'{hero}_{name}')
    me.from_pydata([tuple(C @ np.asarray(v) * S) for v in V], [], F); me.update()
    for m in names: me.materials.append(material(hero, m, mats[m]))
    me.polygons.foreach_set('material_index', M); me.polygons.foreach_set('use_smooth', SM)
    ss = set(seams)
    o = bpy.data.objects.new(f'{hero}_{name}', me); bpy.context.scene.collection.objects.link(o)
    W = np.array(W)
    for bi, b in enumerate(BONES):
        ix = np.nonzero(W[:, bi])[0]
        if len(ix) == 0: continue
        g = o.vertex_groups.new(name=b)
        for i in ix: g.add([int(i)], float(W[i, bi]), 'REPLACE')
    # triangulate, sharp edges by angle, seams
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    tag = bm.faces.layers.int.new('uvmode'); bl = bm.faces.layers.float.new('boost')
    kinds = {'smart': 0, 'seams': 1, 'head': 2, 'front': 3}
    for f in bm.faces: f[tag] = kinds[mode[f.index]]; f[bl] = boost[f.index]
    for e in bm.edges:
        if frozenset(v.index for v in e.verts) in ss: e.seam = True
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    dead = [f for f in bm.faces if f.calc_area() < 1e-10]
    if dead: bmesh.ops.delete(bm, geom=dead, context='FACES_ONLY')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0) < math.radians(62) and e.link_faces[0].material_index == e.link_faces[1].material_index or e.calc_face_angle(0) < math.radians(35)
    bm.to_mesh(me); bm.free(); me.update()
    unwrap(o)
    m = o.modifiers.new('Armature', 'ARMATURE'); m.object = rig; o.parent = rig
    return o

def unwrap(o):
    bpy.context.view_layer.objects.active = o
    for x in bpy.context.selected_objects: x.select_set(False)
    o.select_set(True); me = o.data; me.uv_layers.new(name='UVMap')
    kind = np.zeros(len(me.polygons), int); me.attributes['uvmode'].data.foreach_get('value', kind)
    boost = np.zeros(len(me.polygons)); me.attributes['boost'].data.foreach_get('value', boost)
    def sel(mask):
        bpy.ops.object.mode_set(mode='OBJECT')
        me.vertices.foreach_set('select', np.zeros(len(me.vertices), bool)); me.edges.foreach_set('select', np.zeros(len(me.edges), bool))
        me.polygons.foreach_set('select', mask); bpy.ops.object.mode_set(mode='EDIT'); bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    if (kind == 0).any(): sel(kind == 0); bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=.004)
    if (kind == 3).any(): sel(kind == 3); bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=.004)
    if ((kind == 1) | (kind == 2)).any(): sel((kind == 1) | (kind == 2)); bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=.004)
    sel(np.ones(len(kind), bool)); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = me.uv_layers[0].data                    # faces get more texels
    for p in me.polygons:
        if boost[p.index] != 1:
            for l in p.loop_indices: uv[l].uv = uv[l].uv * float(boost[p.index])
    sel(np.ones(len(kind), bool)); bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, margin=.004, shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')
    for n in ('uvmode', 'boost'): me.attributes.remove(me.attributes[n])

# ---- posing: world rotations per bone, given relative to the parent with arms hanging straight down
def fk(sk, pose, root=(0, 0, 0)):
    """pose: bone -> 3x3 local rotation (game convention). -> bone -> (world rotation, world joint)"""
    out = {}
    for b in BONES:
        R = pose.get(b, np.eye(3)); par = PARENT[b]
        if par is None: out[b] = (R, sk.J[b] + np.asarray(root, float)); continue
        pr, pj = out[par]; offs = sk.J[b] - sk.J[par]
        if b[:4] in ('fore', 'hand'): offs = np.array((0, -np.linalg.norm(offs), 0))
        out[b] = (pr @ R, pj + pr @ offs)
    return out

def rest_rot(sk, b):
    if b[:3] in ('arm', 'for', 'han'):
        s = -1 if b.endswith('-1') else 1
        return rot(0, 0, s * (90 - sk.down))
    return np.eye(3)

def apply_pose(rig, sk, world, S, frame=None):
    arm = rig.data; Pm = {}
    for b in BONES:
        R, j = world[b]; D = R @ rest_rot(sk, b).T
        T = np.eye(4); T[:3, :3] = C @ D @ C.T; T[:3, 3] = C @ (j - D @ sk.J[b]) * S
        rest = np.array(arm.bones[b].matrix_local); Pm[b] = (T @ rest, rest)
        P, r = Pm[b]; par = PARENT[b]
        if par: pp, pr = Pm[par]; basis = np.linalg.inv(np.linalg.inv(pr) @ r) @ np.linalg.inv(pp) @ P
        else: basis = np.linalg.inv(r) @ P
        pb = rig.pose.bones[b]; pb.rotation_mode = 'QUATERNION'; pb.matrix_basis = Matrix(basis)
        if frame is not None:
            pb.keyframe_insert('rotation_quaternion', frame=frame)
            if b == 'pelvis': pb.keyframe_insert('location', frame=frame)
    bpy.context.view_layer.update()

def scene(w, h, spp=24, bg='d9c3a0'):
    s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.samples = spp; s.cycles.use_denoising = True
    s.cycles.max_bounces = 3; s.render.resolution_x, s.render.resolution_y = w, h; s.render.resolution_percentage = 100
    s.render.threads_mode = 'AUTO'; s.render.use_persistent_data = True
    s.view_settings.view_transform = 'Standard'
    if s.world is None: s.world = bpy.data.worlds.new('w')
    s.world.use_nodes = True
    bgn = next(n for n in s.world.node_tree.nodes if n.type == 'BACKGROUND'); bgn.inputs[0].default_value = lin(bg); bgn.inputs[1].default_value = .95
    if 'key' not in bpy.data.objects:
        for n, e, rx, rz, sz in (('key', 2.0, 48, -38, .25), ('rim', 1.1, 60, 150, .4)):
            l = bpy.data.lights.new(n, 'SUN'); l.energy = e; l.angle = sz; o = bpy.data.objects.new(n, l); s.collection.objects.link(o)
            o.rotation_euler = (math.radians(rx), 0, math.radians(rz))
        c = bpy.data.cameras.new('cam'); o = bpy.data.objects.new('cam', c); s.collection.objects.link(o); s.camera = o
    return s

def shot(path, yaw, center, height, w, h, pitch=4, spp=24, lens=85, bg='d9c3a0'):
    """yaw 0 = straight from the front; positive walks the camera towards the character's left"""
    s = scene(w, h, spp, bg); cam = s.camera; cam.data.lens = lens; cam.data.sensor_fit = 'VERTICAL'; cam.data.sensor_height = 24
    d = height * lens / 24; a, p = math.radians(yaw), math.radians(pitch)
    off = Vector((math.sin(a) * math.cos(p), -math.cos(a) * math.cos(p), math.sin(p))) * d
    c = Vector(center); cam.location = c + off; cam.rotation_euler = (-off).to_track_quat('-Z', 'Y').to_euler()
    s.render.filepath = path; bpy.ops.render.render(write_still=True)

def tri_count(o): return sum(len(p.vertices) - 2 for p in o.data.polygons)

def make(h):
    """h: a hero with a sculpt of its own (h_<hero>.py) or anybody from cast_people.py"""
    reset(); own = os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), f'h_{h}.py')); m = importlib.import_module('h_' + h) if own else people.module(h); n = people.file_name(h)
    parts, props = m.make(); rig = armature(n, m.sk, m.S)
    o = mesh_object(n, 'body', parts, m.MATS, m.S, rig); return m, rig, o, [mesh_object(n, k, q, m.MATS, m.S, rig) for k, q in props.items()]
