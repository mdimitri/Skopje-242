"""Idle and walking actions of the heroes and street people, and fighting with the things they carry.

Three parts: the motion library (CLIPS, applied to a model's arms by heromesh), the choosing of who does what when (tick, on the
game's side; each character's list is in action_sets.py, the spoken lines in action_lines.py) and the swapping of the drawn frame
(play, wrapped around the renderer's person pass, so the compiled Windows frame loops need no rebuild).

Frame numbers: ACT_BASE + mode*SPAN + clip*STEPS + step.  Standing and riding: steps 0..7 lift the arms from rest, 8..23 loop.
Walking: 0..15 start, 16..31 loop, 32..47 end, the legs always in the step of the stride (step % 16)."""
import math
import random

STEPS = 48  # longest cycle is walking
ACT_BASE, SPAN = 1000, 256 * STEPS
STAND, WALK, RIDE = 0, 1, 2
UMB_FIGHT = 40000                # 40000..40003: swinging the open umbrella
UMB_SHAKE = 40100                # + pose*16 + legs (0..7 a stride's steps, 8 standing): shaking the rain off it
UMB_POSES = 9
UMBRELLA = 3                     # Act.mode

# name: ((until second, arm pose), ...).  Poses (heromesh): 0 as carried, 1 / 2 wrist to either side, 3 lowered in front,
# 4 / 5 shaking it up / down there, 6 lifted high, 7 other hand out feeling for rain, 8 flicking that hand
UMB_ANIMS = {
    'jiggle': ((.2, 0), *((.2 + .12 * (i + 1), 1 + i % 2) for i in range(10)), (1.6, 0)),
    'spin': ((.35, 0), (1.5, 6), (1.9, 0)),
    'tip': ((.3, 0), (1.0, 1), (1.6, 2), (2.0, 0)),
    'close': ((.35, 3), *((.35 + .16 * (i + 1), 4 + i % 2) for i in range(10)), (2.0, 3), (2.6, 6), (3.0, 0)),
    'check': ((.9, 7), (1.3, 7), (1.45, 8), (1.6, 7), (1.75, 8), (2.2, 7)),
}
UMB_SECONDS = {name: steps[-1][0] for name, steps in UMB_ANIMS.items()}


def umb_pose(name, t):
    return next((pose for until, pose in UMB_ANIMS[name] if t < until), 0)

# A hand is (anchor, out, up, forward): metres from a point on the body; "out" grows away from the middle on either side.
# A clip is (main hand A, B, other hand A, B, torso A, B, head A, B), None = leave as it is.  The motion goes A -> B -> A once
# per cycle.  Torso and head are (pitch: + bows, yaw: + turns left, roll).  The main hand is the one that carries the prop.
def M(a=.0, b=.0, c=.0):
    return ('mouth', a, b, c)


def E(a=.0, b=.0, c=.0):
    return ('ear', a, b, c)


def Y(a=.0, b=.0, c=.0):
    return ('eyes', a, b, c)


def K(a=.0, b=.0, c=.0):
    return ('crown', a, b, c)


def N(a=.0, b=.0, c=.0):
    return ('chin', a, b, c)


def C(a=.0, b=.0, c=.0):
    return ('chest', a, b, c)


def B(a=.0, b=.0, c=.0):
    return ('belly', a, b, c)


def H(a=.0, b=.0, c=.0):
    return ('hip', a, b, c)


def F(a=.0, b=.0, c=.0):
    return ('front', a, b, c)


def U(a=.0, b=.0, c=.0):
    return ('up', a, b, c)


def S(a=.0, b=.0, c=.0):
    return ('side', a, b, c)


def D(a=.0, b=.0, c=.0):
    return ('down', a, b, c)


def clip(p=None, p2=None, f=None, f2=None, t=None, t2=None, h=None, h2=None):
    return (p, p2 or p, f, f2 or f, t or (0, 0, 0), t2 or t or (0, 0, 0), h or (0, 0, 0), h2 or h or (0, 0, 0))


CLIPS = {
    'wave': clip(U(.05, -.12), U(.28, -.16), h=(0, -8, 0)),
    'bigwave': clip(U(.0, 0), U(.3, -.1), U(.3, -.1), U(.0, 0), t=(0, 0, 5), t2=(0, 0, -5)),
    'point': clip(F(.05, .06, .15), F(.05, .02, .05), h=(0, 0, 0), h2=(6, 0, 0)),
    'pointup': clip(U(-.05, -.05, .2), U(-.05, -.14, .2), h=(-16, 0, 0)),
    'phone': clip(E(.0, -.02), E(.01, -.01), h=(4, 0, 8), h2=(-3, -12, 8)),
    'screen': clip(F(-.08, -.1, -.22), F(-.08, -.08, -.22), h=(22, 0, 0), h2=(18, 4, 0)),
    'text': clip(F(-.1, -.14, -.24), F(-.08, -.13, -.23), F(-.1, -.13, -.23), F(-.12, -.15, -.24), h=(24, 0, 0), h2=(20, -4, 0)),
    'selfie': clip(F(.16, .2, -.05), F(.2, .22, -.05), S(-.25, -.25, .15), h=(-6, -14, 10), h2=(-4, 14, -10)),
    'drink': clip(M(.02, -.02, .05), M(.01, .01, .02), h=(-14, 0, 0), h2=(-4, 0, 0)),
    'eat': clip(M(.02, -.06, .1), M(.0, -.01, .03), h=(10, 0, 0), h2=(-2, 0, 0)),
    'smoke': clip(M(.02, 0, .02), B(.16, .05, .0), h=(-4, 0, 0), h2=(-10, -16, 0)),
    'scratch': clip(K(.06, -.02), K(-.02, .0), h=(8, 0, 10), h2=(8, 0, 6)),
    'wipe': clip(Y(.12, .07, .02), Y(-.12, .07, .04), h=(6, 0, 0)),
    'facepalm': clip(Y(-.05, -.02, -.01), Y(-.03, -.04, .0), h=(16, 8, 0), h2=(18, -8, 0), t=(6, 0, 0)),
    'think': clip(N(.0, -.04, .01), N(.02, -.02, .0), B(-.12, .05, .0), h=(-6, 14, 6), h2=(-10, -14, -6)),
    'hair': clip(K(.1, -.08), E(.04, -.02, -.08), h=(0, 0, 10), h2=(-6, 10, -6)),
    'glasses': clip(Y(.06, -.02, .02), Y(.05, .02, .01), h=(5, 0, 0), h2=(-3, 0, 0)),
    'watch': clip(f=F(-.2, -.06, -.28), f2=F(-.18, -.05, -.27), h=(20, 16, 0)),
    'hips': clip(H(.07, .1, .02), H(.07, .1, .02), H(.07, .1, .02), t=(0, -10, 0), t2=(0, 10, 0), h=(0, -16, 0), h2=(0, 16, 0)),
    'crossed': clip(C(-.19, -.06, -.01), C(-.19, -.05, .0), C(-.16, -.02, .02), t=(-3, -6, 0), t2=(-3, 6, 0), h=(0, -10, 0), h2=(0, 10, 0)),
    'shrug': clip(S(-.22, -.34, .2), S(-.16, -.2, .2), S(-.22, -.34, .2), S(-.16, -.2, .2), h=(0, 0, 0), h2=(0, 0, 12)),
    'clap': clip(C(.1, -.03, .1), C(-.04, -.02, .11), C(.1, -.03, .1), C(-.04, -.02, .11), h=(-3, 0, 0), h2=(4, 0, 0)),
    'rub': clip(C(-.04, -.08, .1), C(-.03, -.04, .11), C(-.03, -.04, .1), C(-.04, -.08, .11), t=(5, 0, 0)),
    'belly': clip(B(-.02, .02, .0), B(.07, -.02, .0), t=(-6, 0, 0), h=(-6, 0, 0), h2=(2, 0, 0)),
    'heart': clip(C(-.06, .02, -.02), C(-.05, .04, .0), h=(-6, 0, 10), h2=(-6, 0, -10)),
    'stretch': clip(U(.04, -.04, -.05), U(.14, -.06, -.12), U(.04, -.04, -.05), U(.14, -.06, -.12), t=(-4, 0, 0), t2=(-12, 0, 0), h=(-8, 0, 0), h2=(-18, 0, 0)),
    'yawn': clip(M(.0, -.03, .02), M(.0, -.01, .02), S(-.18, .1, .0), S(-.08, .2, .0), t=(-5, 0, 0), t2=(-9, 0, 0), h=(-10, 0, 0), h2=(-20, 0, 0)),
    'back': clip(H(-.08, .12, -.17), H(-.08, .1, -.15), H(-.08, .12, -.17), t=(-12, 0, 0), t2=(-4, 0, 0), h=(-12, 0, 0), h2=(4, 0, 0)),
    'bend': clip(D(.0, -.02, .34), D(.0, .1, .28), D(.0, -.02, .34), D(.0, .1, .28), t=(38, 0, 0), t2=(48, 0, 0), h=(-14, 0, 0)),
    'look': clip(t=(0, -18, 0), t2=(0, 18, 0), h=(0, -36, 0), h2=(0, 36, 0)),
    'peer': clip(Y(.03, .07, .03), Y(.02, .07, .03), t=(6, -16, 0), t2=(6, 16, 0), h=(0, -20, 0), h2=(0, 20, 0)),
    'call': clip(M(.08, -.01, .05), M(.1, .0, .06), M(.08, -.01, .05), M(.1, .0, .06), t=(2, -8, 0), t2=(6, 8, 0), h=(-8, -14, 0), h2=(-8, 14, 0)),
    'fist': clip(U(.02, -.26, .25), U(.02, -.12, .3), t=(4, 0, 0), t2=(8, 0, 0)),
    'cheer': clip(U(.14, -.02), U(.1, -.22), U(.14, -.02), U(.1, -.22), t=(-6, 0, 0), h=(-12, 0, 0)),
    'thumbs': clip(F(.02, -.06, -.14), F(.02, .0, -.1), h=(0, 0, 8), h2=(6, 0, 8)),
    'salute': clip(Y(.14, .05, -.03), Y(.13, .05, -.03), D(), t=(-4, 0, 0)),
    'cross': clip(Y(-.05, .04, .0), C(.08, -.04, -.02), h=(10, 0, 0), h2=(18, 0, 0)),
    'bow': clip(C(-.04, -.02, -.02), t=(10, 0, 0), t2=(30, 0, 0), h=(8, 0, 0), h2=(14, 0, 0)),
    'kiss': clip(M(.0, .0, .03), F(.04, .1, -.1), h=(4, 0, 0), h2=(-6, 0, 8)),
    'count': clip(F(-.14, -.08, -.2), F(-.1, -.08, -.2), F(-.16, -.14, -.2), h=(18, 0, 0), h2=(14, 6, 0)),
    'offer': clip(F(.0, -.18, -.08), F(.0, -.14, .02), h=(0, 0, 6), h2=(4, -6, 6), t=(4, 0, 0)),
    'beg': clip(C(-.08, -.04, .14), C(-.08, .0, .2), C(-.08, -.04, .14), C(-.08, .0, .2), t=(8, 0, 0), t2=(16, 0, 0), h=(-6, 0, 0)),
    'show': clip(F(.14, .1, -.12), F(.06, .16, -.1), h=(0, -14, 0), h2=(0, 12, 0)),
    'inspect': clip(F(-.1, .04, -.22), F(-.06, .08, -.2), F(-.12, -.06, -.22), h=(12, 6, 6), h2=(10, -8, -6)),
    'read': clip(F(-.06, -.06, -.18), F(-.06, -.05, -.18), F(-.06, -.06, -.18), h=(20, -8, 0), h2=(20, 8, 0)),
    'write': clip(F(-.12, -.14, -.2), F(-.04, -.16, -.2), F(-.08, -.18, -.2), h=(24, 0, 0)),
    'fan': clip(N(.12, -.06, .09), N(.0, -.02, .09), h=(-8, 0, 0)),
    'swing': clip(U(.14, -.14, -.12), F(-.06, -.14, .05), t=(-4, -18, 0), t2=(12, 18, 0)),
    'twirl': clip(S(-.3, -.22, .22), F(.12, -.2, -.05), h=(0, -10, 0), h2=(0, 8, 0)),
    'raise': clip(U(.08, -.02, .08), U(.04, -.08, .1), h=(-14, 0, 0), t=(-4, 0, 0)),
    'hug': clip(C(-.06, -.08, .02), C(-.08, -.06, .03), C(-.06, -.12, .03), h=(16, -8, 8), h2=(16, 8, -8), t=(4, -8, 0), t2=(4, 8, 0)),
    'sweep': clip(B(.0, -.06, .14), B(-.26, -.06, .16), B(-.14, .06, .18), B(-.3, .04, .14), t=(18, -20, 0), t2=(18, 20, 0)),
    'hammer': clip(U(.02, -.2, .2), F(-.04, -.24, -.08), F(-.12, -.28, -.2), t=(6, 0, 0), t2=(20, 0, 0), h=(12, 0, 0)),
    'dance': clip(U(.2, -.3, .15), C(.04, -.06, .12), C(.04, -.06, .12), U(.2, -.3, .15), t=(0, -14, 9), t2=(0, 14, -9), h=(0, 8, -8), h2=(0, -8, 8)),
    'sing': clip(M(.0, -.05, .07), M(.0, -.03, .06), S(-.2, -.1, .2), S(-.1, .14, .2), t=(-5, -10, 0), t2=(-9, 10, 0), h=(-12, -8, 8), h2=(-16, 8, -8)),
    'flex': clip(S(-.22, .2, .0), S(-.3, .26, .0), S(-.22, .2, .0), S(-.3, .26, .0), t=(-6, -8, 0), t2=(-6, 8, 0), h=(0, -20, 0), h2=(0, 20, 0)),
    'curl': clip(D(.04, .1, .12), C(.14, .0, .02), C(.14, .0, .02), D(.04, .1, .12), h=(6, -8, 0), h2=(6, 8, 0)),
    'box': clip(C(.04, .02, .12), F(-.08, .02, .1), F(-.08, .02, .1), C(.04, .02, .12), t=(8, -16, 0), t2=(8, 16, 0)),
    'steer': clip(F(.02, -.14, -.18), F(-.06, -.06, -.18), F(-.06, -.06, -.18), F(.02, -.14, -.18), h=(0, -6, 0), h2=(0, 6, 0)),
    'pockets': clip(H(.0, -.02, .1), H(.02, .06, .08), H(.0, .06, .08), H(.02, -.02, .1), h=(16, -12, 0), h2=(16, 12, 0)),
    # ---- fidgets: small things done on the spot while waiting
    'shift': clip(t=(0, 0, -5), t2=(0, 0, 5), h=(0, 0, 4), h2=(0, 0, -4)),
    'neckroll': clip(h=(0, 0, -22), h2=(16, 0, 22)),
    'shoulders': clip(S(-.33, -.4, .0), S(-.3, -.3, -.08), S(-.33, -.4, .0), S(-.3, -.3, -.08), t=(-2, 0, 0), t2=(-8, 0, 0)),
    'shake': clip(D(.08, .08, .12), D(.1, .0, .16), D(.08, .0, .16), D(.1, .08, .12)),
    'twist': clip(t=(0, -28, 0), t2=(0, 28, 0), h=(0, 10, 0), h2=(0, -10, 0)),
    'nod': clip(h=(-4, 0, 0), h2=(20, 0, 0)),
    'headshake': clip(h=(6, -22, 0), h2=(6, 22, 0)),
    'lookup': clip(t=(-5, 0, 0), h=(-24, -14, 0), h2=(-24, 14, 0)),
    'lookdown': clip(t=(6, 0, 0), h=(30, -10, 0), h2=(30, 10, 0)),
    'behind': clip(t=(0, 8, 0), t2=(0, 34, 0), h=(0, 20, 0), h2=(0, 55, 0)),
    'swingarms': clip(D(.03, .06, .3), D(.03, .04, -.2), D(.03, .04, -.2), D(.03, .06, .3)),
    'brush': clip(f=C(.14, .08, -.02), f2=C(.02, .1, .0), h=(10, 18, 0)),
    'dust': clip(D(.0, .1, .18), D(-.06, .26, .2), D(.0, .26, .2), D(-.06, .1, .18), t=(14, 0, 0), h=(20, 0, 0)),
    'behindback': clip(H(-.09, .05, -.17), H(-.09, .06, -.17), H(-.09, .05, -.17), t=(-4, -7, 0), t2=(-4, 7, 0), h=(-4, -12, 0), h2=(-4, 12, 0)),
    'sigh': clip(t=(-7, 0, 0), t2=(7, 0, 0), h=(-12, 0, 0), h2=(14, 0, 0)),
    'fingers': clip(B(-.06, .06, .08), B(-.02, .06, .1), B(-.02, .06, .1), B(-.06, .06, .08), h=(14, 0, 0)),
}
from street_cast import ROLES
for role in ROLES.values():
    a, b = role.start, role.end
    CLIPS[role.gesture] = clip(F(*a[:3]), F(*b[:3]), h=(*a[3:], 0), h2=(*b[3:], 0),
                               t=(0, a[4] / 3, 0), t2=(0, b[4] / 3, 0))
from street_motion import MOTIONS
for move in MOTIONS.values():
    a, b = move.start, move.end
    CLIPS[move.name] = clip(F(*a), F(*b), F(*move.support), F(*move.release),
                            h=(-50*a[1], -35*a[0], 0), h2=(-50*b[1], -35*b[0], 0),
                            t=(0, 24*a[0], 0), t2=(0, 24*b[0], 0))
# Hold the neck steady and move the free hand over the sound hole.
CLIPS["strum"] = clip(F(-.06, -.06, -.17), F(-.07, -.04, -.17),
                      F(.01, -.09, -.04), F(.02, -.27, -.04),
                      h=(10, -5, 0), h2=(16, 5, 0), t2=(0, 3, 0))
from original_motion import GESTURES


def _reach(a, b):
    # Aim the eyes and shoulders with the reaching hand, leaving a rider's
    # other hand on the bars.
    def hand(v):
        return F(*(n / 100 for n in v))

    return clip(hand(a), hand(b), h=(-a[1] / 2, -a[0] / 3, 0), h2=(-b[1] / 2, -b[0] / 3, 0),
                t=(0, a[0] / 4, 0), t2=(0, b[0] / 4, 0))


for path in GESTURES.values():
    CLIPS[path.gesture] = _reach(path.start, path.peak)
    CLIPS[path.name] = _reach(path.peak, path.end)

NAMES = list(CLIPS)
assert len(NAMES) * STEPS <= SPAN and ACT_BASE + 3 * SPAN <= UMB_FIGHT
RIDE_OK = {'wave', 'point', 'pointup', 'phone', 'screen', 'selfie', 'drink', 'eat', 'smoke', 'scratch', 'wipe', 'facepalm', 'fist',
           'thumbs', 'salute', 'kiss', 'call', 'cheer', 'look', 'shrug', 'watch', 'glasses', 'hair', 'peer', 'show', 'raise', 'heart'}


RIDE_OK.update(name for path in GESTURES.values() for name in (path.gesture, path.name))


def decode(frame):
    """-> (mode, clip name, step) of an action frame, else None."""
    if not ACT_BASE <= frame < UMB_FIGHT:
        return None
    mode, rest = divmod(frame - ACT_BASE, SPAN)
    index, step = divmod(rest, STEPS)
    if mode > RIDE or index >= len(NAMES):
        return None
    return mode, NAMES[index], step


def code(mode, name, step):
    return ACT_BASE + mode * SPAN + NAMES.index(name) * STEPS + step


def base_frame(frame):
    """The game frame whose body pose (legs, hips) an action or umbrella-fight frame is built on."""
    import characterart
    if UMB_FIGHT <= frame < UMB_FIGHT + 4:
        return characterart.PUNCH_BASE + frame - UMB_FIGHT
    if is_shake(frame):
        legs = (frame - UMB_SHAKE) % 16
        return 12 if legs == 8 else characterart.WALK_BASE + 2 * legs
    act = decode(frame)
    if act is None:
        return frame
    mode, _, step = act
    if mode == WALK:
        return characterart.WALK_BASE + step % 16
    return 70 + (step & 1) if mode == RIDE else 12


def is_shake(frame):
    return UMB_SHAKE <= frame < UMB_SHAKE + UMB_POSES * 16


def motion(frame):
    """-> (clip, strength 0..1, cycle position 0..1) of an action frame."""
    mode, name, step = decode(frame)
    if mode == WALK:
        k = step % 16
        e = (k + 1) / 16 if step < 16 else 1. if step < 32 else (15 - k) / 16
        return CLIPS[name], e, k / 16
    return CLIPS[name], (step + 1) / 8 if step < 8 else 1., 0. if step < 8 else (step - 8) / 16


# ------------------------------------------------------------------------------------------------------ who does what, when
LIVE = {}                        # id(person) -> Act
RAIN = [False]
PLAYER = [None]                  # id of your own walker, whom the renderer poses live (herolive.py)
STEP_T = .08                     # seconds per loop step of a standing action
MAX_NPC = 3                      # acting at once: each action is a dozen meshes
ARM = .8                         # seconds the renderer gets to build the frames before the action starts


class Act:
    def __init__(self, name, mode, seconds, line):
        self.name, self.mode, self.line = name, mode, line
        self.age, self.seconds = -ARM, seconds
        self.ready = False       # set by the renderer
        self.who = None
        self.cycle = None        # walking: strides done

    def step(self, walk_step=0):
        """The frame's step number now (umbrella: the arm pose), or None before the start."""
        if self.mode == UMBRELLA:
            return umb_pose(self.name, self.age) if self.age >= 0 else None
        if self.age < 0:
            return None
        if self.mode != WALK:
            edge = min(self.age, self.seconds - self.age) / .04
            return max(0, int(edge)) if edge < 8 else 8 + int(self.age / STEP_T) % 16
        if self.cycle is None:
            if walk_step != 0:   # begin at the start of a stride
                self.age = 0.
                return None
            self.cycle, self.last = 0, 0
        if walk_step < self.last:
            self.cycle += 1
        self.last = walk_step
        if self.cycle >= self.cycles():
            return None
        return walk_step + (0 if self.cycle == 0 else 32 if self.cycle == self.cycles() - 1 else 16)

    def cycles(self):
        return max(3, int(self.seconds / 1.2))


def fidget(key, rng, last=None):
    """One of the hero's twenty small things for standing around -> Act."""
    import action_sets
    name = rng.choice([n for n in action_sets.FIDGETS[key] if n != last])
    return Act(name, STAND, rng.uniform(1.8, 3.2), None)


def pick(key, moving, rng, riding=False, settings=None):
    """One of the character's actions that fits -> Act."""
    import action_sets
    import action_lines
    said = action_lines.LINES.get(key, ())
    fits, spoken = [], 0
    for name, where, speaks, _ in action_sets.actions_of(key):
        line = said[spoken] if speaks and spoken < len(said) else None
        spoken += speaks
        if riding and name in RIDE_OK or not riding and ('w' if moving else 's') in where:
            fits.append((name, line))
    if not fits:
        return None
    name, line = rng.choice(fits)
    text = rng.choice(line.split('|')) if line else None
    if text and settings is not None:
        import street_tone
        import talk
        import vehicles
        lang = getattr(settings, 'lang', 1)
        if key in street_tone.ROLES and (rng.random() < .2 or not talk.allowed(text, 0 if key in vehicles.CHILDREN else lang)):
            text = rng.choice(street_tone.lines(key, lang, getattr(settings, 'aggro', 1)))
    return Act(name, RIDE if riding else WALK if moving else STAND, rng.uniform(2.8, 4.5), text)


def _advance(act, dt, ev, x, y, who, **extra):
    before, act.age = act.age, act.age + dt
    if before < 0 <= act.age and act.line:
        ev('shout', text=act.line, x=x, y=y, who=who, **extra)
    return act.age < act.seconds if act.mode != WALK else act.cycle is None or act.cycle < act.cycles()


def tick(sim, dt, ev, rng=random):
    """Start, run and end the actions of the player's hero and of the people near by."""
    import characters
    import vehicles
    import weaponart
    peds = sim.peds
    RAIN[0] = bool(getattr(peds, 'raining', False))
    keep = {}
    PLAYER[0] = id(sim.walker) if sim.mode == 'foot' and sim.walker is not None else None
    if RAIN[0]:
        _umbrellas(sim, dt, keep, rng)
    wk = sim.walker if sim.mode == 'foot' else None
    if wk is not None:
        missions = getattr(sim, 'missions', None)
        calm = (wk.health > 0 and not getattr(getattr(sim, "kit", None), "key", None)
                and wk.weapon not in weaponart.BOXES and not (missions is not None and missions.carried_item()) and wk.atk_t <= 0 and wk.duck_t <= 0 and wk.roll_t <= 0
                and wk.z < .3 and not (wk.moving and wk.speed > 6.5) and not RAIN[0])
        act = LIVE.get(id(wk))
        if act is not None and act.mode != UMBRELLA:
            if calm and (act.mode == WALK) == bool(wk.moving) and _advance(act, dt, ev, wk.x, wk.y, act.who, me=True):
                keep[id(wk)] = act
            else:
                act = None
                wk.act_wait = rng.uniform(3.7, 5.7) if not wk.moving else rng.uniform(12, 25)
        if not calm:
            wk.act_moving = None
        if act is None and calm:
            if getattr(wk, 'act_moving', None) != bool(wk.moving):
                wk.act_moving, wk.act_wait = bool(wk.moving), rng.uniform(2.2, 3.2) if not wk.moving else rng.uniform(8, 20)
            wk.act_wait -= dt
            if wk.act_wait <= 0:
                hero = characters.LIKOVI[getattr(sim, 'lik', 0) % len(characters.LIKOVI)]
                done = getattr(wk, 'act_done', 0)
                if wk.moving or done % 6 == 5:        # standing: fidgets, and now and then one of the bigger actions
                    new = pick(hero[0], bool(wk.moving), rng)
                else:
                    new = fidget(hero[0], rng, getattr(wk, 'act_last', None))
                wk.act_done, wk.act_last = done + 1, new.name if new else None
                if new is not None:
                    new.who, keep[id(wk)] = hero[1], new
    fx, fy = sim.focus()[:2]
    busy = sum(1 for k, a in LIVE.items() if a.mode != UMBRELLA and (wk is None or k != id(wk)))
    for p in peds.list:
        act = LIVE.get(id(p))
        act = None if act is not None and act.mode == UMBRELLA else act
        free = (p.mode == 'walk' and p.pose is None and not p.encounter and p.down_t <= 0 and p.vault <= 0 and not p.remote)
        if act is not None:
            if free and _advance(act, dt, ev, p.x, p.y, act.who):
                keep[id(p)] = act
                p.act_hold = act.mode == STAND and act.age >= 0
            else:
                p.act_hold = False
            continue
        p.act_hold = False
        if not free or RAIN[0] or (p.x - fx) ** 2 + (p.y - fy) ** 2 > 30 ** 2:
            continue
        p.act_wait = getattr(p, 'act_wait', None) or rng.uniform(2, 30)
        p.act_wait -= dt
        if p.act_wait > 0:
            continue
        p.act_wait = rng.uniform(15, 45)
        if busy < MAX_NPC:
            key = vehicles.PED_IDS[p.arch]
            riding = key in vehicles.RIDERS
            new = pick(key, rng.random() < .5, rng, riding, sim)
            if new is not None:
                new.who, keep[id(p)] = vehicles.ped_who(p), new
                busy += 1
    LIVE.clear()
    LIVE.update(keep)


def _umbrellas(sim, dt, keep, rng):
    """In the rain: now and then somebody under an umbrella shakes it off, without stopping."""
    owners = []
    wk = sim.walker if sim.mode == 'foot' else None
    if (wk is not None and wk.health > 0 and wk.weapon not in _boxes() and wk.atk_t <= 0 and wk.duck_t <= 0 and wk.roll_t <= 0
            and wk.z < .3 and not (wk.moving and wk.speed > 6.5)):
        owners.append((wk, 3, 8))
    fx, fy = sim.focus()[:2]
    owners += [(p, 5, 18) for p in sim.peds.list if p.pid % 10 < 8 and p.mode == 'walk' and p.pose is None and not p.encounter
               and p.down_t <= 0 and p.vault <= 0 and not p.remote and (p.x - fx) ** 2 + (p.y - fy) ** 2 < 30 ** 2]
    busy = 0
    for o, low, high in owners:
        act = LIVE.get(id(o))
        if act is not None and act.mode == UMBRELLA:
            act.age += dt
            if act.age < act.seconds:
                keep[id(o)] = act
                busy += 1
            continue
        o.umb_wait = getattr(o, 'umb_wait', None) or rng.uniform(1, high)
        o.umb_wait -= dt
        if o.umb_wait <= 0:
            o.umb_wait = rng.uniform(low, high)
            if busy <= MAX_NPC:
                name = rng.choice([n for n in UMB_ANIMS if n != getattr(o, 'umb_last', None)])
                o.umb_last = name
                keep[id(o)] = Act(name, UMBRELLA, UMB_SECONDS[name], None)
                busy += 1


def _boxes():
    import weaponart
    return weaponart.BOXES


# ------------------------------------------------------------------------------------------------------ the drawn frame
def frames_of(act, legs=8):
    """Every frame an action needs; legs (umbrella only): 8 standing, else any stride."""
    if act.mode == UMBRELLA:
        return [UMB_SHAKE + pose * 16 + k for pose in sorted({p for _, p in UMB_ANIMS[act.name]})
                for k in ((8,) if legs == 8 else range(8))]
    return [code(act.mode, act.name, s) for s in range(48 if act.mode == WALK else 24)]


def play(peds, ready):
    """Swap the frames in the renderer's list of people (x, y, z, h, arch, tone, frame, ...).  ready(ped, act) -> whether
    all of the action's meshes exist.  -> {index: new tuple}."""
    import characterart as C
    out = {}
    for i, ped in enumerate(peds):
        frame, key = ped[6], ped[-1]
        if RAIN[0] and C.PUNCH_BASE <= frame < C.KICK_BASE and len(ped) > 12:          # fists full of umbrella
            out[i] = ped[:6] + (UMB_FIGHT + frame - C.PUNCH_BASE,) + ped[7:12] + (ped[4] % 16,) + ped[13:]
            continue
        act = LIVE.get(key)
        if act is None:
            continue
        if act.mode == UMBRELLA:
            stride = next((b for b in (C.UMB_WALK_BASE, C.UMB_STROLL_BASE) if b <= frame < b + C.GAIT_STEPS), None)
            if len(ped) <= 12 or ped[12] < 0 or stride is None and frame != C.UMB_IDLE:
                continue
            legs = 8 if stride is None else (frame - stride) // 2
            if not act.ready:
                act.ready = ready(ped, act, legs)
                if not act.ready:
                    act.age = min(act.age, -.05)
                    continue
            pose = act.step()
            if pose is not None:                           # the umbrella itself is drawn by umbfx, not by the person pass
                out[i] = ped[:6] + (UMB_SHAKE + pose * 16 + legs,) + ped[7:12] + (-1,) + ped[13:]
            continue
        walk = next((b for b in (C.WALK_BASE, C.STROLL_BASE) if b <= frame < b + C.GAIT_STEPS), None)
        fits = (walk is not None if act.mode == WALK else frame in (0, 1, 12) if act.mode == RIDE else frame == 12 or walk is not None)
        if not fits:
            continue
        if not act.ready:
            act.ready = ready(ped, act)
            if not act.ready:
                act.age = min(act.age, -.05)
                continue
        step = act.step(frame - walk if walk is not None else 0)
        if step is not None:
            out[i] = ped[:6] + (code(act.mode, act.name, step),) + ped[7:]
    return out
