"""Bounded skinned clips shared by service peds. Phase is controlled by the job."""
import math

BASE = 38000
CLIPS = ("flag", "call", "argue", "reach", "throw", "mop", "jet", "operate", "compress", "pads", "clear", "rise", "stand",
         "film", "nose", "skid", "drench", "shake", "pour", "flinch", "checksole",
         "lean", "gossip", "dig", "valve", "wrench", "carry", "oro",
         "beat","saw","turn","strum","squeeze","cast","reel","token","measure","climb")
N = 12


def frame(pose, phase):
    return BASE+N*CLIPS.index(pose)+min(N-1, int(max(0., phase)*N))


def decode(value):
    i, n = divmod(value-BASE, N)
    if 0 <= i < len(CLIPS):
        return CLIPS[i], n/(N-1)
    return None, 0.


def stance(clip, u):
    wave = math.sin(math.tau*u)
    if clip=="token":
        return .62, 18+7*wave
    if clip=="climb":
        return .89, 11+4*wave
    if clip in ("beat","turn","measure"):
        return .92-.04*wave, 13+11*wave
    if clip in ("saw","strum","squeeze","cast","reel"):
        return .96+.025*wave, (13 if clip=="cast" else 4)*wave
    if clip == "lean":
        return .93, 21+3*wave
    if clip == "gossip":
        return .95, 10+9*wave
    if clip == "dig":
        return .83-.12*wave, 36+19*wave
    if clip in ("valve","wrench"):
        return .59, 39+6*wave
    if clip == "carry":
        return .89+.025*math.cos(2*math.tau*u), 7
    if clip == "oro":
        return .89+.052*wave, 4-6*wave
    if clip == "skid":
        return .961-.39*math.sin(math.pi*u), -41*math.sin(math.pi*u)+13*wave
    if clip == "drench":
        return .91-.12*math.sin(math.pi*u), -15*math.sin(math.pi*u)
    if clip == "shake":
        return .93, 18+11*wave
    if clip == "pour":
        return .94-.14*math.sin(math.pi*u), 6+26*math.sin(math.pi*u)
    if clip == "checksole":
        return .91, 24+5*wave
    if clip == "nose":
        return .95, -6+4*wave
    if clip == "flinch":
        return .94-.12*u, -15*u
    if clip == "rise":
        return .3, -88+98*u
    if clip == "stand":
        return .3+.661*u, (1-u)*10+34*math.sin(math.pi*u)
    if clip == "reach":
        return .961-.40*u, 56*u
    if clip == "compress":
        return .56, 49+6*wave
    if clip == "pads":
        return .56, 26+24*u
    if clip == "clear":
        return .56, 26-21*u
    if clip == "mop":
        return .91, 23+7*wave
    if clip == "jet":
        return .92, 12+2*wave
    if clip == "throw":
        return .94, 8-14*math.sin(math.tau*u)
    return .961, 4


def limbs(clip, u, side):
    wave = math.sin(math.tau*u)
    if clip=="token":
        return -80,89,-40,-27
    if clip=="climb":
        return -33+side*25*wave,53-side*32*wave,-92,-25
    if clip in ("beat","turn","measure","saw","strum","squeeze","cast","reel"):
        return -6+side*5*wave,12+6*wave,-38,-34
    arc = math.sin(math.pi*u)
    if clip == "oro":
        return -10+side*37*wave, 27+side*24*wave, -79+side*22*wave, -24-16*wave
    if clip == "carry":
        return -9+side*18*wave, 21+side*16*wave, -26, -48
    if clip == "dig":
        return side*17-19*wave, 44+23*wave, -51, -29
    if clip in ("valve","wrench"):
        return -9, 110, -44, -33
    if clip == "lean":
        return -3, 10, -37, -36
    if clip == "gossip":
        return 0, 7, -67+42*wave if side<0 else -23, -29-29*wave
    if clip == "film":
        return -6, 12, -48+3*wave, -61+4*wave
    if clip == "nose":
        return -4, 9, -32 if side>0 else -18-23*wave, -123 if side>0 else -28
    if clip == "skid":
        return side*63*arc, (19 if side>0 else 47)*arc, -15-118*arc+side*wave*32, -13-25*arc
    if clip == "drench":
        return side*29*arc, 29*arc, -21-102*arc, -12-52*arc
    if clip == "shake":
        return -5, 10, -17+side*37*wave, -35-32*wave
    if clip == "pour":
        return -9, 21, -19-52*arc, -19-11*arc
    if clip == "flinch":
        return -9*u, 25*u, -95*u, -42*u
    if clip == "checksole":
        return (-55+8*wave, 97, -25, -31) if side>0 else (0, 3, -48, -12)
    if clip == "rise":
        return -90-10*u, 36*u, 18*u, -25*u
    if clip == "stand":
        bend = math.sin(math.pi*u)
        return -100*(1-u)-26*bend,36*(1-u)+77*bend,18*(1-u)-68*bend,-25*(1-u)
    if clip == "reach":
        return -9*u, 112*u, -12-52*u, -10-9*u
    if clip == "compress":
        return -8, 118, -51-6*wave, -4
    if clip == "pads":
        return -8, 118, -18-45*u, -83+72*u
    if clip == "clear":
        return -8, 118, -63-21*u, -11-72*u
    if clip == "jet":
        return -10*side-7, 18, -62+12*side+4*wave, -42-22*side
    if clip == "flag":
        return 0, 0, -89+34*wave if side < 0 else -35, -35-23*wave if side < 0 else -59
    if clip == "mop":
        return -8*side-6, 14, -48+17*side-18*wave, -24+9*wave
    if clip == "operate":
        return 0, 0, -19+5*wave*side, -75
    if clip == "call":
        return 0, 0, -39 if side < 0 else -24+21*wave, -141 if side < 0 else -18
    if clip == "throw":
        return 0, 0, (27-142*u) if side < 0 else -48+28*u, -16-26*math.sin(math.pi*u)
    return 0, 0, -54+27*wave*side, -54+24*wave
