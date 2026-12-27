"""Bounded skinned clips shared by service peds. Phase is controlled by the job."""
import math

BASE = 38000
CLIPS = ("flag", "call", "argue", "reach", "throw", "mop", "jet", "operate", "compress", "pads", "clear", "rise", "stand")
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
