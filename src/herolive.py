"""Your own hero, posed afresh every drawn frame: a calm never-ending idle motion while standing, and a short blend from one
animation to the next.  Only this one person is live; everybody else is drawn from the cached meshes."""
import math
import time
from collections import OrderedDict

import numpy as np
import pyray as rl

import actions
import characterart as C
import gl3d
import heromesh
import renderer_v2
from herobody import BONE_ID

BLEND = .2                # seconds from one animation to another
QUICK = .07               # ... into a blow, a shot or a fall, and between the steps of a gesture


def kind(frame):
    """(the animation a frame belongs to, seconds to blend into it)."""
    act = actions.decode(frame)
    if act is not None:
        return ('act', act[0], act[1]), BLEND
    if actions.is_shake(frame):
        return ('shake', (frame - actions.UMB_SHAKE) % 16 == 8), BLEND
    for name, base in (('walk', C.WALK_BASE), ('stroll', C.STROLL_BASE), ('run', C.RUN_BASE),
                       ('uwalk', C.UMB_WALK_BASE), ('urun', C.UMB_RUN_BASE), ('ustroll', C.UMB_STROLL_BASE)):
        if base <= frame < base + C.GAIT_STEPS:
            return name, BLEND
    if frame in (12, C.UMB_IDLE):
        return ('idle', frame), BLEND
    for name, base, n in (('gun1', C.GUN1_IDLE, 24), ('gun2', C.GUN2_IDLE, 24), ('rpg', C.RPG_IDLE, 24)):
        if base <= frame < base + n:
            return (name, frame - base), QUICK * 2
    return ('other', frame), QUICK


def standing(frame):
    act = actions.decode(frame)
    if act is not None:
        return act[0] == actions.STAND
    return frame in (12, C.UMB_IDLE) or actions.is_shake(frame) and (frame - actions.UMB_SHAKE) % 16 == 8


def idle_motion(pos, parts, hip, t):
    """Weight drifting from leg to leg, breathing, a small look about, loose hands and now and then a tapping foot.
    pos: game space (+x ahead, +y up, z sideways); moved in place.  Feet stay on the ground."""
    up, pelvis, torso, head, arms, foot1, foot2 = parts
    f = np.clip(pos[:, 1] / hip, 0., 1.)
    drift = math.sin(t * 1.45)
    breath = math.sin(t * 1.9)
    pos[:, 2] += .017 * drift * f + .011 * math.sin(t * 1.45 + .7) * pelvis
    pos[:, 1] += .005 * (1. + breath) * up
    pos[:, 0] += .005 * breath * torso + .012 * math.sin(t * 1.45 - .9) * arms + .007 * math.sin(t * 1.13) * head
    pos[:, 2] += .011 * math.sin(t * .73) * head
    cycle, at = divmod(t, 7.3)
    if at < 1.8:                                       # a foot taps: the toes lift around the ankle
        lift = max(0., math.sin(at * math.tau * 1.7)) * math.sin(math.pi * at / 1.8)
        foot = foot1 if int(cycle) & 1 else foot2
        on = foot > 0
        if on.any():
            heel = pos[on, 0].min()
            pos[on, 1] += .25 * lift * (pos[on, 0] - heel) * foot[on]


class HeroLive:
    def __init__(self):
        self.made = OrderedDict()          # (arch, tone, frame, tier) -> arrays, grip
        self.parts_of = {}
        self.meshes = {}                   # (arch, busy, tier) -> two models, drawn in turn (motion vectors need the last one)
        self.shown = None                  # pos, nrm, rgba, grip as drawn last
        self.key = None

    def target(self, arch, tone, frame, tier):
        k = arch, tone, frame, tier
        if k in self.made:
            self.made.move_to_end(k)
        else:
            self.made[k] = gl3d.ped_visual(arch, tone, frame, 0, tier, with_normals=renderer_v2.ENABLED)
            while len(self.made) > 96:
                self.made.popitem(last=False)
        return self.made[k]

    def parts(self, own, busy, tier, rows):
        k = own, busy, tier
        if k not in self.parts_of:
            m = heromesh.model(own, tier)
            w = m.weight[m.faces[busy]]

            def of(*bones):
                v = w[:, [BONE_ID[b] for b in bones]].sum(axis=1)
                if rows > len(v):              # the inside of the mouth goes with the head
                    v = np.concatenate((v, np.full(rows - len(v), 1. if 'head' in bones else 0., v.dtype)))
                return v
            arms = of('arm1', 'arm-1', 'fore1', 'fore-1', 'hand1', 'hand-1')
            self.parts_of[k] = (of('torso', 'head', 'arm1', 'arm-1', 'fore1', 'fore-1', 'hand1', 'hand-1'), of('pelvis'), of('torso'),
                                of('head'), arms, of('foot1'), of('foot-1'))
        return self.parts_of[k]

    def visual(self, renderer, arch, frame, tier):
        """-> (model, grip, frame) like Renderer.ped_model, for your hero."""
        arch = C.hero_arch(arch)
        tone = renderer._hero_hands.get(arch, 0) if heromesh.is_free(frame) else 0
        own = C.own_model(arch)
        arrays, grip = self.target(arch, tone, frame, tier)
        pos, uv, rgba = arrays[0].copy(), arrays[1], arrays[2]
        nrm = arrays[3] if renderer_v2.ENABLED else None
        busy = bool(tone) or not heromesh.keeps_props(own, frame)
        now = time.perf_counter()
        if standing(frame):
            g = heromesh.rig(own)
            idle_motion(pos, self.parts(own, busy, tier, len(pos)), max(.2, float(g.J['pelvis'][1])), now % 10000.)
        grip = np.array((*grip[0], grip[1], *grip[2]))
        what, seconds = kind(frame)
        fresh = self.shown is None or now - self.last > .5
        if not fresh and self.key != (what, frame) and (what != self.what or what[0] in ('act', 'shake')):
            self.begun, self.old = now, self.shown
            self.seconds = seconds if what != self.what else QUICK
        elif fresh:
            self.old = None
        self.what, self.key, self.last = what, (what, frame), now
        if self.old is not None:
            s = (now - self.begun) / self.seconds
            if s >= 1. or self.old[0].shape != pos.shape or not np.array_equal(self.old[3], uv):
                self.old = None                # done, or another set of things in the hands: nothing to blend from
            else:
                s = s * s * (3. - 2. * s)
                a, n, c, _, gr = self.old
                pos = (a + (pos - a) * s).astype(np.float32)
                if nrm is not None:
                    nrm = (n + (nrm - n) * s).astype(np.float32)
                rgba = (c + (rgba.astype(np.float32) - c) * s).astype(np.uint8)
                grip = gr + (grip - gr) * s
        self.shown = pos, nrm, rgba, uv, grip
        drawn = pos
        if tier > 1:                           # eyes and mouth, on top of whatever the body is doing
            face = heromesh.LiveFace(own, tone, frame, tier, pos)
            moved = face.corners(renderer._look.get(arch) or (0., None, 0.))
            if moved is not None:
                drawn = pos.copy()
                drawn[face.start:face.start + len(moved)] = moved
        model = self.upload(renderer, (arch, busy, tier), drawn, uv, rgba, nrm)
        return model, (tuple(map(float, grip[:3])), float(grip[3]), tuple(map(float, grip[4:]))), frame

    def upload(self, renderer, key, pos, uv, rgba, nrm):
        pair = self.meshes.get(key)
        if pair is None or len(pair[0]) < 2:
            model = gl3d.make_model(pos, uv, rgba, nrm)
            tier = key[2]
            gl3d.object_detail(model, "character" if tier > 1 else "cloth", key[0])
            if tier > 1:
                if tier not in renderer.ped_textures:
                    renderer.ped_textures[tier] = gl3d.ped_atlas(tier)
                gl3d.set_texture(model, renderer.ped_textures[tier])
            if renderer_v2.ENABLED:
                from renderer_v2.motion import TOPOLOGY
                TOPOLOGY[model.meshes[0].vaoId] = ('hero', key, len(pos))
            pair = self.meshes[key] = ((pair[0] if pair else []) + [model], 0)
            return model
        models, i = pair
        i ^= 1
        self.meshes[key] = models, i
        mesh = models[i].meshes[0]
        for index, data in ((0, pos), (3, rgba), (2, nrm)):
            if data is not None:
                data = np.ascontiguousarray(data)
                rl.update_mesh_buffer(mesh, index, rl.ffi.cast("void *", rl.ffi.from_buffer(data)), data.nbytes, 0)
        if renderer_v2.ENABLED:
            from renderer_v2.motion import CHANGED
            CHANGED.add(mesh.vaoId)            # its copy for the sun's shadow is stale
        return models[i]
