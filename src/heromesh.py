"""The skinned models of the heroes and street roles: assets/heroes3d/<name>.glb (near), <name>_lod2.glb and <name>_lod1.glb (middle, far),
built by tools/heroes3d. characterart.mesh hands over the pose of the requested frame; here its rotations drive the model's own
skeleton, whose limbs are shorter than the shared one, and the hands and feet that must touch something (weapon, umbrella,
handlebars, pedals) are solved for this body. Pure numpy; metres, y up, facing +Z, left = +X until the last step."""
import json
import math
import os
import struct
from functools import lru_cache

import numpy as np

import actions
import characterart as C
import vehicles
import weaponart
from herobody import BONES, BONE_ID

DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'heroes3d')
# hand length in metres
HAND = {'maca': .1376, 'stojan': .1814, 'burek': .1792, 'bilder': .2200, 'nastavnica': .1490,
        'kumplung': 0.1799, 'mile': 0.1781, 'influenser': 0.1816, 'influenserka': 0.1482, 'tetkica': 0.1621, 'baba': 0.1478,
        'dedo': 0.1638, 'pandur': 0.1852, 'doktor': 0.1816, 'mali': 0.112, 'radnik': 0.1852, 'boza': 0.171, 'fitka': 0.1497,
        'shmizla': 0.1482, 'palavko': 0.1169, 'srednoskolec': 0.1621, 'vojnik': 0.1816, 'navivac': 0.1781, 'administratorka': 0.1406,
        'Baba': 0.1549, 'Biznismen': 0.1816, 'Navivach': 0.1781, 'Buregdzija': 0.1727, 'Dostavuvach': 0.1781, 'Chichko': 0.1781,
        'Student': 0.1727, 'Dete': 0.112, 'Rabotnik': 0.1781, 'Devojka': 0.1452, 'Ti': 0.1781, 'Pandur': 0.1852, 'Parkingar': 0.1781,
        'Pop': 0.1781, 'Hipster': 0.1781, 'Influenser': 0.1781, 'Telefonash': 0.1781, 'Penzioner': 0.1656, 'Kafana Chicko': 0.1781,
        'Turist': 0.1781, 'Gastarbajter': 0.1816, 'Majka so Kolichka': 0.1452, 'Partiski Aktivist': 0.1781, 'Advokat': 0.1816,
        'Teretana Brat': 0.1852, 'Kiosk Chika': 0.1452, 'Ribar': 0.1781, 'Golabar': 0.1692, 'Komunalec': 0.1781, 'Nevesta': 0.1452,
        'Jogger': 0.1781, 'Paramedik': 0.1781, 'Vojnik': 0.1816, 'Patar': 0.1781, 'Obezbeduvanje': 0.187, 'Velosipedist': 0.1781,
        'Dedo na Kolo': 0.1692, 'Moped Tomos': 0.1781, 'Glovo Skuter': 0.1781, 'Trotinet Dete': 0.1054, 'E-Trotinet Hipster': 0.1781,
        'Skejter': 0.1781, 'Rolerash': 0.1781, 'Kocija': 0.1692}
from original_motion import HANDHELD, GESTURES
from street_cast import SCALES
HAND.update({key: .090 * 1.68 * scale for key, scale in SCALES.items()})
HAND.update({"Kiosk Chika": .106 * 1.68 * .96, "Golabar": .106 * 1.68 * .95})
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
# The live part of the face, in the units of the talking face window (facerig): the mouth line sits at FACE_MOUTH.
FACE_MOUTH = np.array((0., .076, .150))
JAW_DROP = .05                       # how far a wide open mouth pulls the chin down
EYES = ('EyeWhite', 'Iris', 'Pupil')
_EYES_SET = frozenset(EYES)
JAW_STILL = ('Nose', 'Hair', 'Frame', 'Gold', 'Pearl', 'Metal', 'Lens', 'Hat', 'Hood', 'Kerchief', 'White', 'Veil') + EYES      # never pulled down with the chin
_JAW_STILL_SET = frozenset(JAW_STILL)
CAVITY, TONGUE, TEETH = (92, 16, 28), (205, 84, 96), (240, 236, 224)
EYE_YAW, EYE_PITCH = math.radians(27), math.radians(16)      # how far the eyes turn in the head


def file_name(key):
    """Street roles have a prefix: some differ from a hero only by a capital letter."""
    return key if key.islower() else 'npc-' + key.lower().replace(' ', '-')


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


def ellipsoid(rings, segs):
    """Triangle corners of a unit sphere (also its normals)."""
    a, b = np.meshgrid(np.linspace(-math.pi / 2, math.pi / 2, rings + 1), np.linspace(0, math.tau, segs + 1), indexing='ij')
    q = np.stack((np.cos(a) * np.sin(b), np.sin(a), np.cos(a) * np.cos(b)), axis=-1)
    return np.stack((q[:-1, :-1], q[1:, 1:], q[1:, :-1], q[:-1, :-1], q[:-1, 1:], q[1:, 1:]), axis=2).reshape(-1, 3).astype(np.float32)


def jaw_weight(p, material):
    """How much of the jaw's drop each point p (face units) follows: the chin and lower lip slide down from the mouth line, the
    corners stretch. -> weights, half width of the mouth's inside"""
    ax, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    wide = float(ax[material == 'Lips'].max())
    covered = ((material == 'Mask') & (y > FACE_MOUTH[1])).any()          # a scarf over the mouth: nothing shows inside
    soft = .010 + .05 * np.clip(ax / wide, 0, 1) ** 2
    t = np.clip((FACE_MOUTH[1] + soft * .5 - y) / soft, 0, 1)
    f = np.clip((z + .02) / .08, 0, 1)
    still = np.fromiter((m in _JAW_STILL_SET for m in material), np.bool_, len(material))
    return t * t * (3 - 2 * t) * f * f * (3 - 2 * f) * ~still, 0. if covered else wide


def mouth_inside(wide, jaw, tongue=0.):
    """(centre, radii) of the cavity, tongue and teeth, which show between the lips of an open mouth; face units."""
    none = (0., 0., 0.)
    if jaw <= .06:
        return ((FACE_MOUTH, none),) * 3
    return (((0, .076 - jaw * .025, .144), (wide * (.5 + .2 * jaw), .026 * jaw, .014)),
            ((0, .076 - jaw * .042 - tongue * .012, .147 + tongue * .02), (wide * .32, .006 + .004 * tongue, .014 + .02 * tongue)),
            ((0, .073, .151), (wide * .42, .005, .010) if jaw > .2 else none))


INSIDE = [ellipsoid(4, 8), ellipsoid(3, 6), ellipsoid(2, 6)]           # cavity, tongue, teeth of the models on the street
INSIDE_N = np.concatenate(INSIDE)
INSIDE_RGB = np.concatenate([np.tile(np.array(c) * .95, (len(q), 1)) for q, c in zip(INSIDE, (CAVITY, TONGUE, TEETH))]).astype(np.uint8)


class Model:
    """One detail level: vertices with 15 bone weights, and per triangle corner the vertex, atlas uv and colour."""

    def __init__(self, key, tier):
        doc, read = _glb(os.path.join(DIR, file_name(key) + ('.glb' if tier == 3 else f'_lod{tier}.glb')))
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
                part.append(np.full(len(index), node['name'] != file_name(key) + '_body'))
                self.materials += [name] * len(v)
                base += len(v)
        self.pos, self.nrm, self.weight = map(np.concatenate, (pos, nrm, weight))
        faces, prop = np.concatenate(faces), np.concatenate(part)
        self.rgb = np.concatenate(rgb).astype(np.float32)
        uvs = np.concatenate(uvs).astype(np.float32)
        # The live face: what the eyes and the jaw move, kept as the last triangles so that one upload changes it.
        names, on_head = np.array(self.materials), self.weight[:, BONE_ID['head']]
        self.eyes = np.fromiter((m in _EYES_SET for m in self.materials), np.bool_, len(self.materials))
        lips = self.pos[names == 'Lips']
        self.mouth = np.array((0., lips[:, 1].mean(), lips[:, 2].max()))
        self.face_scale = (.197 - FACE_MOUTH[1]) / float(self.pos[names == 'EyeWhite'][:, 1].mean() - self.mouth[1])
        self.jaw, self.mouth_wide = jaw_weight((self.pos - self.mouth) * self.face_scale + FACE_MOUTH, names)
        self.jaw *= on_head
        order = np.argsort((self.eyes | (self.jaw > 0))[faces.reshape(-1, 3)].any(axis=1), kind='stable')
        faces, prop = faces.reshape(-1, 3)[order].ravel(), prop.reshape(-1, 3)[order].ravel()
        self.live = 3 * int((self.eyes | (self.jaw > 0))[faces.reshape(-1, 3)].any(axis=1).sum())
        self.faces = {True: faces[~prop], False: faces}                # hands busy: without what the hero carries
        self.uv = {busy: uvs[f] for busy, f in self.faces.items()}
        used = np.zeros(len(self.pos), bool); used[faces[prop]] = True
        self.body = ~used
        held = self.weight[used].sum(axis=0)
        self.held = {s for s in ('1', '-1') if held[BONE_ID['hand'+s]] or held[BONE_ID['torso']] or held[BONE_ID['pelvis']]}
        self.held_hands = {s for s in ('1', '-1') if held[BONE_ID['hand'+s]] + held[BONE_ID['fore'+s]] > 1}

    @lru_cache(maxsize=None)
    def of(self, material):
        return np.array(self.materials) == material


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
        doc, read = _glb(os.path.join(DIR, file_name(key) + '.glb'))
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


@lru_cache(maxsize=None)
def _leg_length(key):
    """Total thigh + shin length read directly from the GLB bind matrices (~0.08 ms vs ~60 ms full Model parse)."""
    doc, read = _glb(os.path.join(DIR, file_name(key) + '.glb'))
    names = [doc['nodes'][j]['name'] for j in doc['skins'][0]['joints']]
    bind = np.linalg.inv(read(doc['skins'][0]['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float))
    J = {n: bind[i][:3, 3] for i, n in enumerate(names)}
    return float(np.linalg.norm(J['calf1'] - J['thigh1']) + np.linalg.norm(J['foot1'] - J['calf1']))


def leg_ratio(key, scalar):
    """Leg length against the shared skeleton at scalar metres per sculpt unit."""
    return float(_leg_length(key) / (.827 * scalar))


def is_free(frame):
    """Standing, walking or running with nothing else to do: the hero carries the things from the avatar picture."""
    act = actions.decode(frame)
    if act is not None:
        return act[0] != actions.RIDE
    return (frame == 12 or C.WALK_BASE <= frame < C.WALK_BASE + C.GAIT_STEPS or C.RUN_BASE <= frame < C.RUN_BASE + C.GAIT_STEPS
            or C.STROLL_BASE <= frame < C.STROLL_BASE + C.GAIT_STEPS or 20 <= frame <= 27 or 30 <= frame <= 37 or frame in (0, 1) or 6 <= frame <= 11)


def prop_hands(key):
    """Hands that carry something from the avatar picture: '1' left, '-1' right."""
    return model(key, 3).held_hands


def is_fight(frame):
    return C.PUNCH_BASE <= frame < C.KICK_BASE + 4 or actions.UMB_FIGHT <= frame < actions.UMB_FIGHT + 4


def keeps_props(key, frame):
    """The model is drawn with its own things: at ease, or swinging one of them in a fight."""
    # Stow street tools during unrelated actions (e.g. answering a call
    # with a rolling pin). Leave them in the hand for both personal clips.
    if key in SCALES or key in HANDHELD:
        act = actions.decode(frame)
        if act is not None:
            if key in HANDHELD:
                return act[1] in (GESTURES[key].gesture, GESTURES[key].name)
            return act[1] in (actions.ROLES[key].gesture, actions.MOTIONS[key].name)
    return is_free(frame) or is_fight(frame) and bool(prop_hands(key))


def stride(key, scalar):
    """How much shorter the steps are than on the shared skeleton: between keeping its cadence and sliding no foot."""
    return math.sqrt(leg_ratio(key, scalar))


def hands(sim):
    """{hero arch: BUSY / SCOOTER} for the heroes on the street who are holding something of the game's."""
    out = {100 + p["lik"]: BUSY for p in getattr(sim, "remote_foot", {}).values() if p.get("weapon") in weaponart.BOXES}
    walker, car, missions = sim.walker, sim.car, getattr(sim, "missions", None)
    if sim.mode == "foot" and walker is not None:
        if walker.weapon in weaponart.BOXES or missions is not None and missions.carried_item():
            out[100 + getattr(sim, "lik", 0)] = BUSY
    elif car is not None and vehicles.EXTRA[car.kind] == "kick":
        out[100 + getattr(sim, "lik", 0)] = SCOOTER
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
    return ((m.pos[ids] - m.mouth) * m.face_scale + FACE_MOUTH).astype(np.float32), m.nrm[ids].copy(), m.rgb[ids].copy(), names[ids], 3 * int(on_head.sum())


def pose(key, bones, frame, scalar, busy, walk, run):
    """-> bone -> (world rotation, joint), weapon / hand points, whether the feet go on the ground. bones: characterart's pose."""
    g = rig(key)
    local = {b: bones[p][0].T @ bones[b][0] if p else bones[b][0] for b, p in PARENT.items()}
    ratio = leg_ratio(key, scalar)
    act_frame, frame = frame, actions.base_frame(frame)
    free = keeps_props(key, act_frame) and not busy
    swinging = free and is_fight(act_frame)
    root = np.zeros(3)
    if walk or run:
        for s in ('1', '-1'):
            t = local['thigh'+s]
            local['thigh'+s] = _rot((STRIDE - 1) * math.degrees(math.atan2(-t[1, 2], t[2, 2]))) @ t
    if free:
        if frame == 12:
            local = dict(g.avatar)
        elif swinging:                                     # the other arm keeps the avatar's hold while one swings
            for s in model(key, 3).held:
                local |= {b+s: g.avatar[b+s] for b in ('arm', 'fore', 'hand')}
        else:                                              # carrying arms keep the avatar's hold and sway a little with the step
            for s in model(key, 3).held:
                lift = math.degrees(math.atan2(-local['arm'+s][1, 2], local['arm'+s][2, 2]))
                local |= {b+s: g.avatar[b+s] for b in ('arm', 'fore', 'hand')}
                local['arm'+s] = _rot(.12 * lift if len(model(key, 3).held) == 1 else 0.) @ local['arm'+s]
    riding, bench = frame in (70, 71), key[0].isupper() and frame in (13, 14)
    if riding or bench:                                    # on the game's own vehicle or a bench: hips where the shared body has them
        for s in ('1', '-1'):
            root += (bones['thigh'+s][1] * scalar - g.J['thigh'+s]) * (0, .5, .5)
    if bench:
        local |= {'torso': _rot(-4), 'head': _rot(4)}
        for s in ('1', '-1'):
            local |= {'thigh'+s: _rot(-74, 0, 5 * int(s)), 'calf'+s: _rot(74), 'foot'+s: _rot()}
    if riding:                                             # standing on it: the shorter legs come down to the deck
        ankle, hip = bones['foot1'][1] * scalar, bones['thigh1'][1] * scalar
        if np.linalg.norm(hip - ankle) > .9 * .827 * scalar:
            root[1] -= max(0., np.linalg.norm(hip - ankle) - .97 * (g.thigh + g.shin))
    if frame == 17 or 40 <= frame <= 47 or C.CPR_BASE <= frame < C.CPR_BASE + 4:
        root = bones['pelvis'][1] * scalar * ratio - g.off['pelvis']
    cycling = C.PEDAL_BASE <= frame < C.PEDAL_BASE + C.PEDAL_STEPS
    seated = cycling or (frame in (13, 14) and not bench)
    if seated:                                             # on the saddle, short people too; lean until the hands reach the bars
        size = max(scalar, .88)
        root = np.array((0., bones['thigh1'][1][1] * size - g.J['thigh1'][1], 0.))
        bars = {s: np.array((.26 * int(s), .97, .76)) for s in ('1', '-1')}
        torso, head = local['torso'], local['head']
        for lean in range(0, 31, 5):
            local['torso'], local['head'] = _rot(lean) @ torso, _rot(-.6 * lean) @ head
            W = g.fk(local, root)
            gap = np.linalg.norm(bars['1'] - W['arm1'][1]) - g.reach * .98
            if gap <= 0:
                break
        else:
            root[2] += min(.32, gap * 1.15)
    act = actions.decode(act_frame)
    if act is not None:
        (_, _, _, _, ta, tb, ha, hb), strength, u = actions.motion(act_frame)
        k = .5 - .5 * math.cos(math.tau * u)
        for bone, a, b in (('torso', ta, tb), ('head', ha, hb)):
            local[bone] = _rot(*(strength * (np.array(a) + k * (np.array(b) - a)))) @ local[bone]
    if actions.is_shake(act_frame):                        # head up to look, shaken along with the water, tucked away while folding
        pose_ = (act_frame - actions.UMB_SHAKE) // 16
        tilt = {1: (0, 0, 9), 2: (0, 0, -9), 3: (6, 0, 0), 4: (10, 14, 0), 5: (10, -14, 0), 6: (-18, 0, 0), 7: (-22, -12, 0), 8: (8, -20, 6)}
        local['head'] = _rot(*tilt.get(pose_, (0, 0, 0))) @ local['head']
    W = g.fk(local, root)
    grip = None
    shoulder = (W['arm1'][1] + W['arm-1'][1]) / 2
    recoil = 0.
    for base in (C.GUN2_FIRE_BASE, C.RPG_FIRE_BASE):
        if base <= frame < base + 4:
            recoil = RECOIL[frame - base]
    if riding:
        for s in ('1', '-1'):
            g.leg(W, s, bones['foot'+s][1] * scalar)
            turn, wrist = bones['hand'+s]
            g.arm(W, s, (wrist + turn @ (0, -.04, .017)) * scalar)
    elif bench:                                            # hands on the knees
        for s in ('1', '-1'):
            g.arm(W, s, W['calf'+s][1] + (0., .07, -.04))
    elif seated:
        for s in ('1', '-1'):
            g.arm(W, s, bars[s])
            if cycling:
                # Chainring (.02, .28) relative to saddle x=-.30. Ankles sit behind and above the pedals.
                a = math.tau * (frame - C.PEDAL_BASE) / C.PEDAL_STEPS
                hip = W['thigh'+s][1]
                reach = g.thigh + g.shin
                r = min(.155, .21 * reach) * int(s)
                centre = np.array((.145 * int(s), .37, .22))
                delta = centre - hip
                centre = hip + delta * min(1., (.98 * reach - abs(r)) / np.linalg.norm(delta))
                g.leg(W, s, centre + (0., r * math.cos(a), r * math.sin(a)))
            else:
                g.leg(W, s, bones['foot'+s][1] * size)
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
    if act is not None:
        _gesture(g, W, key, act_frame)
    elif swinging and act_frame < actions.UMB_FIGHT:       # wind up over the head, strike forward, follow through
        s = '1' if prop_hands(key) == {'1'} else '-1'
        up, ahead, out = ((.34, -.05, .2), (.3, .35, .14), (-.06, .8, .02), (-.34, .55, -.05))[(act_frame - C.PUNCH_BASE) % 4]
        shoulder = W['arm'+s][1]
        g.arm(W, s, shoulder + (out * int(s), up, ahead * g.reach), (int(s), -.4, -.5))
    if C.is_umbrella_frame(frame) or actions.UMB_FIGHT <= act_frame < actions.UMB_FIGHT + 4:
        top = W['head'][1][1] + g.top - g.J['head'][1]
        at = np.array((W['head'][1][0] + g.head_half + .06, max(W['arm1'][1][1] - .06, top - .72), W['arm1'][1][2] + .16))
        if actions.UMB_FIGHT <= act_frame < actions.UMB_FIGHT + 4:       # raised high, then jabbed out and down
            at = W['arm1'][1] + np.array(((.2, .3, .02), (.12, .26, .3), (.0, -.02, g.reach), (-.05, -.18, g.reach * .85))[act_frame - actions.UMB_FIGHT])
        if actions.is_shake(act_frame):
            pose_ = (act_frame - actions.UMB_SHAKE) // 16
            shoulder = W['arm1'][1]
            if pose_ in (1, 2):                            # wrist to either side
                at = at + ((.09 if pose_ == 1 else -.05), .02, .03)
            elif pose_ in (3, 4, 5):                       # held out low in front, pumped up and down
                at = shoulder + np.array((.02, {3: -.3, 4: -.17, 5: -.42}[pose_], g.reach * .8))
            elif pose_ == 6:
                at = at + (-.03, .15, .04)
            elif pose_ in (7, 8):                          # the other hand out, palm up to the sky
                g.arm(W, '-1', W['arm-1'][1] + np.array((-.12, -.12 if pose_ == 7 else -.02, g.reach * .85)), (-1, -1., -.2))
        g.arm(W, '1', at)
    return W, grip, not (seated or riding or bench) and frame not in (16, 17)


def _gesture(g, W, key, frame):
    """Bring the hands to the places of an action's clip; the hand with the prop (else the right one) leads."""
    (pa, pb, fa, fb, *_), strength, u = actions.motion(frame)
    k = .5 - .5 * math.cos(math.tau * u)
    held = prop_hands(key)
    main = '1' if held == {'1'} else '-1'
    head_at, head_turn = W['head'][1], W['head'][0] @ g.rest['head'].T
    top, hw = g.top - g.J['head'][1], g.head_half
    hips = W['pelvis'][1]
    for side, a, b in ((main, pa, pb), ('1' if main == '-1' else '-1', fa, fb)):
        if a is None:
            continue
        sx = int(side)
        shoulder = W['arm'+side][1]
        mid = (W['arm1'][1] + W['arm-1'][1]) / 2
        head = {'mouth': (sx * .02, .2 * top, hw + .04), 'ear': (sx * (hw + .03), .4 * top, .02), 'eyes': (sx * .04, .45 * top, hw + .05),
                'crown': (sx * hw * .7, top * .92, .02), 'chin': (sx * .02, .05 * top, hw + .05)}
        body = {'chest': mid + (sx * .08, -.16, .19), 'belly': hips + (sx * .09, .14, .2), 'hip': hips + (sx * .13, .02, .02),
                'front': mid + (sx * .14, -.08, g.reach * .85), 'up': shoulder + (sx * .1, g.reach * .93, .08),
                'side': shoulder + (sx * g.reach * .9, 0, .04), 'down': shoulder + (sx * .09, -g.reach * .93, .03)}

        def point(spec):
            name, out, up, ahead = spec
            at = head_at + head_turn @ head[name] if name in head else body[name]
            return at + np.array((out * sx, up, ahead))
        goal = point(a) * (1 - k) + point(b) * k
        rest = g.fist(W, side)
        at = rest + (goal - rest) * strength
        at[2] += math.sin(math.pi * strength) * .12 * (goal[1] > rest[1])     # lift in front of the body, not through it
        # A long tool must not inherit the full forearm swing. Keep the
        # avatar grip upright while reaching, with the wrist on the arm.
        if (key in SCALES or key in HANDHELD) and side == main and keeps_props(key, frame):
            grip = W['hand'+side][0]
            if key == 'Muzicharka':
                grip = _rot(0, 0, 58 * strength) @ grip
            wrist = at - grip @ (FISTS[side] * g.hand)
            elbow, end = g._bend(shoulder, wrist, g.upper, g.lower, np.array((sx, -1., -.25)))
            W['arm'+side] = _limb(elbow - shoulder), shoulder
            W['fore'+side] = _limb(end - elbow), elbow
            W['hand'+side] = grip, end
        else:
            g.arm(W, side, at, (.8 * sx, -1., -.25))


@lru_cache(maxsize=None)
def _fat_geom(key, tier, fat):
    """Cached deformed (pos, nrm) for heavier/fat character skins (e.g. fat cop variants)."""
    m = model(key, tier)
    pos = m.pos.copy()
    x, y, z = pos[:, 0], pos[:, 1], pos[:, 2]
    w_torso = np.clip(m.weight[:, BONE_ID['torso']] + m.weight[:, BONE_ID['pelvis']], 0.0, 1.0)
    w_legs = np.clip(
        m.weight[:, BONE_ID['thigh1']] + m.weight[:, BONE_ID['thigh-1']]
        + 0.45 * (m.weight[:, BONE_ID['calf1']] + m.weight[:, BONE_ID['calf-1']]),
        0.0, 1.0,
    )
    w_core = np.clip(w_torso + w_legs, 0.0, 1.0)
    w_arm_l = m.weight[:, BONE_ID['arm1']] + m.weight[:, BONE_ID['fore1']] + m.weight[:, BONE_ID['hand1']]
    w_arm_r = m.weight[:, BONE_ID['arm-1']] + m.weight[:, BONE_ID['fore-1']] + m.weight[:, BONE_ID['hand-1']]

    # Smooth continuous belly dome (centered at y=0.84), wider waist/hips/chest, no hip-seam pinch
    belly_y = np.exp(-((y - 0.84) / 0.19) ** 2)
    chest_y = np.exp(-((y - 1.05) / 0.14) ** 2)
    hip_y = np.exp(-((y - 0.62) / 0.18) ** 2)
    front = np.clip((z + 0.04) / 0.16, 0.0, 1.0)
    back = np.clip((-z + 0.03) / 0.14, 0.0, 1.0)
    dz_core = fat * (0.175 * belly_y * front + 0.042 * chest_y * front + 0.042 * hip_y * back) * w_core
    dx_core = np.sign(x) * fat * (0.074 * belly_y + 0.038 * chest_y + 0.046 * hip_y) * np.clip(np.abs(x) / 0.10, 0.0, 1.0) * w_core
    dy_belly = -fat * 0.012 * np.exp(-((y - 0.79) / 0.08) ** 2) * front * w_torso

    # Smoothly thicken upper legs without creating a shelf at the hip crease
    leg_y = np.exp(-((y - 0.44) / 0.18) ** 2) * w_legs
    dz_leg = z * (0.14 * fat * leg_y)

    # Shift arms slightly outward so hanging arms clear the wider waist cleanly
    dx_arm = (w_arm_l - w_arm_r) * (0.052 * fat)

    # Fuller neck / under-chin strictly below mouth line (keeps LiveFace exact)
    neck_y = np.exp(-((y - 1.21) / 0.045) ** 2) * np.clip((1.27 - y) / 0.03, 0.0, 1.0)
    w_neck = np.clip(m.weight[:, BONE_ID['head']] + m.weight[:, BONE_ID['torso']], 0.0, 1.0) * neck_y
    dz_neck = fat * 0.028 * np.clip((z + 0.02) / 0.08, 0.0, 1.0) * w_neck
    dx_neck = np.sign(x) * fat * 0.018 * np.clip(np.abs(x) / 0.05, 0.0, 1.0) * w_neck

    pos[:, 0] += dx_core + dx_arm + dx_neck
    pos[:, 1] += dy_belly
    pos[:, 2] += dz_core + dz_leg + dz_neck

    f = m.faces[False].reshape(-1, 3)
    v0, v1, v2 = pos[f[:, 0]], pos[f[:, 1]], pos[f[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    nrm = np.zeros_like(pos)
    for k in range(3):
        np.add.at(nrm, f[:, k], fn)
    lens = np.linalg.norm(nrm, axis=1, keepdims=True)
    good = (lens[:, 0] > 1e-8) & ((w_core + w_neck) > 0.05)
    out_nrm = m.nrm.copy()
    out_nrm[good] = nrm[good] / lens[good]
    return pos.astype(np.float32), out_nrm.astype(np.float32)


def mesh(key, bones, frame, tier, scalar, busy, walk, run, with_normals, tint=None, fat=0.0, work_pose=None, skin_model=None):
    """Same result as characterart.mesh. tint: {material: colour shift} of a street role's variant."""
    m, g = skin_model or model(key, tier), rig(key)
    pos0, nrm0 = _fat_geom(key, tier, round(float(fat), 3)) if fat > 0.0 else (m.pos, m.nrm)
    pushing = key == 'Majka so Kolichka' and C.is_umbrella_frame(frame)        # the pram stays in the rain
    busy = busy or (0 if keeps_props(key, frame) or pushing else BUSY)
    W, held, planted = pose(key, bones, frame, scalar, busy, walk, run)
    clip, u = C.civicmoves.decode(frame)
    if clip:
        held = None
        for sign in ('-1', '1'):
            hand = int(sign)
            wave = math.sin(math.tau*u)
            if clip=="climb":
                g.arm(W,sign,(.22*hand,1.51+hand*.22*wave,.36))
            elif clip=="beat":
                g.arm(W,sign,(.12*hand,1.31-.33*wave,.39+.21*wave))
            elif clip=="saw":
                g.arm(W,sign,(.14*hand,1.26+.09*hand,.46+.13*wave))
            elif clip=="turn":
                g.arm(W,sign,(.13*hand+.11*wave,.97+.06*wave,.44+.1*math.cos(math.tau*u)))
            elif clip=="strum":
                g.arm(W,sign,(.32*hand,1.18+.08*wave if hand<0 else 1.37,.29))
            elif clip=="squeeze":
                g.arm(W,sign,((.24+.095*wave)*hand,1.18,.34))
            elif clip in ("cast","reel"):
                g.arm(W,sign,(.07*hand,1.09+.11*hand+(.31 if clip=="cast" else .05)*wave,.48-.12*wave))
            elif clip=="token":
                g.arm(W,sign,(.21*hand,.83+.08*wave,.43+.21*wave if hand<0 else .22))
            elif clip=="measure":
                g.arm(W,sign,(hand*(.29+.17*wave),.98,.42))
            elif clip in ("lean","carry"):
                g.arm(W,sign,(.23*hand,1.04 if clip=="lean" else .91,.48))
            elif clip == "oro":
                g.arm(W,sign,(.51*hand,1.33+.14*math.sin(math.tau*u),.16))
            elif clip == "valve":
                g.arm(W,sign,(.16*hand*math.cos(math.tau*u),.45,.54+.16*hand*math.sin(math.tau*u)))
            elif clip == "wrench":
                g.arm(W,sign,(.11*hand,.36+.10*math.sin(math.tau*u),.53))
            elif clip == "dig":
                g.arm(W,sign,(0.,.85-.24*math.sin(math.tau*u)+.13*hand,.56-.08*hand))
            elif clip == "film":
                g.arm(W, sign, (.047*hand,1.42+.025*math.sin(math.tau*u),.46))
            elif clip == "nose" and hand < 0:
                g.arm(W, sign, (-.025,1.48,.15))
            elif clip == "jet":
                g.arm(W, sign, (.11, 1.03+.032*math.sin(math.tau*u), .43+.122*hand))
            elif clip == "compress":
                g.arm(W, sign, (.032*hand, .33+.04*math.sin(math.tau*u), .61))
            elif clip == "pads":
                g.arm(W, sign, (.14*hand, .62-.29*u, .29+.29*u))
            elif clip == "call" and hand < 0:
                g.arm(W, sign, (-.145,1.39,.06))
    if work_pose:
        work_pose(g, W)
    turn = np.stack([W[b][0] @ g.rest[b].T for b in BONES])
    move = np.stack([W[b][1] - turn[i] @ g.J[b] for i, b in enumerate(BONES)])
    M = (m.weight @ np.concatenate((turn.reshape(-1, 9), move), axis=1).astype(np.float32))
    R = M[:, :9].reshape(-1, 3, 3)
    p = np.einsum('nij,nj->ni', R, pos0) + M[:, 9:]
    n = np.einsum('nij,nj->ni', R, nrm0)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    faces = m.faces[busy > 0]
    frame = actions.base_frame(frame) if actions.decode(frame) is not None else frame
    if 40 <= frame <= 55 or C.CPR_BASE <= frame < C.CPR_BASE + 4 or clip:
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
    rgba, rgb = np.full((len(p), 4), 255, np.uint8), m.rgb
    if tint:
        rgb = rgb.copy()
        for name, shift in tint.items():
            rgb[m.of(name)] += shift
        np.clip(rgb, 0, 255, out=rgb)
    rgba[:, :3] = np.clip(rgb * shade[:, None] + 8, 0, 255)
    right, elbow, left = game_space(np.stack((g.fist(W, '-1') if held is None else held, W['fore-1'][1], g.fist(W, '1'))))
    grip = (tuple(map(float, right)), math.atan2(right[0] - elbow[0], elbow[1] - right[1]), tuple(map(float, left)))
    arrays = (game_space(p).astype(np.float32)[faces], m.uv[busy > 0], rgba[faces])
    if with_normals:
        arrays += (game_space(n, False).astype(np.float32)[faces],)
    if tier > 1:                                           # the inside of the mouth, folded into a point until LiveFace opens it
        h, count = BONE_ID['head'], len(INSIDE_N)
        point = game_space(turn[h] @ m.mouth + move[h])
        inside = (np.tile(point, (count, 1)), np.tile((.125, .25), (count, 1)), np.column_stack((INSIDE_RGB, np.full(count, 255))))
        if with_normals:
            inside += (game_space(INSIDE_N @ turn[h].T, False),)
        arrays = tuple(np.concatenate((a, b.astype(a.dtype))) for a, b in zip(arrays, inside))
    return arrays, grip


class LiveFace:
    """The eyes and mouth of one built mesh (the last corners of its arrays), moved after the mesh was uploaded."""

    def __init__(self, key, tone, frame, tier, corners):
        m = self.m = model(key, tier)
        self.frame, self.shown = frame, (0., 0., 0., 0.)
        self.ids = m.faces[bool(tone) or not keeps_props(key, frame)][-m.live:]
        self.start = len(corners) - m.live - len(INSIDE_N)
        self.built = corners[self.start:].astype(np.float32)
        # where the head went when the mesh was posed: corners that belong to the head alone move with it rigidly
        rigid = m.weight[self.ids, BONE_ID['head']] > .999
        a, b = m.pos[self.ids[rigid]].astype(float), self.built[:m.live][rigid].astype(float)
        self.turn = np.linalg.lstsq(a - a.mean(axis=0), b - b.mean(axis=0), rcond=None)[0].T
        self.move = b.mean(axis=0) - self.turn @ a.mean(axis=0)
        self.sides,self.eyes = self._eyes(key,tier,bool(tone) or not keeps_props(key,frame))

    @staticmethod
    @lru_cache(maxsize=128)
    def _eyes(key,tier,busy):
        # Rest positions and pupil directions depend on the mesh, never its pose.
        m = model(key,tier)
        ids = m.faces[busy][-m.live:]
        sides = []                                    # per eye: its corners, their place around the eyeball's centre, resting direction
        full = model(key, 3)                               # the middle mesh may have lost its small pupils
        pupils = full.pos[np.array(full.materials) == 'Pupil']
        for side in (1, -1):
            at = np.nonzero(m.eyes[ids] & (m.pos[ids, 0] * side > 0))[0]
            q = m.pos[ids[at]].astype(float)
            centre = np.linalg.lstsq(np.column_stack((2 * q, np.ones(len(q)))), (q * q).sum(axis=1), rcond=None)[0][:3]
            sides.append((at, q - centre, _unit(pupils[pupils[:, 0] * side > 0].mean(axis=0) - centre)))
        eyes = m.pos[ids[m.eyes[ids]]].mean(axis=0)
        return sides,eyes

    def corners(self, look):
        """New corner positions for look = (follow 0..1, target in the mesh's space, jaw 0..1), or None when they already show it."""
        follow, target, jaw = look
        yaw = pitch = 0.
        if self.frame == 2:                                # lying unconscious
            follow = jaw = 0.
        if follow > 0:
            x, y, z = self.turn.T @ (target - self.move) - self.eyes
            yaw = min(max(math.atan2(x, z), -EYE_YAW), EYE_YAW)
            pitch = min(max(math.atan2(y, math.hypot(x, z)), -EYE_PITCH), EYE_PITCH)
        want = (follow, yaw, pitch, jaw)
        if max(abs(a - b) for a, b in zip(want, self.shown)) < .008 and (any(want) or not any(self.shown)):
            return None
        self.shown = want
        m, move = self.m, np.zeros((self.m.live, 3))
        move[:, 1] = m.jaw[self.ids] * (-jaw * JAW_DROP / m.face_scale)
        if follow > 0:
            for at, q, rest in self.sides:
                side, up = math.atan2(rest[0], rest[2]), math.asin(rest[1])
                a, b = side + (yaw - side) * follow, up + (pitch - up) * follow
                turn = _rot(0, math.degrees(a)) @ _rot(-math.degrees(b)) @ (_rot(0, math.degrees(side)) @ _rot(-math.degrees(up))).T
                move[at] = q @ turn.T - q
        out = self.built.copy()
        out[:m.live] += move @ self.turn.T
        if jaw > .06:
            inside = np.concatenate([q * r + np.asarray(c) for q, (c, r) in zip(INSIDE, mouth_inside(m.mouth_wide, jaw))])
            out[m.live:] = ((inside - FACE_MOUTH) / m.face_scale + m.mouth) @ self.turn.T + self.move
        return out


def _mouthing(loud, t):
    """Loudness of a voice -> how far the mouth is open while the syllables go by."""
    return min(1., loud * 3.6) * (.45 + .55 * abs(math.sin(t * 9.) * math.sin(t * 5.3 + 1.)) ** .5)


class Looks:
    """What the heroes on the street do with their faces: {hero arch: (follow, camera in the hero's own space, jaw)}."""

    def __init__(self):
        self.state, self.t = {}, None

    def update(self, sim, cam, t):
        dt = min(.1, max(0., t - self.t)) if self.t is not None else 0.
        self.t = t
        view = sim.mp_view or {}
        level = {p["pid"]: p["lvl"] for p in view.get("players", ()) if p.get("talk")}
        rows = [(100 + p["lik"], p["x"], p["z"] or sim.w.ground_y(p["x"], p["y"]), p["y"], p["h"], level.get(pid, 0.))
                for pid, p in getattr(sim, "remote_foot", {}).items()]
        o = sim.car if sim.mode == "car" else sim.walker
        if o is not None:                                  # last: the player's own hero wins when somebody else plays the same one
            me = view.get("me") or {}
            rows.append((100 + getattr(sim, "lik", 0), o.x, o.az if o.az is not None else sim.w.ground_y(o.x, o.y), o.y, o.h,
                         max(getattr(sim, "hero_voice", 0.), me["lvl"] if me.get("talk") else 0.)))
        out = {}
        for arch, x, y, z, h, loud in rows:
            dx, dy, dz, c, s = cam.position.x - x, cam.position.y - y, cam.position.z - z, math.cos(h), math.sin(h)
            ahead, side = c * dx + s * dz, c * dz - s * dx
            follow, jaw = self.state.get(arch, (0., 0.))
            # in front or beside, not behind the head or high above it
            seen = abs(math.atan2(side, ahead)) < math.radians(105) and dy - 1.5 < 1.7 * math.hypot(dx, dz)
            follow = min(1., follow + dt * 5) if seen else max(0., follow - dt * 5)
            goal = _mouthing(loud, t)
            jaw += (goal - jaw) * min(1., dt * 24)
            self.state[arch] = follow, jaw
            out[arch] = follow, np.array((ahead, dy, side)), jaw if jaw > .02 else 0.
        speaker = getattr(sim, "ped_voice", None)          # (kind, loudness) of a passer-by saying something
        if speaker is not None:
            out[speaker[0]] = 0., None, _mouthing(speaker[1], t)
        return out
