"""Heroes with their own skinned model: assets/heroes3d/<id>.glb (near), <id>_lod2.glb and <id>_lod1.glb (middle, far),
built by tools/heroes3d. characterart.mesh hands over the pose of the requested frame; here its rotations drive the model's own
skeleton, whose limbs are shorter than the shared one, and the hands and feet that must touch something (weapon, umbrella,
handlebars, pedals) are solved for this body. Pure numpy; metres, y up, facing +Z, left = +X until the last step."""
import json
import math
import os
import struct
from functools import lru_cache

import numpy as np

import characterart as C
import vehicles
import weaponart
from herobody import BONES, BONE_ID

DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'heroes3d')
HAND = {'maca': .1376, 'stojan': .1814, 'burek': .1792, 'bilder': .2200, 'nastavnica': .1490}      # hand length in metres
PARENT = {'pelvis': None, 'torso': 'pelvis', 'head': 'torso'}
for _s in ('1', '-1'):
    PARENT |= {'thigh'+_s: 'pelvis', 'calf'+_s: 'thigh'+_s, 'foot'+_s: 'calf'+_s,
               'arm'+_s: 'torso', 'fore'+_s: 'arm'+_s, 'hand'+_s: 'fore'+_s}
FISTS = {'1': np.array((-.20, -.62, 0.)), '-1': np.array((.20, -.62, 0.))}       # centre of the closed fist, per hand length, arm hanging down
STRIDE = 1.2                         # shorter legs take a wider swing in walk and run
BUSY, SCOOTER = 1, 2                # what the hands are doing besides the frame's own pose (characterart.mesh gets it as a hero's tone)
SCOOTER_BAR = (.35, .80)             # kick scooter's handlebar ahead of / above a rider standing on the deck
RECOIL = (1., .58, .22, 0.)
KEY_LIGHT = np.array((-.54, .72, .62)) / np.linalg.norm((-.54, .72, .62))
FILL_LIGHT = np.array((.62, .32, -.62)) / np.linalg.norm((.62, .32, -.62))
# Atlas swatch per material (characterart.atlas); everything else is smooth.
SWATCH = {'Skin': 7, 'Nose': 7, 'Hair': 6, 'HairSides': 6, 'HairRoots': 6, 'Dress': 5}
SWATCH_GAIN = {5: 1.05, 6: 1.08}         # these swatches are darker than plain: keep the model's own colour


def _unit(v):
    return v / max(1e-9, float(np.linalg.norm(v)))


def _rot(pitch=0., yaw=0., roll=0.):
    x, y, z = map(math.radians, (pitch, yaw, roll))
    cx, cy, cz, sx, sy, sz = math.cos(x), math.cos(y), math.cos(z), math.sin(x), math.sin(y), math.sin(z)
    return np.array(((cy*cz, -cy*sz, sy), (cx*sz + sx*sy*cz, cx*cz - sx*sy*sz, -sx*cy), (sx*sz - cx*sy*cz, sx*cz + cx*sy*sz, cx*cy)))


def _glb(path):
    with open(path, 'rb') as f:
        data = f.read()
    size = struct.unpack_from('<I', data, 12)[0]
    doc, blob = json.loads(data[20:20 + size]), data[28 + size:]

    def read(i):
        a = doc['accessors'][i]
        view = doc['bufferViews'][a['bufferView']]
        kind = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a['componentType']]
        width = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
        return np.frombuffer(blob, kind, a['count'] * width, view.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, width)
    return doc, read


class Model:
    """One detail level: vertices with 15 bone weights, and per triangle corner the vertex, atlas uv and colour."""

    def __init__(self, key, tier):
        doc, read = _glb(os.path.join(DIR, key + ('.glb' if tier == 3 else f'_lod{tier}.glb')))
        names = [doc['nodes'][j]['name'] for j in doc['skins'][0]['joints']]
        slot = np.array([BONE_ID[n] for n in names])
        bind = np.linalg.inv(read(doc['skins'][0]['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float))
        self.joint = {n: bind[i][:3, 3] for i, n in enumerate(names)}
        pos, nrm, uvs, rgb, weight, faces, part, self.materials, base = [], [], [], [], [], [], [], [], 0
        for node in doc['nodes']:
            if 'mesh' not in node:
                continue
            for p in doc['meshes'][node['mesh']]['primitives']:
                a, material = p['attributes'], doc['materials'][p['material']]
                name = material['name'].split('_', 1)[1]
                v, tile = read(a['POSITION']), SWATCH.get(name, 0)
                linear = np.array(material['pbrMetallicRoughness'].get('baseColorFactor', (1, 1, 1, 1))[:3])
                color = np.where(linear <= .0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - .055) * 255 * SWATCH_GAIN.get(tile, 1.)
                w, j = read(a['WEIGHTS_0']), slot[read(a['JOINTS_0'])]
                full = np.zeros((len(v), len(BONES)), np.float32)
                for k in range(4):
                    full[np.arange(len(v)), j[:, k]] += w[:, k]
                t = read(a['TEXCOORD_0']) % 1.
                uvs.append((t * .91 + .045 + (tile % 4, tile // 4)) / (4, 2))
                index = read(p['indices']).ravel()
                pos.append(v); nrm.append(read(a['NORMAL'])); weight.append(full); faces.append(index.astype(np.int64) + base)
                rgb.append(np.tile(color, (len(v), 1)))
                part.append(np.full(len(index), node['name'] != key + '_body'))
                self.materials += [name] * len(v)
                base += len(v)
        self.pos, self.nrm, self.weight = map(np.concatenate, (pos, nrm, weight))
        faces, prop = np.concatenate(faces), np.concatenate(part)
        self.rgb = np.concatenate(rgb).astype(np.float32)
        uvs = np.concatenate(uvs).astype(np.float32)
        self.faces = {True: faces[~prop], False: faces}                # hands busy: without what the hero carries
        self.uv = {busy: uvs[f] for busy, f in self.faces.items()}
        used = np.zeros(len(self.pos), bool); used[faces[prop]] = True
        self.body = ~used
        held = self.weight[used].sum(axis=0)
        self.held = {s for s in ('1', '-1') if held[BONE_ID['hand'+s]] or held[BONE_ID['torso']]}


@lru_cache(maxsize=None)
def model(key, tier):
    return Model(key, tier)


class Rig:
    """Measurements of one hero, from the full model."""

    def __init__(self, key):
        m = model(key, 3)
        self.J = J = m.joint
        self.hand = HAND[key]
        self.rest = {b: np.eye(3) for b in BONES}
        for s in ('1', '-1'):
            d = J['fore'+s] - J['arm'+s]
            for b in ('arm', 'fore', 'hand'):
                self.rest[b+s] = _rot(0, 0, math.degrees(math.atan2(d[0], -d[1])))
        self.off = {b: J[b] - J[p] if p else J[b] for b, p in PARENT.items()}
        for s in ('1', '-1'):
            for b in ('fore'+s, 'hand'+s):
                self.off[b] = np.array((0, -np.linalg.norm(self.off[b]), 0))
        self.upper, self.lower = -self.off['fore1'][1], -self.off['hand1'][1]
        self.thigh, self.shin = np.linalg.norm(self.off['calf1']), np.linalg.norm(self.off['foot1'])
        self.reach = self.upper + self.lower + .62 * self.hand
        p, w = m.pos[m.body], m.weight[m.body]
        foot = p[w[:, BONE_ID['foot1']] > .5] - J['foot1']
        self.soles = [np.array((0, foot[:, 1].min(), z)) for z in (foot[:, 2].min() * .8, foot[:, 2].max() * .8)]
        head = p[w[:, BONE_ID['head']] > .5]
        self.head_half, self.top = float(np.abs(head[:, 0]).max()), float(head[:, 1].max())
        # The first key of the avatar_pose animation, as rotations relative to the parent with the arms hanging down.
        doc, read = _glb(os.path.join(DIR, key + '.glb'))
        clip = next(a for a in doc['animations'] if a['name'].endswith('avatar_pose'))
        nodes = doc['nodes']
        up = {c: i for i, n in enumerate(nodes) for c in n.get('children', ())}
        turn = {c['target']['node']: read(clip['samplers'][c['sampler']]['output'])[0]
                for c in clip['channels'] if c['target']['path'] == 'rotation'}

        def world(i, posed):
            x, y, z, w_ = turn[i] if posed and i in turn else nodes[i].get('rotation', (0, 0, 0, 1))
            r = np.array(((1-2*(y*y+z*z), 2*(x*y-z*w_), 2*(x*z+y*w_)), (2*(x*y+z*w_), 1-2*(x*x+z*z), 2*(y*z-x*w_)),
                          (2*(x*z-y*w_), 2*(y*z+x*w_), 1-2*(x*x+y*y))))
            return world(up[i], posed) @ r if i in up else r
        at = {n['name']: i for i, n in enumerate(nodes)}
        turned = {b: world(at[b], True) @ world(at[b], False).T @ self.rest[b] for b in BONES}
        self.avatar = {b: turned[p].T @ turned[b] if p else turned[b] for b, p in PARENT.items()}

    def fk(self, pose, root):
        out = {}
        for b in BONES:
            p = PARENT[b]
            out[b] = (pose[b], self.off[b] + root) if p is None else (out[p][0] @ pose[b], out[p][1] + out[p][0] @ self.off[b])
        return out

    def _bend(self, start, target, first, second, pole):
        """Two-bone reach: middle joint and end point, bent toward pole; stretched out when the target is too far."""
        d = target - start
        length = min(max(float(np.linalg.norm(d)), abs(first - second) + .01), (first + second) * .995)
        d = _unit(d)
        along = (first**2 - second**2 + length**2) / (2 * length)
        return start + d * along + _unit(pole - d * (pole @ d)) * math.sqrt(max(0., first**2 - along**2)), start + d * length

    def arm(self, W, side, fist, pole=None):
        """Put the closed fist of side ('1' left, '-1' right) on a point, thumb side up / forward."""
        pole = np.array((.55 * int(side), -1., -.35)) if pole is None else np.asarray(pole, float)
        shoulder, wrist_to_fist, target = W['arm'+side][1], FISTS[side] * self.hand, np.asarray(fist, float)
        for _ in range(3):
            elbow, end = self._bend(shoulder, target, self.upper, self.lower + .62 * self.hand, pole)
            upper, fore = _limb(elbow - shoulder), _limb(end - elbow)
            target = np.asarray(fist, float) - fore @ (wrist_to_fist * (1, 0, 0))
        W['arm'+side] = upper, shoulder
        W['fore'+side] = fore, elbow
        W['hand'+side] = fore, elbow + fore @ self.off['hand'+side]

    def leg(self, W, side, ankle):
        hip = W['thigh'+side][1]
        knee, end = self._bend(hip, np.asarray(ankle, float), self.thigh, self.shin, np.array((.15 * int(side), .3, 1.)))
        W['thigh'+side] = _limb(knee - hip), hip
        W['calf'+side] = _limb(end - knee), knee
        W['foot'+side] = _rot(0, 12 * int(side)), end

    def fist(self, W, side):
        r, wrist = W['hand'+side]
        return wrist + r @ (FISTS[side] * self.hand)

    def within(self, W, point, spread=0.):
        """The nearest place to point that both fists can hold."""
        point = np.array(point, float)
        for _ in range(6):
            for side in ('1', '-1'):
                d = point - W['arm'+side][1]
                n = float(np.linalg.norm(d))
                if n > self.reach * .97 - spread:
                    point = W['arm'+side][1] + d * ((self.reach * .97 - spread) / n)
        return point


def _limb(down):
    """Rotation of a bone that points along down (-Y at rest), its front turned the way a forearm lifts."""
    y = -_unit(down)
    z = np.array((0., -y[2], y[1])) + (0., 0., .02)
    z = _unit(z - y * (y @ z))
    return np.column_stack((np.cross(y, z), y, z))


@lru_cache(maxsize=None)
def rig(key):
    return Rig(key)


def leg_ratio(key, scalar):
    """Leg length against the shared skeleton at scalar metres per sculpt unit."""
    return float((rig(key).thigh + rig(key).shin) / (.827 * scalar))


def is_free(frame):
    """Standing, walking or running with nothing else to do: the hero carries the things from the avatar picture."""
    return (frame == 12 or C.WALK_BASE <= frame < C.WALK_BASE + C.GAIT_STEPS or C.RUN_BASE <= frame < C.RUN_BASE + C.GAIT_STEPS
            or C.STROLL_BASE <= frame < C.STROLL_BASE + C.GAIT_STEPS or 20 <= frame <= 27 or 30 <= frame <= 37 or frame in (0, 1) or 6 <= frame <= 11)


def stride(key, scalar):
    """How much shorter the steps are than on the shared skeleton: between keeping its cadence and sliding no foot."""
    return math.sqrt(leg_ratio(key, scalar))


def hands(sim):
    """{hero arch: BUSY / SCOOTER} for the heroes on the street who are holding something of the game's."""
    out = {100 + p["lik"]: BUSY for p in getattr(sim, "remote_foot", {}).values() if p.get("weapon") in weaponart.BOXES}
    walker, car, missions = sim.walker, sim.car, getattr(sim, "missions", None)
    if sim.mode == "foot" and walker is not None:
        if walker.weapon in weaponart.BOXES or missions is not None and missions.carried_item():
            out[100 + sim.lik] = BUSY
    elif car is not None and vehicles.EXTRA[car.kind] == "kick":
        out[100 + sim.lik] = SCOOTER
    return out


def head(key):
    """Head and shoulders for the talking face (facerig): corner positions, normals, colours and material names, head corners
    first, and how many of them belong to the head. Scaled so that eyes and mouth sit where the shared head has them."""
    m, neck = model(key, 3), rig(key).J['head']
    names = np.array(m.materials)
    tri = m.faces[True].reshape(-1, 3)
    on_head = (m.weight[tri, BONE_ID['head']] > .5).all(axis=1)
    near = ~on_head & (m.pos[tri, 1].mean(axis=1) > neck[1] - .10) & (m.weight[tri][:, :, [BONE_ID['arm1'], BONE_ID['arm-1']]].max(axis=(1, 2)) < .5)
    ids = np.concatenate((tri[on_head].ravel(), tri[near].ravel()))
    lips = m.pos[names == 'Lips']
    mouth = np.array((0., lips[:, 1].mean(), lips[:, 2].max()))
    k = (.197 - .076) / float(m.pos[names == 'EyeWhite'][:, 1].mean() - mouth[1])
    return ((m.pos[ids] - mouth) * k + (0., .076, .150)).astype(np.float32), m.nrm[ids].copy(), m.rgb[ids].copy(), names[ids], 3 * int(on_head.sum())


def pose(key, bones, frame, scalar, busy, walk, run):
    """-> bone -> (world rotation, joint), weapon / hand points, whether the feet go on the ground. bones: characterart's pose."""
    g = rig(key)
    local = {b: bones[p][0].T @ bones[b][0] if p else bones[b][0] for b, p in PARENT.items()}
    ratio = leg_ratio(key, scalar)
    free = is_free(frame) and not busy
    root = np.zeros(3)
    if walk or run:
        for s in ('1', '-1'):
            t = local['thigh'+s]
            local['thigh'+s] = _rot((STRIDE - 1) * math.degrees(math.atan2(-t[1, 2], t[2, 2]))) @ t
    if free:
        if frame == 12:
            local = dict(g.avatar)
        else:                                              # carrying arms keep the avatar's hold and sway a little with the step
            for s in model(key, 3).held:
                lift = math.degrees(math.atan2(-local['arm'+s][1, 2], local['arm'+s][2, 2]))
                local |= {b+s: g.avatar[b+s] for b in ('arm', 'fore', 'hand')}
                local['arm'+s] = _rot(.12 * lift if len(model(key, 3).held) == 1 else 0.) @ local['arm'+s]
    if frame == 17 or 40 <= frame <= 47 or C.CPR_BASE <= frame < C.CPR_BASE + 4 or frame in (13, 14):
        root = bones['pelvis'][1] * scalar * ratio - g.off['pelvis']
    seated = frame in (13, 14)
    if seated:                                             # same saddle height as the shared body; lean until the hands reach the bars
        root = np.array((0., bones['thigh1'][1][1] * scalar - g.J['thigh1'][1], 0.))
        bars = {s: np.array((.26 * int(s), .97, .76)) for s in ('1', '-1')}
        torso, head = local['torso'], local['head']
        for lean in range(0, 31, 5):
            local['torso'], local['head'] = _rot(lean) @ torso, _rot(-.6 * lean) @ head
            W = g.fk(local, root)
            gap = np.linalg.norm(bars['1'] - W['arm1'][1]) - g.reach * .98
            if gap <= 0:
                break
        else:
            root[2] += min(.2, gap * 1.15)
    W = g.fk(local, root)
    grip = None
    shoulder = (W['arm1'][1] + W['arm-1'][1]) / 2
    recoil = 0.
    for base in (C.GUN2_FIRE_BASE, C.RPG_FIRE_BASE):
        if base <= frame < base + 4:
            recoil = RECOIL[frame - base]
    if seated:
        for s in ('1', '-1'):
            g.arm(W, s, bars[s])
            g.leg(W, s, bones['foot'+s][1] * scalar)
    elif C.GUN2_IDLE <= frame < C.GUN2_FIRE_BASE + 4:      # rifle along the body axis at chest height, left hand on the fore-end
        sling = C.GUN2_RUN_BASE <= frame < C.GUN2_RUN_BASE + 8
        right = np.array((shoulder[0] - .10, shoulder[1] - (.17 if sling else .09) + .03 * recoil, shoulder[2] + .62 * g.reach - .05 * recoil))
        ahead = np.array((math.sin(.35), 0., math.cos(.35))) if sling else np.array((0., 0., 1.))
        g.arm(W, '-1', right)
        left = right + ahead * .32
        d = left - W['arm1'][1]
        if np.linalg.norm(d) > g.reach * .98:              # as far along the barrel as this arm gets
            o = right - W['arm1'][1]
            b = float(o @ ahead)
            left = right + ahead * max(.12, -b + math.sqrt(max(0., b*b - o @ o + (g.reach * .98)**2)))
        g.arm(W, '1', left)
        grip = right + (0., .055, 0.)
    elif C.RPG_IDLE <= frame < C.RPG_FIRE_BASE + 4:        # the tube rests on the shoulder, outside the head
        at = np.array((min(-g.head_half - .09, W['arm-1'][1][0]) + W['head'][1][0], shoulder[1] + .13 + .04 * recoil, shoulder[2] + .20 - .06 * recoil))
        g.arm(W, '-1', at + (0., -.09, -.05))
        g.arm(W, '1', at + (.02, -.09, .36))
        grip = at
    elif C.GUN1_IDLE <= frame < C.GUN1_FIRE_BASE + 4:
        grip = g.fist(W, '-1') + (0., .055, 0.)
    elif 60 <= frame <= 67:                                # both fists on the bat handle
        psi = weaponart.swing_az((frame - 60 + .5) / 8)
        x, _, z = weaponart.swing_grip(psi)
        k = min(1., g.reach / .60)
        ahead = np.array((-math.sin(psi), 0., math.cos(psi)))
        grip = g.within(W, (-z * k, shoulder[1] - .06, x * k), .05)
        g.arm(W, '-1', grip + ahead * .045)
        g.arm(W, '1', grip - ahead * .045)
    elif C.SNIP_BASE <= frame < C.SNIP_BASE + 4:           # bolt cutters: one fist per handle
        spread = (.055, .02, .005, .035)[frame - C.SNIP_BASE]
        grip = g.within(W, (shoulder[0], shoulder[1] - .16, shoulder[2] + .80 * g.reach), .08)
        g.arm(W, '-1', grip + (-spread, .03, -.12))
        g.arm(W, '1', grip + (spread, -.03, -.16))
    elif 80 <= frame <= 88:                                # wrists together behind the back, where the renderer draws the cuffs
        for s in ('1', '-1'):
            g.arm(W, s, (.07 * int(s), min(.86, shoulder[1] - .05), -.21), (int(s), -.3, -.6))
    elif frame in (3, 16):                                 # hands up beside the head / arms thrown out in a jump
        lift, side = (.16, g.head_half + .10) if frame == 3 else (.02, g.head_half + .14)
        for s in ('1', '-1'):
            g.arm(W, s, (side * int(s), W['arm'+s][1][1] + lift, W['arm'+s][1][2] + .14))
    elif 40 <= frame <= 47:                                # crawling: hands no lower than the knees
        floor = min(W['calf'+s][1][1] for s in ('1', '-1')) - .02
        for s in ('1', '-1'):
            x, y, z = g.fist(W, s)
            g.arm(W, s, (x, max(y, floor), z), (int(s), .4, -.6))
    elif frame == 12 and busy == SCOOTER:
        for s in ('1', '-1'):
            g.arm(W, s, (.19 * int(s), SCOOTER_BAR[1], SCOOTER_BAR[0]))
    if C.is_umbrella_frame(frame):                         # shaft beside the head, canopy above it
        top = W['head'][1][1] + g.top - g.J['head'][1]
        g.arm(W, '1', (W['head'][1][0] + g.head_half + .06, max(W['arm1'][1][1] - .06, top - .72), W['arm1'][1][2] + .16))
    return W, grip, not seated and frame not in (16, 17)


def mesh(key, bones, frame, tier, scalar, busy, walk, run, with_normals):
    """Same result as characterart.mesh."""
    m, g = model(key, tier), rig(key)
    busy = busy or (0 if is_free(frame) else BUSY)
    W, held, planted = pose(key, bones, frame, scalar, busy, walk, run)
    turn = np.stack([W[b][0] @ g.rest[b].T for b in BONES])
    move = np.stack([W[b][1] - turn[i] @ g.J[b] for i, b in enumerate(BONES)])
    M = (m.weight @ np.concatenate((turn.reshape(-1, 9), move), axis=1).astype(np.float32))
    R = M[:, :9].reshape(-1, 3, 3)
    p = np.einsum('nij,nj->ni', R, m.pos) + M[:, 9:]
    n = np.einsum('nij,nj->ni', R, m.nrm)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    faces = m.faces[busy > 0]
    if 40 <= frame <= 55 or C.CPR_BASE <= frame < C.CPR_BASE + 4:
        ground = float(p[faces, 1].min())
    elif planted:
        ground = min(float((W['foot'+s][1] + W['foot'+s][0] @ c)[1]) for s in ('1', '-1') for c in g.soles)
        if walk or run:                                    # both feet off the ground at full stride: the body does not drop
            ground = min(ground, (.08 if run else .10) * scalar * leg_ratio(key, scalar))
    else:
        ground = 0.
    back = -float(p[m.body, 2].min()) if frame == 2 else 0.

    def game_space(q, point=True):
        q = np.stack((q[..., 2], q[..., 1] - ground * point, -q[..., 0]), axis=-1)
        if frame == 2:                                     # on the back
            q = np.stack((-q[..., 1], q[..., 0] + back * point, q[..., 2]), axis=-1)
        return q

    shade = .65 + .36*np.maximum(0., n @ KEY_LIGHT) + .13*np.maximum(0., n @ FILL_LIGHT)
    rgba = np.full((len(p), 4), 255, np.uint8)
    rgba[:, :3] = np.clip(m.rgb * shade[:, None] + 8, 0, 255)
    right, elbow, left = game_space(np.stack((g.fist(W, '-1') if held is None else held, W['fore-1'][1], g.fist(W, '1'))))
    grip = (tuple(map(float, right)), math.atan2(right[0] - elbow[0], elbow[1] - right[1]), tuple(map(float, left)))
    arrays = (game_space(p).astype(np.float32)[faces], m.uv[busy > 0], rgba[faces])
    if with_normals:
        arrays += (game_space(n, False).astype(np.float32)[faces],)
    return arrays, grip
