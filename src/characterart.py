"""Three-tier character shapes, portrait designs, materials and articulated poses."""
from dataclasses import dataclass
from functools import lru_cache
import civicmoves
import math

import numpy as np

import actions
import characters
import charactermotion
import vehicles
import weaponart
import heromesh
import renderer_v2
import npcart

ATLAS_SIZES = (0, 128, 256)


@dataclass(frozen=True)
class HeroLook:
    build: tuple                # height, shoulders, waist, hips, stride
    face: tuple                 # head width, height, nose size
    palette: str                # outer layer, accent, trousers, shoes, hair, skin
    hair: str
    outfit: str
    props: str = ''
    hat: tuple = ()
    boxes: tuple = ()
    held: tuple = ()
    held_l: tuple = ()


_HERO_LOOKS = {
    'mile': HeroLook((1.00,.238,.213,.206,.82), (.157,.213,.071), '292529 d8ad4d 42434a 352925 322823 db946b', 'short', 'shirt', 'chain moustache'),
    'stojan': HeroLook((.99,.189,.162,.172,.96), (.144,.196,.060), '2f4164 b3283a 2f5a86 4a2f22 35241b e0a070', 'messy', 'vest', 'partyhat backpack snack'),
    'influenser': HeroLook((1.02,.198,.157,.167,1.04), (.141,.214,.043), '898381 555158 484244 d3d7db 874823 e4a172', 'quiff', 'jacket', 'shades backpack selfie'),
    'influenserka': HeroLook((.98,.178,.137,.217,.91), (.151,.208,.042), '9ea697 61524f 353039 dcc3b0 8e5633 dd9266', 'long', 'crop', 'shades phone lips'),
    'baba': HeroLook((.83,.175,.205,.214,.58), (.142,.193,.059), '494042 8a785f 5c4936 332c29 a19b8d c28865', 'scarf', 'coat_skirt', 'glasses cane marketbag'),
    'dedo': HeroLook((.92,.191,.178,.176,.64), (.140,.218,.074), '785339 c0a58b 4e494a 372c27 8b8270 d09369', 'flatcap', 'jacket', 'paper'),
    'pandur': HeroLook((1.04,.274,.237,.220,.82), (.172,.210,.062), '25446c 2b3449 263e61 28272b 342923 d58b5c', 'police', 'uniform', 'headphones badge notebook'),
    'doktor': HeroLook((1.02,.209,.173,.180,.92), (.143,.216,.044), 'e6e3e8 53776a 4b4442 312c2c 302723 e1a074', 'quiff', 'coat', 'shades tie stethoscope'),
    'mali': HeroLook((.68,.190,.163,.166,1.13), (.162,.211,.038), '306869 526896 3e4e6d c9c4bd 74452a e7a67a', 'messy', 'puffer'),
    'burek': HeroLook((1.00,.243,.207,.213,.77), (.161,.220,.066), '2f2e33 e6dfd0 38383d c0ae90 2e211a dc9468', 'baker', 'apron', 'stubble tray'),
    'boza': HeroLook((.96,.230,.217,.218,.73), (.153,.199,.064), '5c4c3e e5d0ae 524b44 533c2c a29381 d39163', 'baker', 'apron', 'moustache jug'),
    'bilder': HeroLook((1.11,.305,.199,.206,.82), (.150,.207,.050), 'e4e0d8 e4e0d8 2547a0 e6dfd0 38261b d98a5c', 'short', 'tee', 'stubble shaker'),
    'shmizla': HeroLook((.98,.169,.132,.218,.93), (.145,.209,.035), 'd65b84 f38caa 476e8d c07461 e4bd76 e9a379', 'bunlong', 'crop', 'lips handbag'),
    'palavko': HeroLook((.71,.163,.143,.159,1.14), (.155,.209,.040), '3b669c 4875ab 8f7350 b8c0bc 81512d e5a87a', 'reversecap', 'shorts', 'cherries'),
    'srednoskolec': HeroLook((.91,.183,.153,.169,1.00), (.140,.197,.041), '858088 c0b9b5 333b4a c3bdb1 593a29 dda077', 'hood', 'jacket', 'backpack phone'),
    'vojnik': HeroLook((1.02,.236,.193,.201,.93), (.148,.208,.056), '6d7150 999063 686747 45362a 493b2c d4976a', 'beret', 'uniform', 'backpack flowers'),
    'navivac': HeroLook((1.00,.232,.198,.201,1.05), (.154,.199,.057), '343139 bc3b46 41404a bbb2aa 352824 dc9370', 'reversecap', 'jacket', 'scarf chain'),
    'administratorka': HeroLook((.93,.189,.170,.203,.82), (.145,.198,.044), '4f4143 e4cabc 534653 493738 52382c dda179', 'bun', 'cardigan', 'glasses pearls phone'),
    'nastavnica': HeroLook((.93,.191,.173,.206,.79), (.143,.205,.049), '4a3d42 ebe4d6 605148 231c1c 3f2a1f d9946c', 'bun', 'skirt', 'glasses notebook'),
}

_NPC_LOOKS = {name: HeroLook(spec['build'][:1] + spec['build'][1:], (.145, .205, .05), spec['palette'], spec['hair'], spec['outfit'],
                             spec.get('props', ''), spec.get('hat', ()), spec.get('boxes', ()), spec.get('held', ()), spec.get('held_l', ()))
              for name, spec in npcart.SPECS.items()}
_ALL_LOOKS = {**_HERO_LOOKS, **_NPC_LOOKS}

# Roster ID, playable, scale, shoulder, waist, hip, gait.
_CAST = (
    ('Baba', False, .87, .195, .21, .23, .63),
    ('Biznismen', False, 1.02, .225, .16, .175, .95),
    ('Navivach', False, 1.00, .235, .195, .20, 1.08),
    ('Buregdzija', False, .97, .245, .24, .23, .80),
    ('Dostavuvach', False, 1.00, .205, .16, .17, 1.10),
    ('kumplung', True, 1.01, .255, .245, .235, .78),
    ('maca', True, .99, .175, .135, .225, .87),
    ('tetkica', True, .91, .235, .24, .265, .78),
    ('radnik', True, 1.04, .245, .22, .205, .87),
    ('fitka', True, .99, .185, .145, .21, 1.15),
) + tuple((key, True, *look.build) for key, look in _HERO_LOOKS.items()) \
  + tuple((key, False, *look.build) for key, look in _NPC_LOOKS.items())

_HERO_IDS = {hero[0]: i for i, hero in enumerate(characters.LIKOVI, 100)}
DESIGNS = {(_HERO_IDS[key] if hero else vehicles.PED_IDS.index(key)): i
           for i, (key, hero, *_) in enumerate(_CAST)}


def scale(arch):
    return _CAST[DESIGNS[arch]][2]


def stride(arch):
    """Step length against a person of scale 1."""
    key = _CAST[DESIGNS[arch]][0] if arch in DESIGNS else None
    return scale(arch) * (heromesh.stride(key, .88 * scale(arch)) if key else 1.)


def hero_arch(arch):
    return 100 + (arch - 100) % len(characters.LIKOVI)


def own_model(arch):
    """Name of a person that has its own model (heromesh), else None."""
    key = _CAST[DESIGNS[arch]][0] if arch in DESIGNS else None
    return key if key in heromesh.HAND else None


GAIT_STEPS = 16
PEDAL_BASE, PEDAL_STEPS = 460, 24
AJVAR_BASE = 55000
WALK_BASE = 200          # 200..215: 16-step walk (no umbrella)
RUN_BASE = 220           # 220..235: 16-step run (no umbrella)
UMB_WALK_BASE = 240      # 240..255: 16-step walk (with umbrella)
UMB_RUN_BASE = 260       # 260..275: 16-step run (with umbrella)
STROLL_BASE = 280        # 280..295: 16-step slow walk / stroll (no umbrella)
UMB_STROLL_BASE = 420    # 420..435: 16-step slow walk / stroll (with umbrella)
UMB_IDLE = 118
UMB_JUMP = 119
GUN1_IDLE = 300          # one-handed firearm: pistol, revolver, uzi, smg
GUN1_WALK_BASE = 301     # 301..308
GUN1_RUN_BASE = 310      # 310..317
GUN1_FIRE_BASE = 320     # 320..323
GUN2_IDLE = 330          # two-handed firearm: shotgun, kalash
GUN2_WALK_BASE = 331     # 331..338
GUN2_RUN_BASE = 340      # 340..347
GUN2_FIRE_BASE = 350     # 350..353
RPG_IDLE = 360           # shoulder-mounted launcher: zolja
RPG_WALK_BASE = 361      # 361..368
RPG_RUN_BASE = 370       # 370..377
RPG_FIRE_BASE = 380      # 380..383
SLASH_BASE = 390         # 390..397: machete diagonal slash
PUNCH_BASE = 400         # 400..403: animated fist / knuckles punch
KICK_BASE = 404          # 404..407: animated snap kick
SNIP_BASE = 408          # 408..411: two-handed bolt-cutter snip
CPR_BASE = 440           # 440..443: kneeling medic: compression up / down, paddles leaning in / zap (feet planted at y=0)


def is_umbrella_frame(frame):
    return (100 <= frame <= 119
            or actions.UMB_FIGHT <= frame < actions.UMB_FIGHT + 4
            or actions.is_shake(frame)
            or UMB_WALK_BASE <= frame < UMB_WALK_BASE + GAIT_STEPS
            or UMB_RUN_BASE <= frame < UMB_RUN_BASE + GAIT_STEPS
            or UMB_STROLL_BASE <= frame < UMB_STROLL_BASE + GAIT_STEPS)


def lod_frame(frame, tier):
    if tier == 1 and actions.decode(frame) is not None:
        return frame
    if tier == 1 and (20 <= frame <= 27 or 30 <= frame <= 37 or 40 <= frame <= 47
                      or 100 <= frame <= 107 or 110 <= frame <= 117
                      or WALK_BASE <= frame < WALK_BASE + GAIT_STEPS
                      or RUN_BASE <= frame < RUN_BASE + GAIT_STEPS
                      or STROLL_BASE <= frame < STROLL_BASE + GAIT_STEPS
                      or UMB_WALK_BASE <= frame < UMB_WALK_BASE + GAIT_STEPS
                      or UMB_RUN_BASE <= frame < UMB_RUN_BASE + GAIT_STEPS
                      or UMB_STROLL_BASE <= frame < UMB_STROLL_BASE + GAIT_STEPS):
        return frame & ~1
    return frame

# Base color, second layer, trousers, shoe, hair, complexion.
_PALETTES = (
    ('52445b','70546a','41384e','282431','96929a','d49b7b'),
    ('253b55','e5e6da','24354a','25212b','3a282a','dda283'),
    ('222632','bd3e49','33394a','dedad5','49302a','da9574'),
    ('e3d7c4','fcf0d6','524340','342a29','3a2b27','dca27a'),
    ('228582','f6af52','233b46','d3e0d9','282a30','a66d53'),
    ('715134','9a6c3d','333847','392b28','33251d','d99065'),
    ('c23372','eb649c','c23372','d23a80','ecc558','e59a68'),
    ('59476a','64758b','4d3e58','3e2e30','573529','dd9a68'),
    ('6e5034','376083','365572','42322a','5b4639','cb8764'),
    ('d94a82','ec769c','383245','e8d9d7','382a28','d8926b'),
) + tuple(tuple(look.palette.split()) for look in _ALL_LOOKS.values())


def rgb(code):
    return tuple(bytes.fromhex(code))


def atlas(size):
    """UV swatches: smooth, twill, knit, floral, denim, satin, hair, skin."""
    w, h = size // 4, size // 2
    y, x = np.mgrid[0:h, 0:w]
    u, v = x / w, y / h
    noise = np.random.default_rng(242).normal(0, 3, (h, w))
    turn = 2 * np.pi
    grain = np.sin(turn * (12*u + 8*v))
    seams = np.maximum(0, np.cos(turn * u * 4)) ** 40
    weave = np.cos(turn * 13*u) * np.cos(turn * 20*v)
    creases = np.cos(turn * (v * 3.5 + .25*np.sin(turn*u)))
    flower_x = (u * 8 + .45 * (y // max(1, h // 9) % 2)) % 1 - .5
    flower_y = (v * 9) % 1 - .5
    angle = np.arctan2(flower_y, flower_x)
    petal = np.hypot(flower_x, flower_y) < .18 + .064 * np.cos(angle*5)
    shade = [250 + noise, 232 + 11*grain - 23*seams + 5*creases + noise,
             211 + 27*weave + 12*grain + noise, 188 + 62*petal + 9*grain,
             216 + 10*grain + 18*creases - 24*seams + noise,
             232 + 15*creases + 8*np.sin(turn*u*4),
             225 + 22*np.cos(turn*(u*14 + .22*np.sin(turn*v))) + noise,
             247 + 6*creases + noise]
    image = np.empty((size, size, 4), np.uint8)
    image[:, :, 3] = 255
    for i, tile in enumerate(shade):
        colors = np.repeat(tile[:, :, None], 3, axis=2)
        if i == 3:
            colors[:, :, 1] -= 24*petal
            colors[:, :, 2] -= 45*petal
        xx, yy = (i % 4)*w, (i // 4)*h
        image[yy:yy+h, xx:xx+w, :3] = np.clip(colors, 0, 255)
    return image


def rotation(pitch=0., yaw=0., roll=0.):
    x, y, z = map(math.radians, (pitch, yaw, roll))
    cx, cy, cz = math.cos(x), math.cos(y), math.cos(z)
    sx, sy, sz = math.sin(x), math.sin(y), math.sin(z)
    return np.array(((cy*cz, -cy*sz, sy), (cx*sz + sx*sy*cz, cx*cz - sx*sy*sz, -sx*cy),
                     (sx*sz - cx*sy*cz, sx*cz + cx*sy*sz, cx*cy)), np.float32)


def unit(vectors):
    return vectors / np.maximum(np.linalg.norm(vectors, axis=-1, keepdims=True), .00001)


def surface(profile, center, detail, tile, angles):
    """Closed elliptical ring mesh with an unwrapped UV seam."""
    sides = (6, 8, 12)[detail]
    height = (4, 6, 8)[detail]
    v = np.linspace(0, 1, height+1)
    u = np.linspace(0, 1, sides+1)
    shape = np.array(profile, np.float32)
    y, wx, wz = [np.interp(v, np.linspace(0, 1, len(shape)), shape[:, i]) for i in range(3)]
    xx = np.cos(u * math.tau)[None, :] * wx[:, None]
    zz = np.sin(u * math.tau)[None, :] * wz[:, None]
    yy = np.broadcast_to(y[:, None], xx.shape)
    center_mesh = np.stack((xx, yy, zz), axis=-1)
    du = np.stack((-np.sin(u*math.tau)[None, :]*wx[:, None], np.zeros_like(xx),
                   np.cos(u*math.tau)[None, :]*wz[:, None]), axis=-1)
    smooth = unit(np.cross(np.gradient(center_mesh, axis=0), du))
    ix = np.arange(height)[:, None] * (sides+1) + np.arange(sides)[None, :]
    below = ix + sides + 1
    faces = np.stack((ix, below, ix+1, ix+1, below, below+1), axis=-1).reshape(-1, 3)
    # A pole has one real triangle per segment.
    faces = faces[np.linalg.norm(np.cross(center_mesh.reshape(-1,3)[faces[:, 1]] - center_mesh.reshape(-1,3)[faces[:, 0]],
                                          center_mesh.reshape(-1,3)[faces[:, 2]] - center_mesh.reshape(-1,3)[faces[:, 0]]), axis=1) > 1e-8]
    xyz = center_mesh.reshape(-1, 3)[faces]
    normals = smooth.reshape(-1, 3)[faces]
    uv = np.stack(np.meshgrid((tile%4 + .045 + u*.91)/4, (tile//4 + .045 + (1-v)*.91)/2), axis=-1)
    turn = rotation(*angles)
    return ((xyz.reshape(-1, 3) @ turn.T + center).astype(np.float32),
            (normals.reshape(-1, 3) @ turn.T).astype(np.float32), uv.reshape(-1, 2)[faces].reshape(-1, 2))


@lru_cache(maxsize=72)
def street_part(form, tier, material):
    """Unit human parts for the street recipes, with the same UVs and tier resolutions as the portraits."""
    if form == 'torso':
        rings = ((-.5,0,0), (-.47,.38,.38), (-.27,.44,.43), (.16,.5,.50), (.37,.45,.47), (.48,.28,.37), (.5,0,0))
    elif form == 'limb':
        rings = ((-.5,0,0), (-.46,.32,.32), (-.30,.40,.41), (.12,.5,.5), (.34,.46,.45), (.46,.30,.33), (.5,0,0))
    elif form == 'hem':
        rings = ((-.5,0,0), (-.48,.5,.50), (-.27,.49,.49), (.04,.43,.43), (.30,.37,.37), (.47,.35,.36), (.5,0,0))
    else:
        rings = [(math.sin(a)*.5, math.cos(a)*.5, math.cos(a)*.5) for a in np.linspace(-math.pi/2, math.pi/2, 17)]
    return surface(rings, (0,0,0), tier - 1, material, (0,0,0))


def _arm_basis(down):
    side = unit(np.cross((0., 0., 1.), down))
    if np.linalg.norm(side) < .01:
        side = unit(np.cross((1., 0., 0.), down))
    return np.column_stack((side, -down, np.cross(down, side)))


def _reach(shoulder, target):
    """Solve the two arm segments with an elbow that bends down toward the body."""
    upper, lower = .295, .27
    toward = target - shoulder
    distance = np.clip(np.linalg.norm(toward), .05, upper + lower - .001)
    toward = unit(toward)
    down = np.array((0., -1., 0.))
    bend = unit(down - toward * (down @ toward))
    along = (upper**2 - lower**2 + distance**2) / (2 * distance)
    elbow = shoulder + toward * along + bend * math.sqrt(max(0., upper**2 - along**2))
    wrist = shoulder + toward * distance
    return elbow, _arm_basis(unit(elbow - shoulder)), _arm_basis(unit(wrist - elbow))


def _crawl_pose(index, step, dive=False):
    """Hands-and-knees crawl: body near horizontal, arms and legs alternate in a cycle of eight steps."""
    _, _, _, shoulder, _, hips, _ = _CAST[index]
    wave, travel = math.cos(math.tau * step / 8), math.sin(math.tau * step / 8)
    transforms = {}

    def bone(name, parent, offset, pitch=0., yaw=0., roll=0.):
        turn, shift = rotation(pitch, yaw, roll), np.array(offset, np.float32)
        if parent:
            pt, ps = transforms[parent]
            shift, turn = pt @ shift + ps, pt @ turn
        transforms[name] = (turn, shift)

    if dive:
        wave = travel = 0.
    bone('pelvis', None, (0, .85, -.2) if dive else (0, .50 + .02*abs(wave), -.2), 70 if dive else 82)
    bone('torso', 'pelvis', (0, 0, 0), -4 + 3*wave)
    bone('head', 'torso', (0, .599, .035), -35 if dive else -58)
    bone('scarf', 'torso', (0, .484, .145))
    for side in (-1, 1):
        tag = str(side)
        ph = wave * side
        bone('thigh'+tag, 'pelvis', (side*hips*.54, -.047, 0), -8 - 12*ph if not dive else 14 + 8*side, 0., side*2.5)
        bone('calf'+tag, 'thigh'+tag, (0, -.414, 0), (45 + 35*max(0., -ph)) if not dive else 30 + 15*side)
        bone('foot'+tag, 'calf'+tag, (0, -.413, 0), 0., 0., -side*2)
        bone('arm'+tag, 'torso', (side*shoulder*.94, .469, -.003), (-78 + 26*ph) if not dive else -150, 0., side*8)
        bone('fore'+tag, 'arm'+tag, (0, -.295, 0), (-10 - 18*max(0., ph)) if not dive else -8)
        bone('hand'+tag, 'fore'+tag, (0, -.231, 0))
        bone('hair'+tag, 'head', (0, .224, -.04))
    bone('carry', 'torso', (0, .22, -.28), 0)
    return transforms


def _pose(index, tier, frame):
    key, _, scale, shoulder, _, hips, gait = _CAST[index]
    posture, arm_motion, knee_motion, body_twist = charactermotion.MOTION[key]
    cuffed = 80 <= frame <= 88
    umb = is_umbrella_frame(frame)
    wstance = None          # 'gun1', 'gun2', 'rpg'
    wfire = -1              # 0..3 recoil phase
    slash_u = None          # 0..1 machete slash progress
    punch_k = -1            # 0..3 animated punch
    kick_k = -1             # 0..3 animated kick
    snip_k = -1             # 0..3 animated bolt-cutter snip
    phase = None
    walk = run = stroll = False

    if 80 <= frame <= 87:
        walk, phase = True, math.tau * (frame - 80) / 8
    elif frame == 88:
        frame = 12
    elif WALK_BASE <= frame < WALK_BASE + GAIT_STEPS:
        walk, phase = True, math.tau * (frame - WALK_BASE) / GAIT_STEPS
    elif RUN_BASE <= frame < RUN_BASE + GAIT_STEPS:
        run, phase = True, math.tau * (frame - RUN_BASE) / GAIT_STEPS
    elif STROLL_BASE <= frame < STROLL_BASE + GAIT_STEPS:
        stroll, walk, phase = True, True, math.tau * (frame - STROLL_BASE) / GAIT_STEPS
    elif UMB_WALK_BASE <= frame < UMB_WALK_BASE + GAIT_STEPS:
        walk, phase = True, math.tau * (frame - UMB_WALK_BASE) / GAIT_STEPS
    elif UMB_RUN_BASE <= frame < UMB_RUN_BASE + GAIT_STEPS:
        run, phase = True, math.tau * (frame - UMB_RUN_BASE) / GAIT_STEPS
    elif UMB_STROLL_BASE <= frame < UMB_STROLL_BASE + GAIT_STEPS:
        stroll, walk, phase = True, True, math.tau * (frame - UMB_STROLL_BASE) / GAIT_STEPS
    elif 100 <= frame <= 107:
        walk, phase = True, math.tau * (frame - 100) / 8
    elif 110 <= frame <= 117:
        run, phase = True, math.tau * (frame - 110) / 8
    elif frame == UMB_IDLE:
        frame = 12
    elif frame == UMB_JUMP:
        frame = 16
    elif frame == GUN1_IDLE:
        wstance, frame = 'gun1', 12
    elif GUN1_WALK_BASE <= frame < GUN1_WALK_BASE + 8:
        wstance, walk, phase = 'gun1', True, math.tau * (frame - GUN1_WALK_BASE) / 8
    elif GUN1_RUN_BASE <= frame < GUN1_RUN_BASE + 8:
        wstance, run, phase = 'gun1', True, math.tau * (frame - GUN1_RUN_BASE) / 8
    elif GUN1_FIRE_BASE <= frame < GUN1_FIRE_BASE + 4:
        wstance, wfire = 'gun1', frame - GUN1_FIRE_BASE
    elif frame == GUN2_IDLE:
        wstance, frame = 'gun2', 12
    elif GUN2_WALK_BASE <= frame < GUN2_WALK_BASE + 8:
        wstance, walk, phase = 'gun2', True, math.tau * (frame - GUN2_WALK_BASE) / 8
    elif GUN2_RUN_BASE <= frame < GUN2_RUN_BASE + 8:
        wstance, run, phase = 'gun2', True, math.tau * (frame - GUN2_RUN_BASE) / 8
    elif GUN2_FIRE_BASE <= frame < GUN2_FIRE_BASE + 4:
        wstance, wfire = 'gun2', frame - GUN2_FIRE_BASE
    elif frame == RPG_IDLE:
        wstance, frame = 'rpg', 12
    elif RPG_WALK_BASE <= frame < RPG_WALK_BASE + 8:
        wstance, walk, phase = 'rpg', True, math.tau * (frame - RPG_WALK_BASE) / 8
    elif RPG_RUN_BASE <= frame < RPG_RUN_BASE + 8:
        wstance, run, phase = 'rpg', True, math.tau * (frame - RPG_RUN_BASE) / 8
    elif RPG_FIRE_BASE <= frame < RPG_FIRE_BASE + 4:
        wstance, wfire = 'rpg', frame - RPG_FIRE_BASE
    elif SLASH_BASE <= frame < SLASH_BASE + 8:
        slash_u = (frame - SLASH_BASE + .5) / 8
    elif PUNCH_BASE <= frame < PUNCH_BASE + 4:
        punch_k = frame - PUNCH_BASE
    elif KICK_BASE <= frame < KICK_BASE + 4:
        kick_k = frame - KICK_BASE
    elif SNIP_BASE <= frame < SNIP_BASE + 4:
        snip_k = frame - SNIP_BASE
    elif 20 <= frame <= 27:
        walk, phase = True, math.tau * (frame - 20) / 8
    elif 30 <= frame <= 37:
        run, phase = True, math.tau * (frame - 30) / 8
    elif frame in (0, 1, 6, 7):
        walk, phase = True, math.tau * {0: 0., 1: .5, 6: .25, 7: .75}[frame]
    elif 8 <= frame <= 11:
        run, phase = True, math.tau * {8: 0., 9: .5, 10: .25, 11: .75}[frame]

    clip, clip_u = civicmoves.decode(frame)
    cpr_k = frame - CPR_BASE if CPR_BASE <= frame < CPR_BASE + 4 else -1
    riding = 70 <= frame <= 71
    seated = frame in (13, 14) or (riding and key in ('Velosipedist', 'Dedo na Kolo', 'Moped Tomos', 'Glovo Skuter', 'Kocija'))
    air = frame == 16
    punch, kick = frame == 4 or punch_k >= 0, frame == 5 or kick_k >= 0
    wave = travel = 0.
    if phase is not None:
        wave, travel = math.cos(phase), math.sin(phase)
    swing_u = (frame - 60 + .5) / 8 if 60 <= frame <= 67 else None
    swing = weaponart.swing_az(swing_u) if swing_u is not None else None
    rolling = 48 <= frame <= 55
    recoil = (1.0, 0.58, 0.22, 0.0)[wfire] if wfire >= 0 else 0.0

    lean = posture + ((16 if run else 5 if stroll else 8) * gait if walk or run else 0.)
    lean += 16 if air else 0
    if punch:
        p_ext = (0.35, 1.0, 0.75, 0.25)[punch_k] if punch_k >= 0 else 1.0
        lean += 16 * p_ext
    elif kick:
        k_ext = (0.2, 1.0, 0.65, 0.15)[kick_k] if kick_k >= 0 else 1.0
        lean -= 12 * k_ext
    elif slash_u is not None:
        lean += 14 * math.sin(math.pi * slash_u)
    elif swing_u is not None:
        lean += 12 * math.sin(math.pi * swing_u)
    elif wstance == 'gun1':
        lean += (4. - 5. * recoil) if not (walk or run) else -3. * recoil
    elif wstance == 'gun2':
        lean += (6. - 9. * recoil) if not (walk or run) else -5. * recoil
    elif wstance == 'rpg':
        lean += (-6. - 10. * recoil)
    elif snip_k >= 0:
        lean += 12.
    if riding:
        lean += 2 if frame == 70 else -2

    twist = (11 if run else 5 if stroll else 7.5) * wave * body_twist * (1. if tier == 3 else .55 if tier == 2 else .25)
    if swing is not None:
        twist = math.degrees(.58 * max(-1.6, min(1.6, swing)))
    elif slash_u is not None:
        twist = -34. + 74. * (slash_u * slash_u * (3 - 2 * slash_u))
    elif punch:
        p_tw = (-12., 26., 18., 6.)[punch_k] if punch_k >= 0 else 20.
        twist = p_tw * (1. if tier == 3 else .6)
    elif kick:
        k_tw = (-6., -16., -10., -2.)[kick_k] if kick_k >= 0 else -12.
        twist = k_tw * (1. if tier == 3 else .6)
    elif wstance == 'gun1':
        twist = 10. + (4. * wave if walk or run else 0.) - 4. * recoil
    elif wstance == 'gun2':
        twist = 24. + (5. * wave if walk or run else 0.) - 5. * recoil
    elif wstance == 'rpg':
        twist = 18. + (4. * wave if walk or run else 0.) - 4. * recoil
    elif snip_k >= 0:
        twist = 8.

    transforms = {}

    def bone(name, parent, offset, pitch=0., yaw=0., roll=0.):
        turn = rotation(pitch, yaw, roll)
        shift = np.array(offset, np.float32)
        if parent:
            parent_turn, parent_shift = transforms[parent]
            shift = parent_turn @ shift + parent_shift
            turn = parent_turn @ turn
        transforms[name] = (turn, shift)

    roll_pitch = (25, 70, 135, 205, 275, 335, 355, 360)[frame - 48] if rolling else lean*.19
    pelvis_z = .08 if (punch and (punch_k < 0 or punch_k in (1, 2))) else .06 if slash_u is not None else 0.
    pelvis_y = civicmoves.stance(clip, clip_u)[0] if clip else .56 if cpr_k >= 0 else .88 if seated else (.93 if (swing is not None or slash_u is not None or wstance in ('gun2', 'rpg')) and not (walk or run) else .961)
    bone('pelvis', None, (0, pelvis_y, pelvis_z), roll_pitch, -twist*.24)
    cpr_lean = (52., 58., 34., 18.)[cpr_k] if cpr_k >= 0 else 0.
    if clip:
        cpr_lean = civicmoves.stance(clip, clip_u)[1]
    bone('torso', 'pelvis', (0,0,0), cpr_lean if clip or cpr_k >= 0 else 21 if seated else lean*.8, 0. if cpr_k >= 0 else twist)
    head_yaw = -twist * (.75 if wstance is not None else .45)
    bone('head', 'torso', (0,.599,.035), -cpr_lean*.7 if clip or cpr_k >= 0 else -lean*.46, head_yaw)
    bone('scarf', 'torso', (0,.484,.145), -12*wave if tier == 3 else 0.)

    # Natural stride amplitudes: relaxed stroll, readable walk, athletic run (no gymnastic splits)
    stroll_amp = min(24., 21. * gait)
    walk_amp = min(38., 32. * gait)
    run_amp = min(56., 46. * gait)

    for side in (-1, 1):
        tag = str(side)
        if walk or run:
            amp = run_amp if run else (stroll_amp if stroll else walk_amp)
            fwd_reach = (4. if run else 1.5 if stroll else 2.5) * max(0., -wave * side)
            stride = amp * wave * side - fwd_reach
            swing_knee = (72. if run else 24. if stroll else 38.) * knee_motion * max(0., travel * side) ** 1.15 * (1. if tier > 1 else .62)
            push_knee = (16. if run else 6. if stroll else 9.) * knee_motion * max(0., wave * side) ** 1.5 * (1. if tier > 1 else .6)
            land_knee = (8. if run else 3. if stroll else 4.) * max(0., -wave * side)
            knee = swing_knee + push_knee + land_knee
            upper = -stride * (1.05 if run else .72 if stroll else .88) * arm_motion
            elbow = -(68. if run else 15. if stroll else 18.) - (26. if run else 12. if stroll else 18.) * max(0., wave * side)
        else:
            stride = knee = upper = 0.
            elbow = -14.

        if side == 1 and index in (0,1,6,7,9) and not umb and wstance is None:
            upper *= .64
            elbow -= 10 if index in (6,9) else 0
        if index == 3 and (walk or run or frame == 12) and not umb and wstance is None:
            upper, elbow = -29 + 4*wave*side, -63

        if clip:
            stride, knee, upper, elbow = civicmoves.limbs(clip, clip_u, side)
        elif cpr_k >= 0:                                          # kneeling: thighs upright, shins folded back; arms straight down onto the chest
            stride, knee = -8., 118.
            upper, elbow = ((-cpr_lean + 4., -2.), (-cpr_lean - 6., -2.), (-cpr_lean - 28., -38.), (-cpr_lean - 62., -30.))[cpr_k]
        elif rolling:
            recover = (1., 1., 1., 1., 1., .8, .45, .12)[frame - 48]
            stride, knee, upper, elbow = (-45 + 8*side)*recover, 95*recover*knee_motion, (-95 + 12*side)*recover*arm_motion, -70*recover
        elif air:
            stride, knee, upper, elbow = -32 - 18*side, (58 + 14*side)*knee_motion, -120*arm_motion, -30
        elif seated:
            pedal = (12 if frame == 70 else -12) if key in ('Velosipedist', 'Dedo na Kolo') else 0
            stride, knee = -65 + pedal*side, 75 - pedal*side
        elif riding and key in ('Skejter', 'Rolerash'):
            stride, knee, upper, elbow = (15 if frame == 70 else -15)*side, 20, -35*side, -30
        elif frame == 3:
            upper, elbow = -113, -55
        elif swing_u is not None:
            # Planted athletic batter's stance shifting weight into the swing
            wt = swing_u * swing_u * (3 - 2 * swing_u)
            stride = (-22. - 14. * wt) if side == 1 else (18. + 10. * wt)
            knee = (28. + 10. * wt) if side == 1 else (22. + 14. * (1. - wt))
        elif slash_u is not None:
            e = slash_u * slash_u * (3 - 2 * slash_u)
            stride = (-28. * e - 8.) if side == -1 else (14. + 12. * e)
            knee = (24. + 12. * e) if side == -1 else (18. + 8. * (1. - e))
            if side == -1:
                upper = -148. + 126. * e        # high wind-up -> diagonal downward slash
                elbow = -58. + 48. * math.sin(math.pi * slash_u)
            else:
                upper = -35. + 55. * e          # left arm counterbalances
                elbow = -52.
        elif punch:
            if punch_k >= 0:
                if side == -1:
                    stride, knee = (-12., -28., -22., -8.)[punch_k], (16., 28., 22., 10.)[punch_k]
                    upper, elbow = (-30., -98., -84., -42.)[punch_k], (-92., -6., -18., -68.)[punch_k]
                else:
                    stride, knee = (10., 18., 14., 6.)[punch_k], (14., 18., 14., 8.)[punch_k]
                    upper, elbow = (-48., -22., -28., -40.)[punch_k], (-78., -82., -74., -68.)[punch_k]
            else:
                stride, knee = (-22, 22) if side == -1 else (13, 12)
                upper, elbow = (-86, -5) if side == -1 else (-25, -65)
        elif kick:
            if kick_k >= 0:
                if side == -1:
                    stride = (-54., -98., -72., -18.)[kick_k]
                    knee = (92., 8., 54., 16.)[kick_k]
                    upper, elbow = (-28., -18., -24., -20.)[kick_k], (-68., -58., -64., -50.)[kick_k]
                else:
                    stride, knee = (6., 10., 8., 2.)[kick_k], (14., 16., 12., 6.)[kick_k]
                    upper, elbow = (-40., -52., -44., -26.)[kick_k], (-74., -64., -68., -52.)[kick_k]
            elif side == -1:
                stride, knee, upper, elbow = -82, 8, -23, -59
        elif snip_k >= 0:
            stride, knee = (-16., 20.) if side == -1 else (14., 16.)
            spread = (14., 4., -2., 8.)[snip_k]
            upper, elbow = -66., -38. - spread
        elif seated and frame == 14:
            stride, knee = ((18., 36.) if side == -1 else (-8., 20.))
            upper, elbow = -5., -18.
        elif wstance is not None:
            if not (walk or run):
                # Braced combat stance when standing still with a firearm/launcher
                stride = (-16. if side == 1 else 14.)
                knee = (18. if side == 1 else 16.)
            if wstance == 'gun1':
                if side == -1:
                    if run:
                        upper, elbow = -64. + 8. * wave, -36.
                    else:
                        upper = -88. - 18. * recoil + (3. * wave if walk else 0.)
                        elbow = -8. - 14. * recoil
                elif not (walk or run):
                    upper, elbow = -22., -48.

        if umb and side == 1:                                     # raised left arm holding the umbrella handle
            upper = -48.0 - (6.0 if run else 2.5 if walk else 0.0) * wave
            elbow = -72.0

        thigh_roll = side * (17. if air else 6.0 if walk or run else 4.5 if wstance else 3.5)
        if umb and side == 1:
            arm_roll = 8.0
        elif wstance == 'gun1' and side == -1:
            arm_roll = -4.0
        elif slash_u is not None and side == -1:
            arm_roll = -28. + 64. * (slash_u * slash_u * (3 - 2 * slash_u))
        elif snip_k >= 0:
            arm_roll = side * (22., 8., 4., 14.)[snip_k]
        else:
            arm_roll = side * (34. if air else 24. if frame == 3 else 20. if run else 16. if walk else 12.)

        bone('thigh'+tag, 'pelvis', (side*hips*.54,-.047,0), stride, 0., thigh_roll)
        bone('calf'+tag, 'thigh'+tag, (0,-.414,0), knee)
        if walk or run:
            foot_pitch = -.38 * (stride + knee) + (12. * max(0., wave * side) if run else 6. * max(0., wave * side))
        else:
            foot_pitch = -.36 * (stride + knee)
        bone('foot'+tag, 'calf'+tag, (0,-.413,0), foot_pitch if tier >= 2 else 0., 0., -side*2)
        bone('arm'+tag, 'torso', (side*shoulder*.94,.469,-.003), upper, 0., arm_roll)
        bone('fore'+tag, 'arm'+tag, (0,-.295,0), elbow if tier > 1 else .75*elbow, 0., -side*4)

        if cuffed:
            upper, elbow = 25, -100
            bone('arm'+tag, 'torso', (side*shoulder*.94,.469,-.003), upper, 0., -side*10)
            bone('fore'+tag, 'arm'+tag, (0,-.295,0), elbow, 0., side*25)
        elif wstance == 'gun2':
            bob = (.035 if run else .018) * abs(wave) if (walk or run) else 0.
            if run:
                reach = np.array((-.13 if side == -1 else .04, 1.12 + bob, .28 if side == -1 else .44), np.float32)
            else:
                reach = np.array((-.14 if side == -1 else -.05,
                                  (1.24 if side == -1 else 1.26) + .04 * recoil + bob,
                                  (.27 if side == -1 else .50) - .05 * recoil), np.float32)
            at = transforms['arm'+tag][1]
            joint, arm_m, fore_m = _reach(at, reach)
            transforms['arm'+tag] = arm_m, at
            transforms['fore'+tag] = fore_m, joint
        elif wstance == 'rpg':
            bob = (.03 if run else .015) * abs(wave) if (walk or run) else 0.
            reach = np.array((-.20 if side == -1 else -.15,
                              1.40 + .05 * recoil + bob,
                              (.16 if side == -1 else .42) - .06 * recoil), np.float32)
            at = transforms['arm'+tag][1]
            joint, arm_m, fore_m = _reach(at, reach)
            transforms['arm'+tag] = arm_m, at
            transforms['fore'+tag] = fore_m, joint
        elif seated or (riding and key in ('Trotinet Dete', 'E-Trotinet Hipster')) or swing is not None:
            height = 1.15 if key == 'E-Trotinet Hipster' else .92 if key == 'Trotinet Dete' else 1.0 if key in ('Dedo na Kolo', 'Moped Tomos', 'Glovo Skuter') else .75 if key == 'Kocija' else .88
            target = ((.5, height, -side*.23) if riding else (.70, .96, -side*.27) if seated else weaponart.swing_grip(swing))
            x, y, z = np.array(target) / (.88 * (1 if riding else scale))
            reach = np.array((-z + (.045*side if not seated else 0.), y, x))
            at = transforms['arm'+tag][1]
            joint, arm_m, fore_m = _reach(at, reach)
            transforms['arm'+tag] = arm_m, at
            transforms['fore'+tag] = fore_m, joint
        bone('hand'+tag, 'fore'+tag, (0,-.231,0))
        bone('hair'+tag, 'head', (0,.224,-.04), 6*wave if tier == 3 else 0.)
    bone('carry', 'torso', (0,.167,.333) if (walk or run or frame == 12) and wstance is None else (0,.22,-.28), -lean*.5)
    return transforms


_SKIN = np.array(((236,190,160), (200,150,110), (150,105,80), (240,205,180)))
_TOP_SHIFT = ((0,0,0), (-8,9,12), (13,-5,-10))
FAT_COP_TONES = (16, 17, 18)
_FAT_COP_SKINS = {
    16: (1.00, {'Top': (22, 28, 32), 'Trim': (15, 18, 20)}),                                                  # classic chubby patrol cop (lighter blue shirt)
    17: (1.28, {'Top': (-14, -18, -22), 'Hat': (-8, -10, -14), 'Hair': (75, 80, 82), 'Beard': (82, 86, 88)}), # heavy desk sergeant (dark navy, greying moustache)
    18: (1.12, {'Top': (135, 135, -80), 'Trim': (145, 125, 95), 'Hat': (170, 155, 125)}),                     # plump traffic cop (hi-vis vest & light cap)
}


def mesh(arch, tone, frame, skin, tier, with_normals=False):
    """CPU-only mesh and right-hand socket for either a worker or the window thread."""
    index = DESIGNS[arch]
    if AJVAR_BASE <= frame < AJVAR_BASE + 9*16:
        import ajvarmoves
        return ajvarmoves.mesh(arch, frame, tier, with_normals)
    import marketmoves
    move = marketmoves.active(frame)
    wanted, frame = frame, 12 if move else actions.base_frame(frame)
    crawl = 40 <= frame <= 47
    dive = frame == 17
    bones = _crawl_pose(index, 0, True) if dive else _crawl_pose(index, frame - 40) if crawl else _pose(index, tier, 13 if PEDAL_BASE <= frame < PEDAL_BASE + PEDAL_STEPS else frame)
    # The engine faces +X, while the sculpt is built facing +Z. Feet remain at the simulation's origin.
    scalar = .88 * scale(arch)
    is_run_fr = (RUN_BASE <= frame < RUN_BASE + GAIT_STEPS or UMB_RUN_BASE <= frame < UMB_RUN_BASE + GAIT_STEPS
                 or 30 <= frame <= 37 or 110 <= frame <= 117 or 8 <= frame <= 11
                 or GUN1_RUN_BASE <= frame < GUN1_RUN_BASE + 8
                 or GUN2_RUN_BASE <= frame < GUN2_RUN_BASE + 8
                 or RPG_RUN_BASE <= frame < RPG_RUN_BASE + 8)
    is_walk_fr = (WALK_BASE <= frame < WALK_BASE + GAIT_STEPS or UMB_WALK_BASE <= frame < UMB_WALK_BASE + GAIT_STEPS
                  or STROLL_BASE <= frame < STROLL_BASE + GAIT_STEPS or UMB_STROLL_BASE <= frame < UMB_STROLL_BASE + GAIT_STEPS
                  or 20 <= frame <= 27 or 100 <= frame <= 107 or frame in (0, 1, 6, 7)
                  or GUN1_WALK_BASE <= frame < GUN1_WALK_BASE + 8
                  or GUN2_WALK_BASE <= frame < GUN2_WALK_BASE + 8
                  or RPG_WALK_BASE <= frame < RPG_WALK_BASE + 8)
    key, tint, fat = _CAST[index][0], None, 0.0
    if arch < 100:                                         # tone = shade of the clothes, not what the hands hold
        skin_shift = (_SKIN[skin % 4] - _SKIN[0]) // 2
        if key == 'Pandur' and tone in _FAT_COP_SKINS:
            fat, extra = _FAT_COP_SKINS[tone]
            tint = {**extra, **dict.fromkeys(('Skin', 'Nose', 'Lips', 'Stubble', 'EyeShadow'), skin_shift)}
        else:
            tint = {'Top': _TOP_SHIFT[tone % 3], **dict.fromkeys(('Skin', 'Nose', 'Lips', 'Stubble', 'EyeShadow'), skin_shift)}
    if move:
        clip, step = divmod(wanted-marketmoves.BASE, marketmoves.STEPS)
        phase = step/(marketmoves.STEPS-1)
        arrays, grip = heromesh.mesh(key, bones, frame, tier, scalar, 1, False, False,
                                    with_normals, tint, fat, marketmoves.performance(clip, phase))
        return marketmoves.carry(arrays, grip, clip, phase), None
    frame = wanted
    arrays, grip = heromesh.mesh(key, bones, frame, tier, scalar, 1 if civicmoves.decode(frame)[0] else tone if arch >= 100 else 0, is_walk_fr, is_run_fr, with_normals, tint, fat)
    return arrays, grip if civicmoves.decode(frame)[0] or arch >= 100 or key == 'Rabotnik' or is_umbrella_frame(frame) else None
