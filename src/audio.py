"""Procedural sound: every effect is synthesised with numpy at start-up (no asset files), played through raylib.
If there is no audio device (or anything fails) every call quietly does nothing."""
import math
import os
import queue
import random
import tempfile
import threading
import time
import wave
from collections import OrderedDict

import numpy as np

import engine_synth
import loudness
import modelpool
import pyray as rl

import soundcat
import soundlib
import sfx_synth
import soundproc

SR = 22050
_device_lock = threading.Lock()


def open_device():
    """Open the audio device once, whoever asks first (half a second in the driver: loading does it off the window thread)."""
    with _device_lock:
        if not rl.is_audio_device_ready():
            rl.init_audio_device()
        return bool(rl.is_audio_device_ready())


CABIN = 0.55                      # loudness of the outside world heard from inside a car
HORN_DRIVE = 4.0                  # horns are saturated this hard: far more loudness at the same peak
HORN_BOOST = 0.525                 # ... played without cabin or camera-zoom damping
HORN_REF, HORN_MAXD = 22.0, 260.0   # m: full volume within, silent beyond


def _blare(x):
    """A horn sample pushed into soft clipping: peak 0.98, much more power."""
    x = x / (np.abs(x).max() + 1e-9)
    return (np.tanh(HORN_DRIVE * x) / np.tanh(HORN_DRIVE) * 0.98).astype(np.float32)


def _prepare_file(path, info, row, far):
    """Decode, clean, level and resample one library file to native 48 kHz int16 PCM: (pcm, rate, MB)."""
    x, sr = soundproc.decode(path)
    if x is None:
        return None, 0, 0.0
    y = soundproc.prepare(x, sr, info, row[2], far)
    pk = float(np.abs(y).max()) or 1e-4
    g = soundproc.loudness_gain(y, sr, row[2], row[6], row[0])
    y = np.clip(y * min(g, 0.98 / pk), -1.0, 1.0)
    if row[0].startswith("horn"):
        y = _blare(y)
    if sr != 48000 and len(y) > 1:
        n_out = max(1, int(round(len(y) * 48000.0 / sr)))
        y = np.interp(np.linspace(0.0, len(y) - 1, n_out, dtype=np.float32),
                      np.arange(len(y), dtype=np.float32), y)
        sr = 48000
    pcm = np.ascontiguousarray((np.clip(y, -1.0, 1.0) * 32000.0).astype(np.int16))
    return pcm, sr, len(pcm) * 2 / 1e6


def _muffle_ambient(samples):
    return {name: soundproc._fft_filter(x, SR, hi=soundproc.FAR_CUT) for name, x in samples.items()}


def _save(path, x, sr=SR):
    x = np.clip(x, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((x * 32000).astype(np.int16).tobytes())


def _t(d):
    return np.arange(int(d * SR), dtype=np.float32) / SR


def _lp(x, k):
    """crude one-pole-ish low-pass via moving average"""
    k = max(1, int(k))
    return np.convolve(x, np.ones(k, np.float32) / k, mode="same")


def _env(n, a=0.005, d=0.3):
    t = np.arange(n, dtype=np.float32) / SR
    return np.minimum(1, t / a) * np.exp(-t / d)


# fitted to four real dog-bark recordings: (f0 Hz at 8 points, amplitude at 8 points, spectrum dB every 300 Hz from 0, duration s, harmonic share)
DOG_VOICES = {
    "a": ([326, 384, 418, 444, 432, 438, 431, 356], [0.08, 0.35, 0.71, 0.75, 0.74, 0.61, 0.28, 0.09], [-45, -31, -26, 0, -20, -16, -18, -16, -25, -31, -33, -37, -41, -39, -41, -38, -38, -40, -42, -39], 0.14, 0.75),
    "b": ([405, 432, 450, 455, 469, 469, 447, 441], [0.04, 0.41, 0.68, 0.81, 0.68, 0.54, 0.22, 0.08], [-43, -34, -15, 0, -16, -17, -27, -28, -38, -45, -45, -45, -45, -45, -43, -39, -39, -38, -38, -39], 0.16, 0.76),
    "c": ([507, 478, 451, 430, 400, 380, 368, 347], [0.03, 0.36, 0.75, 0.88, 0.82, 0.59, 0.25, 0.06], [-30, -18, -4, 0, -6, -18, -24, -28, -32, -36, -38, -38, -40, -42, -40, -38, -38, -40, -40, -42], 0.14, 0.71),
    "d": ([485, 441, 416, 401, 418, 408, 394, 401], [0.07, 0.38, 0.73, 0.72, 0.74, 0.46, 0.22, 0.08], [-45, -23, -5, -18, -16, -25, -27, -35, -39, -44, -41, -41, -41, -45, -45, -42, -38, -42, -43, -44], 0.15, 0.69),
}
F1BOOST = {'a': 6.0, 'b': 7.5, 'c': 1.3, 'd': 1.3}


def build():
    rng = np.random.default_rng(4)
    S = {}
    # engine loops (whole number of cycles so they loop cleanly): one per engine character
    n = int(SR * 0.5)
    t = np.arange(n, dtype=np.float32) / SR

    def eng(f, nh, decay, am_hz, am_depth, noise=0.0, clatter=0.0):
        x = sum(np.sin(2 * np.pi * f * k * t + k) * (1.0 / k ** decay) for k in range(1, nh)) * (1 + am_depth * np.sin(2 * np.pi * am_hz * t))
        if clatter:
            pulse = (np.sin(2 * np.pi * 20 * t) > 0.85).astype(np.float32)
            x = x + _lp(rng.standard_normal(n).astype(np.float32), 5) * pulse * clatter * 6
        if noise:
            x = x + _lp(rng.standard_normal(n).astype(np.float32), 8) * noise
        return x / np.abs(x).max() * 0.55
    for i_, k_ in enumerate(engine_synth.PROFILES):                          # one low-rev and one high-rev layer per engine character (see engine_synth.py)
        for j_, (sfx_, mult_) in enumerate(engine_synth.LAYERS):
            S["engine_" + k_ + sfx_] = engine_synth.loop(k_, mult_, 1.6, i_ + 10 * j_)
    S["engine_ev"] = engine_synth.ev_motor_loop()                           # electric motor (reduction gear + inverter whine)
    S["engine_ev_avas"] = engine_synth.ev_avas_loop(reverse=False)          # EU AVAS (VW ID profile) for electric cars
    S["engine_ev_avas_rev"] = engine_synth.ev_avas_loop(reverse=True)       # EU AVAS reverse pulse for electric cars
    S["engine"] = S["engine_i4"]
    t2 = _t(2.0)                                                            # helicopter: 18 Hz blade slap over turbine whine (2 s, loops clean)
    ph = (t2 * 18.0) % 1.0
    slap = np.exp(-ph * 9.0) * _lp(rng.standard_normal(len(t2)).astype(np.float32), 6) * 2.2 + np.sin(2 * np.pi * 18 * t2) * 0.8 * np.exp(-ph * 4.0)
    whine = np.sin(2 * np.pi * 2100 * t2) * 0.05 + np.sin(2 * np.pi * 3150 * t2) * 0.025 + _lp(rng.standard_normal(len(t2)).astype(np.float32), 3) * 0.12
    x = slap + whine
    S["rotor"] = (x / np.abs(x).max() * 0.6).astype(np.float32)
    # damaged engine: rough chugging and heavy clunking built from the real recordings' spectra and pulse spacing (engine_synth.py), plus one-shot bangs
    S["engine_misfire"] = engine_synth.misfire_loop()
    S["engine_knock"] = engine_synth.knock_loop()
    S["engine_stall"] = engine_synth.stall("i4")
    for nm in [n_ for n_ in S if n_.startswith("engine_") and n_ not in ("engine_stall",)]:
        S["ai_" + nm] = S[nm]                                                # traffic engines: own sound instance so the player's engine is not shared
    # horn
    t = _t(0.55)
    x = (np.sin(2 * np.pi * 415 * t) + 0.6 * np.sin(2 * np.pi * 523 * t) + 0.3 * np.sign(np.sin(2 * np.pi * 415 * t))) * np.minimum(1, t / 0.02) * np.minimum(1, (0.55 - t) / 0.05)
    S["horn"] = x / np.abs(x).max() * 0.5
    # exhaust pops of an open pipe: a hard crack on a short low boom, three of them
    for k_, (suf, f0) in enumerate((("", 92.0), ("_b", 118.0), ("_c", 74.0))):
        t = _t(0.2)
        r_ = np.random.default_rng(70 + k_)                                 # its own generator: the sounds below stay as they were
        x = _lp(r_.standard_normal(len(t)).astype(np.float32), 2) * np.exp(-t / 0.014) * 1.6 \
            + np.sin(2 * np.pi * f0 * t) * np.exp(-t / 0.055) + _lp(r_.standard_normal(len(t)).astype(np.float32), 14) * np.exp(-t / 0.05)
        S["exhaust_pop" + suf] = np.tanh(2.2 * x / np.abs(x).max()).astype(np.float32) * 0.9
    # crash: noise burst + low thump
    t = _t(0.7)
    nz = rng.standard_normal(len(t)).astype(np.float32)
    x = _lp(nz, 3) * np.exp(-t / 0.12) + np.sin(2 * np.pi * 70 * t) * np.exp(-t / 0.18) * 1.2
    S["crash"] = x / np.abs(x).max() * 0.8
    # fist and kick
    t = _t(0.16)
    x = np.sin(2 * np.pi * (120 - 380 * t) * t) * np.exp(-t / 0.05) + _lp(rng.standard_normal(len(t)).astype(np.float32), 6) * np.exp(-t / 0.03) * 0.8
    S["punch"] = x / np.abs(x).max() * 0.8
    t = _t(0.22)
    x = np.sin(2 * np.pi * (90 - 200 * t) * t) * np.exp(-t / 0.08) * 1.2 + _lp(rng.standard_normal(len(t)).astype(np.float32), 4) * np.exp(-t / 0.05)
    S["kick"] = x / np.abs(x).max() * 0.85
    # brass knuckles: sharp metallic ring over a short hard thud
    t = _t(0.2)
    x = (np.sin(2 * np.pi * 2300 * t) + 0.6 * np.sin(2 * np.pi * 3470 * t)) * np.exp(-t / 0.03) * 0.5 \
        + np.sin(2 * np.pi * (140 - 300 * t) * t) * np.exp(-t / 0.04) + _lp(rng.standard_normal(len(t)).astype(np.float32), 5) * np.exp(-t / 0.02) * 0.6
    S["knuckles_hit"] = x / np.abs(x).max() * 0.8
    # chain: a burst of clinking links (random metallic pings) on a wet slap
    t = _t(0.45)
    x = _lp(rng.standard_normal(len(t)).astype(np.float32), 4) * np.exp(-t / 0.025) * 1.2
    for _ in range(14):
        t0, fr = rng.uniform(0, 0.25), rng.uniform(1800, 4200)
        tt = np.maximum(t - t0, 0)
        x = x + np.sin(2 * np.pi * fr * tt) * np.exp(-tt / 0.03) * (t >= t0) * rng.uniform(0.2, 0.6)
    S["chain_hit"] = x / np.abs(x).max() * 0.8
    # chain swung through the air: rising whoosh with rattling links
    t = _t(0.4)
    env = np.sin(np.pi * t / 0.4) ** 2
    x = _lp(rng.standard_normal(len(t)).astype(np.float32), 6) * env * 0.8
    for k in range(12):
        t0, fr = 0.03 + k * 0.03 + rng.uniform(0, 0.015), rng.uniform(2200, 4500)
        tt = np.maximum(t - t0, 0)
        x = x + np.sin(2 * np.pi * fr * tt) * np.exp(-tt / 0.015) * (t >= t0) * 0.3 * env
    S["chain_swing"] = x / np.abs(x).max() * 0.6
    # gun
    t = _t(0.35)
    x = rng.standard_normal(len(t)).astype(np.float32) * np.exp(-t / 0.05) + np.sin(2 * np.pi * 120 * t) * np.exp(-t / 0.1)
    S["shot"] = x / np.abs(x).max() * 0.8
    # explosion
    t = _t(1.6)
    x = _lp(rng.standard_normal(len(t)).astype(np.float32), 18) * np.exp(-t / 0.45) * 3 + np.sin(2 * np.pi * 45 * t) * np.exp(-t / 0.5)
    S["boom"] = x / np.abs(x).max() * 0.9
    # splash
    t = _t(0.6)
    x = _lp(rng.standard_normal(len(t)).astype(np.float32), 5) * np.exp(-t / 0.2) * (1 + np.sin(2 * np.pi * 14 * t) * 0.4)
    S["splash"] = x / np.abs(x).max() * 0.6
    # pickup chimes
    t = _t(0.3)
    S["chime"] = (np.sin(2 * np.pi * 660 * t) * np.minimum(1, t / 0.005) + np.sin(2 * np.pi * 990 * np.maximum(t - 0.07, 0)) * (t > 0.07)) * np.exp(-t / 0.12) * 0.45
    t = _t(0.25)
    tk = _t(0.05)
    S["tick"] = (np.sin(2 * np.pi * 1800 * tk) * np.exp(-tk / 0.012) * 0.35).astype(np.float32)
    tw = _t(0.6)
    S["pick"] = ((np.sin(2 * np.pi * (330 + 500 * tw) * tw) + 0.6 * np.sin(2 * np.pi * (495 + 750 * tw) * tw))
                 * np.minimum(1, tw / 0.02) * np.exp(-tw / 0.22) * 0.4).astype(np.float32)
    S["cash"] = (np.sin(2 * np.pi * 1320 * t) + 0.5 * np.sin(2 * np.pi * 1980 * t)) * np.exp(-t / 0.07) * 0.4
    tg = _t(0.5)                                             # weapon pickup: bright rising three-note jingle
    gj = np.zeros_like(tg)
    for i, f in enumerate((660, 880, 1320)):
        u = np.clip(tg - 0.07 * i, 0, None)
        gj += (np.sin(2 * np.pi * f * u) + 0.4 * np.sin(2 * np.pi * 2 * f * u)) * (tg >= 0.07 * i) * np.minimum(1, u / 0.005) * np.exp(-u / 0.12)
    S["gun_jingle"] = (gj / np.abs(gj).max() * 0.45).astype(np.float32)
    # crunch (eating)
    t = _t(0.4)
    gate = (np.sin(2 * np.pi * 13 * t) > 0.2).astype(np.float32)
    S["eat"] = _lp(rng.standard_normal(len(t)).astype(np.float32), 3) * gate * np.exp(-t / 0.25) * 1.2
    # sirens: police yelp, ambulance hi-lo, fire engine slow wail (each seamless)
    def sweep(period, f0, f1, shape):
        t = _t(period)
        u = shape(t / period)
        fr = f0 + (f1 - f0) * u
        ph = np.cumsum(2 * np.pi * fr / SR)
        x = np.sin(ph) + 0.3 * np.sin(2 * ph) + 0.1 * np.sin(3 * ph)
        return x / np.abs(x).max() * 0.35
    S["siren_police"] = sweep(1.0, 700, 1500, lambda u: 0.5 - 0.5 * np.cos(2 * np.pi * u * 2))
    S["siren_amb"] = sweep(1.2, 700, 950, lambda u: (np.floor(u * 2) % 2).astype(np.float32))
    S["siren_fire"] = sweep(3.2, 380, 820, lambda u: 0.5 - 0.5 * np.cos(2 * np.pi * u))
    S["siren"] = S["siren_police"]
    # horns
    t = _t(0.35)
    x = (np.sin(2 * np.pi * 540 * t) + 0.5 * np.sin(2 * np.pi * 680 * t)) * np.minimum(1, t / 0.01) * np.minimum(1, (0.35 - t) / 0.04)
    S["horn_small"] = x / np.abs(x).max() * 0.45
    t = _t(0.9)
    x = (np.sin(2 * np.pi * 196 * t) + 0.7 * np.sin(2 * np.pi * 247 * t) + 0.4 * np.sign(np.sin(2 * np.pi * 196 * t))) * np.minimum(1, t / 0.03) * np.minimum(1, (0.9 - t) / 0.1)
    S["horn_truck"] = x / np.abs(x).max() * 0.6
    notes = (392, 392, 392, 523, 659)                                       # wedding / ice-cream-van jingle
    x = np.concatenate([np.sin(2 * np.pi * f * _t(0.16)) * np.minimum(1, _t(0.16) / 0.01) * np.minimum(1, (0.16 - _t(0.16)) / 0.03) for f in notes])
    S["horn_jingle"] = x * 0.4
    t = _t(0.55)
    env = np.minimum(1, t / 0.012) * np.minimum(1, (0.55 - t) / 0.06)
    S["horn_dual"] = (np.sin(2 * np.pi * 330 * t) + 0.8 * np.sin(2 * np.pi * 495 * t) + 0.24 * np.sign(np.sin(2 * np.pi * 330 * t))) * env * 0.45
    t = _t(0.48)
    f = 300 + 4 * np.sin(2 * np.pi * 4 * t)
    ph = 2 * np.pi * np.cumsum(f) / SR
    env = np.minimum(1, t / 0.015) * np.minimum(1, (0.48 - t) / 0.055)
    S["horn_vintage"] = (np.sin(ph) + 0.55 * np.sin(2 * ph) + 0.3 * np.sin(3 * ph) + 0.16 * np.sin(4 * ph)) * env * 0.45
    # tyre screech (loop): rubber stick-slip squeal = a wavering ~1.1 kHz tone with harmonics and flutter, over a little band noise
    t = _t(2.0)
    drift = _lp(rng.standard_normal(len(t)), 2000)                         # slow random pitch wander
    f = 1100 * (1 + 0.06 * drift / (np.abs(drift).max() + 1e-9) + 0.015 * np.sin(2 * np.pi * 5.3 * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(ph) + 0.5 * np.sin(2 * ph + 0.3) + 0.25 * np.sin(3 * ph + 1.1)
    flut = 0.75 + 0.25 * np.sin(2 * np.pi * 27 * t + 2 * np.sin(2 * np.pi * 3.1 * t))
    nz = rng.standard_normal(len(t))
    band = _lp(nz - _lp(nz, 10), 3)
    x = (tone * flut + 0.35 * band / (np.abs(band).max() + 1e-9)).astype(np.float32)
    S["screech"] = _loopify(x / np.abs(x).max() * 0.45, 0.15)
    # water spray (loop)
    t = _t(1.0)
    x = _lp(rng.standard_normal(len(t)).astype(np.float32), 3) * (1 + 0.3 * np.sin(2 * np.pi * 13 * t))
    S["spray"] = _loopify(x / np.abs(x).max() * 0.4, 0.1)
    # building site (loop 6 s): diesel mixer drum rumble, irregular hammer blows, a drill burst and a metal clank
    t = _t(6.0)
    nz = rng.standard_normal(len(t)).astype(np.float32)
    x = _lp(nz, 50) * 5 * (1 + 0.3 * np.sin(2 * np.pi * 1.6 * t)) + 0.5 * np.sin(2 * np.pi * 46 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.8 * t))
    for st in (0.4, 0.95, 1.5, 2.4, 2.8, 3.3, 4.3, 4.65, 5.3):                         # hammer: sharp tick + short ring
        i0 = int(st * SR)
        tt = _t(0.18)
        blow = (np.sin(2 * np.pi * 1100 * tt) * 0.5 + rng.standard_normal(len(tt)).astype(np.float32) * 0.6) * np.exp(-tt / 0.012)
        x[i0:i0 + len(tt)] += blow * 3.0
    tt = _t(0.9)
    drill = np.sign(np.sin(2 * np.pi * 170 * tt)) * 0.5 * (np.sin(2 * np.pi * 14 * tt) > -0.2) * np.minimum(1, tt / 0.05) * np.minimum(1, (0.9 - tt) / 0.1)
    i0 = int(3.5 * SR)
    x[i0:i0 + len(tt)] += drill * 1.6
    tt = _t(0.7)
    i0 = int(1.9 * SR)
    x[i0:i0 + len(tt)] += (np.sin(2 * np.pi * 1850 * tt) + 0.6 * np.sin(2 * np.pi * 2610 * tt)) * np.exp(-tt / 0.15) * 1.2        # steel clank
    S["construction"] = _loopify(x / np.abs(x).max() * 0.45)
    # ambience: crowd murmur, traffic roar, wind, dog bark, church bell
    t = _t(6.0)
    nz = rng.standard_normal(len(t)).astype(np.float32)
    voice = _lp(nz, 9) - _lp(nz, 30)
    syl = 0.55 + 0.45 * np.sin(2 * np.pi * 3.7 * t + 3 * np.sin(2 * np.pi * 0.3 * t)) * np.sin(2 * np.pi * 5.3 * t)
    x = voice * syl
    S["crowd"] = _loopify(x / np.abs(x).max() * 0.4)
    x = _lp(nz, 40) * 5 * (1 + 0.25 * np.sin(2 * np.pi * t / 2.0)) + _lp(nz, 8) * 0.5
    S["traffic"] = _loopify(x / np.abs(x).max() * 0.4)
    x = _lp(nz, 120) * 8 * (0.6 + 0.4 * np.sin(2 * np.pi * t / 6.0 + 1))
    S["wind"] = _loopify(x / np.abs(x).max() * 0.35)
    t = _t(0.5)
    x = np.zeros(len(t), np.float32)
    for st in (0.0, 0.2):
        i0 = int(st * SR)
        tt = _t(0.12)
        fr = 520 - 700 * tt
        x[i0:i0 + len(tt)] += (np.sin(np.cumsum(2 * np.pi * fr / SR)) + 0.4 * _lp(rng.standard_normal(len(tt)).astype(np.float32), 4)) * np.exp(-tt / 0.06)
    S["dog"] = x / np.abs(x).max() * 0.5
    # stray dogs, synthesized and fitted to four real recordings (pitch ~400-450 Hz and nearly flat, energy mostly 400-1300 Hz
    # with a peak near 900 Hz, 0.14-0.16 s long, a ~60 ms swell instead of a click, about 70% harmonic and 30% breath):
    # harmonics shaped by each recording's average spectrum, plus noise through the same shape.  "a".."d" = the four dogs.
    def bark(v, seed, n=1, gap=0.1, fs=1.0, ds=1.0):
        f0p, ap, db, dur, hnr = DOG_VOICES[v]
        r = np.random.default_rng(seed)
        hz = np.arange(len(db)) * 300.0
        out = np.zeros(int(SR * (dur * ds * n + gap * n + 0.1)), np.float32)
        for k in range(n):
            N = int(dur * ds * SR * (1 + 0.1 * r.uniform(-1, 1)))
            u = np.arange(N, dtype=np.float32) / N
            env = np.interp(u, np.linspace(0, 1, 8), ap)
            w = _lp(r.standard_normal(N).astype(np.float32), 300)
            w /= np.abs(w).std() + 1e-9
            f = np.interp(u, np.linspace(0, 1, 8), f0p) * fs * (1 + 0.015 * w) * (1 - 0.04 * k)
            ph = np.cumsum(2 * np.pi * f / SR)
            y = np.zeros(N, np.float32)
            for h in range(1, 20):
                fh = h * f
                if fh.min() > 5500:
                    break
                y += np.sin(h * ph + 0.7 * h) * 10 ** (np.interp(fh, hz, db) / 20) * (F1BOOST[v] if h == 1 else 1.0)
            y *= 1.0 + 0.1 * _lp(r.standard_normal(N).astype(np.float32), 30) * 3                       # uneven vocal-fold pulses
            nz = r.standard_normal(N + 512).astype(np.float32)
            G = 10 ** (np.interp(np.fft.rfftfreq(len(nz), 1 / SR), hz, db) / 20)
            hs = np.fft.irfft(np.fft.rfft(nz) * G, len(nz))[:N].astype(np.float32)
            y = y / (np.abs(y).max() + 1e-9) * hnr + hs / (np.abs(hs).max() + 1e-9) * (1 - hnr) * 0.7
            y *= env
            i0 = int(k * (dur * ds + gap) * SR)
            out[i0:i0 + N] += y * (1 - 0.1 * k)
        out -= _lp(out, 60)
        out = np.tanh(1.6 * out / np.abs(out).max()) / np.tanh(1.6)
        return (out * 0.9).astype(np.float32)
    S["bark_a"] = bark("a", 11)
    S["bark_b"] = bark("b", 12)
    S["bark_c"] = bark("c", 13)
    S["bark_d"] = bark("d", 14)
    S["yip"] = bark("a", 15, fs=1.7, ds=0.55)
    t = _t(3.0)
    x = sum(np.sin(2 * np.pi * f * t) * a for f, a in ((196, 1.0), (392, 0.5), (588, 0.3), (237, 0.4))) * np.exp(-t / 0.9)
    S["bell"] = x / np.abs(x).max() * 0.5
    t = _t(0.5)
    S["revive"] = (np.sin(2 * np.pi * 523 * t) * (t < 0.15) + np.sin(2 * np.pi * 659 * t) * ((t >= 0.15) & (t < 0.3)) + np.sin(2 * np.pi * 784 * t) * (t >= 0.3)) * np.exp(-(t % 0.15) / 0.2) * 0.4
    # city ambience: rumble + distant hiss (loop 6 s, faded ends)
    t = _t(6.0)
    nz = rng.standard_normal(len(t)).astype(np.float32)
    x = _lp(nz, 60) * 6 + _lp(nz, 6) * 0.4
    x *= 1 + 0.15 * np.sin(2 * np.pi * t / 3.0)
    S["city"] = _loopify(x / np.abs(x).max() * 0.35)
    # birds: sparse chirps
    t = _t(8.0)
    x = np.zeros(len(t), np.float32)
    for _ in range(9):
        st = rng.uniform(0.2, 7.2)
        i0 = int(st * SR)
        tt = _t(0.16)
        fr = 3000 + rng.uniform(0, 1200) + 900 * np.sin(2 * np.pi * rng.uniform(14, 26) * tt)
        x[i0:i0 + len(tt)] += np.sin(np.cumsum(2 * np.pi * fr / SR)) * np.exp(-tt / 0.07) * 0.5
    S["birds"] = _loopify(x)
    # footsteps: a heel strike (short filtered noise burst + body thump), then the toe settling ~70 ms later, with a shoe-sole
    # resonance per surface; three variants of each so a run of steps never repeats exactly
    def step(hard, thud_f, res_f, res_q, scuff, toe, dur=0.26):
        t = _t(dur)
        n = len(t)
        def burst(at, amp, lp_k, d):
            nz = rng.standard_normal(n).astype(np.float32)
            nz = _lp(nz, lp_k) if lp_k > 1 else nz
            env = np.where(t >= at, np.exp(-np.maximum(t - at, 0) / d), 0.0).astype(np.float32)
            env *= np.minimum(1.0, (t - at) / 0.0015).clip(0, 1)
            return nz * env * amp
        x = burst(0.0, hard, 2, 0.006) + burst(0.0, scuff, 7, 0.05)                      # heel click + scuff
        th = np.where(t >= 0, np.sin(2 * np.pi * thud_f * (1.0 - 1.8 * t) * t) * np.exp(-t / 0.045), 0.0)
        x = x + th * 0.9                                                                   # body weight
        x = x + np.sin(2 * np.pi * res_f * t) * np.exp(-t / res_q) * 0.35 * hard           # sole / surface ring
        x = x + burst(0.07, toe * hard, 4, 0.012) + np.where(t >= 0.07, np.sin(2 * np.pi * thud_f * 1.3 * (t - 0.07)) * np.exp(-(t - 0.07) / 0.03), 0.0) * toe * 0.6
        return (x / np.abs(x).max() * 0.7).astype(np.float32)
    # reference-matched boot step (footsteps.mp3 study): ~95% of the energy under 300 Hz, a dull thump (50-70 Hz or ~155 Hz,
    # the reference alternates the two foot sounds) with a short 3 ms attack, 40-100 ms body decay and a ragged low-passed tail
    def boot(f0, dur=0.3, tail=0.08, amp=1.0):
        t = _t(dur)
        n = len(t)
        att = np.minimum(1.0, t / 0.003)
        x = np.sin(2 * np.pi * f0 * (1.0 + 0.5 * np.exp(-t / 0.02)) * t) * np.exp(-t / 0.045) * att
        x = x + 0.5 * np.sin(2 * np.pi * f0 * 0.5 * t) * np.exp(-t / 0.07) * att
        nz = _lp(rng.standard_normal(n).astype(np.float32), 60) * 9
        x = x + nz * np.exp(-t / tail) * att * 0.5 * (1 + 0.5 * np.sin(2 * np.pi * rng.uniform(18, 30) * t))
        return (x / np.abs(x).max() * 0.7 * amp).astype(np.float32)
    for suf in ("", "_b", "_c"):
        j_ = rng.uniform(0.9, 1.12)
        S["step_asphalt" + suf] = boot((155 if suf == "_c" else 62) * j_)
        S["step_run_asphalt" + suf] = boot((165 if suf == "_c" else 75) * j_, 0.22, 0.05, 1.1)
        S["step_grass" + suf] = step(0.1, 70 * j_, 400 * j_, 0.02, 1.0, 0.3, 0.3)
        S["step_dirt" + suf] = step(0.35, 85 * j_, 800 * j_, 0.015, 1.3, 0.35, 0.28)
        S["step_wood" + suf] = boot((190 if suf == "_c" else 95) * j_, 0.32, 0.1)
    t = _t(0.3)
    nz = _lp(rng.standard_normal(len(t)).astype(np.float32), 4)
    x = nz * np.exp(-t / 0.06) + np.sin(2 * np.pi * (300 + 900 * t) * t) * np.exp(-t / 0.05) * 0.5
    S["puddle_step"] = (x / np.abs(x).max() * 0.6).astype(np.float32)
    # jumping: push-off (cloth rustle + sole scuff + a soft thump), landing = both feet one after the other, heavier than a step,
    # and hopping over a car (palm slap on sheet metal that rings, cloth scraping the paint) with a hollow landing on the roof/boot
    for suf in ("", "_b", "_c"):
        t = _t(0.28)
        sw = _lp(rng.standard_normal(len(t)).astype(np.float32), 5) * np.minimum(1.0, t / 0.03) * np.exp(-t / 0.09)
        pu = np.sin(2 * np.pi * rng.uniform(75, 95) * t) * np.exp(-t / 0.04) * np.minimum(1.0, t / 0.004)
        S["jump_up" + suf] = ((sw * 2.2 + pu * 0.7) / 1.8 * 0.55).astype(np.float32)
        j_ = rng.uniform(0.92, 1.1)
        for sf_, f_, tl_ in (("asphalt", 70, 0.1), ("grass", 55, 0.14), ("dirt", 62, 0.12), ("wood", 100, 0.1)):
            a_ = boot(f_ * j_, 0.42, tl_, 1.0)
            b_ = np.zeros_like(a_)
            sh = int(0.035 * SR)
            b_[sh:] = boot(f_ * 1.25 * j_, 0.42, tl_, 0.7)[:len(a_) - sh]
            x = a_ + b_
            if sf_ == "grass":
                x = _lp(x, 3)
            S["land_" + sf_ + suf] = (x / np.abs(x).max() * 0.85).astype(np.float32)
        t = _t(0.6)
        slap = np.sin(2 * np.pi * 330 * t) * np.exp(-t / 0.07) + 0.6 * np.sin(2 * np.pi * 790 * t) * np.exp(-t / 0.05) + 0.3 * np.sin(2 * np.pi * 1450 * t) * np.exp(-t / 0.03)
        slap = slap * np.minimum(1.0, t / 0.002) + _lp(rng.standard_normal(len(t)).astype(np.float32), 2) * np.exp(-t / 0.012) * 0.6
        sc = _lp(rng.standard_normal(len(t)).astype(np.float32), 4) * np.exp(-((t - 0.18) / 0.09) ** 2) * 0.5
        t2 = np.maximum(t - 0.3, 0)
        lan = (np.sin(2 * np.pi * 150 * t2) * np.exp(-t2 / 0.05) + 0.5 * np.sin(2 * np.pi * 410 * t2) * np.exp(-t2 / 0.08)) * (t >= 0.3) * 0.9
        x = slap + sc + lan
        S["vault_car" + suf] = (x / np.abs(x).max() * 0.8).astype(np.float32)
    # Single-cylinder four-stroke deck and two-stroke brush cutter under load.
    t = _t(3.)
    grass_rng = np.random.default_rng(921)
    for name, hz, blade in (("lawn_motor", 26, 96), ("trim_motor", 132, 216)):
        phase = 2*np.pi*hz*t + .28*np.sin(2*np.pi*4*t)
        exhaust = sum(np.sin(k*phase+.3*k*k)/k**.78 for k in range(1,17))
        hiss = grass_rng.standard_normal(len(t)).astype(np.float32)
        whir = np.sin(2*np.pi*blade*t) + .6*np.sin(4*np.pi*blade*t)
        S[name] = _loopify((exhaust + .24*whir + .7*_lp(hiss,6)*(.6+.4*np.cos(phase))).astype(np.float32))
    t = _t(.32)
    hiss = grass_rng.standard_normal(len(t)).astype(np.float32)
    S["trim_swipe"] = ((hiss-_lp(hiss,8)+.5*np.sin(2*np.pi*(880*t-770*t*t))) *
                       np.sin(np.pi*t/.32)**2).astype(np.float32)
    # Aluminium ring pull, then escaping carbonation.
    t = _t(.63)
    fizz = grass_rng.standard_normal(len(t)).astype(np.float32)
    S["beer_open"] = ((np.sin(2*np.pi*2150*t) + .6*np.sin(2*np.pi*3520*t)) * np.exp(-75*t)
                      + .42*(fizz-_lp(fizz, 6))*np.exp(-7*t)*np.minimum(1, t*90)).astype(np.float32)
    # crickets
    t = _t(4.0)
    carr = np.sin(2 * np.pi * 4300 * t)
    gate = (np.sin(2 * np.pi * 36 * t) > 0.4) * (np.sin(2 * np.pi * 2.0 * t) > -0.3)
    S["crickets"] = _loopify((carr * gate * 0.25).astype(np.float32))
    S.update(sfx_synth.build())                                         # every effect without a library recording: impacts, weapons, doors, machines, crowds, animals (reworked: realistic)
    S["dog_small"], S["dog_big"] = _pitched(S["bark_a"], 1.35), _pitched(S["bark_c"], 0.72)
    S["dog_pack_distant"] = _pack(S)
    S = loudness.level_all(S, LOOP_KEYS, SR)                            # one loudness scale for all (see loudness.py)
    return {k: _blare(x) if k.startswith("horn") else x for k, x in S.items()}   # ... and then the horns are far above it


def build_cached():
    """build(), remembered on disk (temp folder) keyed by a hash of the synthesis sources: the second launch skips ~3 s of numpy work."""
    import glob
    import hashlib
    try:
        h = hashlib.md5()
        for m_ in (__file__, sfx_synth.__file__, engine_synth.__file__, loudness.__file__):
            h.update(open(m_, "rb").read())
        path = os.path.join(tempfile.gettempdir(), "skopje242_sfx_%s.npz" % h.hexdigest()[:12])
        if os.path.exists(path):
            z = np.load(path)
            return {k_: z[k_] for k_ in z.files}
    except Exception:  # noqa: BLE001
        path = None
    S = build()
    if path:
        try:
            for old in glob.glob(os.path.join(tempfile.gettempdir(), "skopje242_sfx_*.npz")):
                os.remove(old)
            np.savez(path + ".tmp.npz", **S)
            os.replace(path + ".tmp.npz", path)
        except Exception:  # noqa: BLE001
            pass
    return S


def _pitched(x, r):
    return np.interp(np.arange(int(len(x) / r)) * r, np.arange(len(x)), x).astype(np.float32)


def _pack(S):
    """Far-off dogs answering each other: barks at random pitches, times and levels, low-passed and washed."""
    r = np.random.default_rng(31)
    out = np.zeros(int(3.0 * SR), np.float32)
    for _ in range(7):
        b = _pitched(S["bark_" + "abcd"[int(r.integers(4))]], float(r.uniform(0.7, 1.3))) * float(r.uniform(0.3, 1.0))
        i = int(r.uniform(0, 2.4) * SR)
        out[i:i + len(b)] += b[:len(out) - i]
    return sfx_synth.reverb(sfx_synth.filt(out, hi=1400), 0.9, 0.6, 1500).astype(np.float32)


def _loopify(x, fade=0.25):
    n = int(fade * SR)
    x = x.copy()
    ramp = np.linspace(0, 1, n, dtype=np.float32)
    x[:n] = x[:n] * ramp + x[-n:] * (1 - ramp)
    return x[:-n]


LOOP_KEYS = frozenset(k_ for k_ in ("siren_police", "siren_amb", "siren_fire", "siren", "screech", "spray", "lawn_motor", "trim_motor", "construction", "city", "birds", "crickets", "crowd", "traffic", "wind",
                                    "tyre_roll_asphalt", "tyre_gravel", "fire_crackle", "jackhammer", "concrete_mixer", "street_lamp_buzz", "power_transformer_hum", "neon_buzz",
                                    "car_alarm", "engine_misfire", "engine_knock", "ai_engine_misfire", "ai_engine_knock", "rotor")) | frozenset(
    p_ + n_ + h_ for p_ in ("ai_", "") for n_ in ("engine_i4", "engine_small", "engine_v8", "engine_diesel", "engine_truck", "engine_ev", "engine_tdi", "engine_bus", "engine_moto", "engine_tractor") for h_ in ("",) + tuple(s_ for s_, _ in engine_synth.LAYERS if s_)) | {
    "engine", "engine_ev_avas", "engine_ev_avas_rev", "ai_engine_ev_avas", "ai_engine_ev_avas_rev"}

ENGINE_STREAMS = frozenset(n_ for n_ in LOOP_KEYS if "engine_" in n_ and "misfire" not in n_ and "knock" not in n_)


class Audio:
    LOOPS = tuple(p_ + n_ + h_ for p_ in ("ai_", "") for n_ in ("engine_i4", "engine_small", "engine_v8", "engine_diesel", "engine_truck", "engine_ev", "engine_tdi", "engine_bus", "engine_moto", "engine_tractor") for h_ in ("",) + tuple(s_ for s_, _ in engine_synth.LAYERS if s_)) + ("engine_ev_avas", "engine_ev_avas_rev", "ai_engine_ev_avas", "ai_engine_ev_avas_rev", "engine_misfire", "engine_knock", "ai_engine_misfire", "siren_police", "siren_amb",
             "siren_fire", "screech", "spray", "lawn_motor", "trim_motor", "construction", "city", "birds", "crickets", "crowd", "traffic", "wind", "rotor")

    CACHE_MB = 300                                      # decoded library sounds kept in memory (least recently used go first)

    def __init__(self, mute=False, root=None, dry=False):
        self.ok = False
        self.snd = {}
        self.mus, self._mplay = {}, set()              # engine layers as seamless looping streams; the ones playing now
        self.dyn = []                                   # (sound, path) for speech clips, unloaded when finished
        self._own = {}                                  # path -> [start time, loudness curve, speaker] of the spoken lines
        self.master = 0.8
        self.duck = 1.0
        self.bus = {"sfx": 1.0, "ambient": 1.0, "speech": 1.0, "engine": 1.0, "traffic": 0.5}
        self._snd_vol, self._mus_vol = {}, {}
        self.cabin = False                              # you sit in a car: the world outside is muffled (low-passed, quieter)
        self.chase_ambience = 0.0
        self._ambient_src, self._ambient_snd = {}, {}
        self._ambient_keys = set()
        self._ambient_worker = None
        self._cur_far = {}
        self.muted = False
        self._tmp = None
        self.info, self.secs_of = {}, {}
        self.lib, self.req = {}, (0, 0, 0)              # v2.1 artist library: key -> mp3 paths; (requests written, catalogue size, done)
        self._ls, self._ls_mb, self._cur, self._last, self._vol = OrderedDict(), 0.0, {}, {}, {}
        self._jobs, self._done, self._pending, self._worker = queue.Queue(), {}, set(), None     # library files prepared off the game thread
        self._speak_q, self._speak_done, self._speak_worker, self._speak_seq, self._frame_loads = queue.Queue(), queue.Queue(), None, 0, 0
        self.lx = self.ly = 0.0
        self.dry, self.stats = dry, {}                 # dry run (cloud tests, no audio device): count what would play, library vs fallback
        self.rng = random.Random(21)
        self.pend, self.zoom, self.zk, self._lastp, self._cur_var = [], 0.7, {}, {}, {}
        self.set_zoom(0.7)
        if root:
            try:
                lib_root = os.environ.get("SK242_LIBRARY") or os.path.join(root, soundlib.LIB_DIR)
                raw, fresh, self.secs_of = soundlib.scan(lib_root, {r[0]: r[5] for r in soundcat.CATALOG})
                raw = {k: v for k, v in raw.items() if k in soundcat.AI_KEYS}    # old library files of short effects are ignored
                self.req = soundlib.write_requests(root, fresh)           # done = made from the current prompt; quality-rejected sounds are not re-requested
                if raw and (dry or not mute):
                    soundproc.Processor(self, lib_root, raw, os.path.join(root, "logs")).start(wait=dry)   # self.lib fills as keys pass the check
            except Exception:  # noqa: BLE001
                pass
        if dry:
            self.snd = dict.fromkeys(build_cached())
            self.ok = True
            return
        if mute:
            self.muted = True
            return
        try:
            if not open_device():                       # the loading-screen music may have opened it already
                return
            self._tmp = tempfile.mkdtemp(prefix="skopje_snd_")
            def prepare():
                files = []
                samples_all = build_cached()
                self._ambient_src = {name: samples for name, samples in samples_all.items()
                                     if name in LOOP_KEYS and not name.startswith("ai_engine")}
                self._ambient_keys = set(self._ambient_src)
                for name, samples in samples_all.items():
                    path = os.path.join(self._tmp, name + ".wav")
                    _save(path, samples)
                    files.append((name, path))
                return files

            for name, p in prepare():
                self.snd[name] = rl.load_sound(p)
                if name in ENGINE_STREAMS:                                  # engine layers loop seamlessly as streams: a Sound restarted when it
                    m_ = rl.load_music_stream(p)                            # ends left a gap (a tick every loop); streams wrap without one
                    m_.looping = True
                    self.mus[name] = m_
            self.ok = True
            if self._ambient_src:
                self._ambient_worker = threading.Thread(target=self._prepare_ambient_muffle, name="ambient-lowpass", daemon=True)
                self._ambient_worker.start()
        except Exception:  # noqa: BLE001
            self.ok = False

    # ---- v2.1 library: pick a version, balance its loudness, place it in space
    def listener(self, x, y):
        self.lx, self.ly = x, y

    def has_lib(self, name):
        return soundcat.ALIAS.get(name, name) in self.lib

    def _lib_load(self, name, path, row, far=False):
        """The cached sound for one library file, or None while it is still being prepared.  Decoding an mp3 and cleaning it
        (soundproc.prepare) takes 100-500 ms, so that runs on a worker thread; the game thread only loads the finished wav."""
        k = (name, path, far)
        if k in self._ls:
            self._ls.move_to_end(k)
            return self._ls[k][0]
        if k in self._done and getattr(self, "_frame_loads", 0) >= 1:
            return None
        done = self._done.pop(k, None)
        if done is None:
            if k not in self._pending:
                self._pending.add(k)
                if self._worker is None:
                    self._worker = threading.Thread(target=self._prepare_loop, daemon=True)
                    self._worker.start()
                self._jobs.put((k, path, row, far))
            return None
        self._pending.discard(k)
        pcm, sr, mb = done
        if pcm is None:
            return None
        w = rl.Wave(len(pcm), sr, 16, 1, rl.ffi.from_buffer(pcm))
        s = rl.load_sound_from_wave(w)
        self._frame_loads = getattr(self, "_frame_loads", 0) + 1
        self._ls[k] = (s, mb)
        self._ls_mb += mb
        for _ in range(len(self._ls)):
            if self._ls_mb <= self.CACHE_MB or len(self._ls) < 2:
                break
            (k0, (s0, mb0)) = next(iter(self._ls.items()))
            if k0 == k or any(c is s0 for c in self._cur.values()):
                self._ls.move_to_end(k0)
                continue
            del self._ls[k0]
            self._snd_vol.pop(id(s0), None)
            rl.unload_sound(s0)
            self._ls_mb -= mb0
        return s

    def _prepare_loop(self):
        """Background thread that has the model workers prepare library files one at a time. Done in this process, the filtering
        took up to 0.87 of a core and, through the interpreter lock, made every part of the frame about 1.4 times slower."""
        while True:
            k, path, row, far = self._jobs.get()
            try:
                self._done[k] = modelpool.call(_prepare_file, path, self.info.get(path, {}), row, far)
            except Exception:  # noqa: BLE001 - a broken file falls back to the procedural sound
                self._done[k] = (None, 0, 0.0)

    def _ready(self, name, path, far):
        k = (name, path, far)
        return k in self._ls or k in self._done

    def _muffled_fallback(self, name):
        return self._ambient_snd.get(name)

    def _prepare_ambient_muffle(self):
        try:
            samples = modelpool.call(_muffle_ambient, self._ambient_src)
            for name, x in samples.items():
                try:
                    pcm = np.ascontiguousarray((np.clip(x, -1.0, 1.0) * 32000.0).astype(np.int16))
                    w = rl.Wave(len(pcm), SR, 16, 1, rl.ffi.from_buffer(pcm))
                    sound = rl.load_sound_from_wave(w)
                    if rl.is_sound_valid(sound):
                        self._ambient_snd[name] = sound
                    else:
                        rl.unload_sound(sound)
                except Exception:  # noqa: BLE001
                    pass
        except Exception:  # noqa: BLE001 - library far copies still provide low-passed ambience
            pass
        finally:
            self._ambient_src = {}

    def set_chase_ambience(self, value):
        self.chase_ambience = max(0.0, min(1.0, float(value)))

    def _pick(self, name, far=False, variant=None, bus=None):
        """(sound, from_library, row): a random library version (never the one played last) or the procedural fallback."""
        key = soundcat.ALIAS.get(name, name)
        row = soundcat.BY_KEY.get(key)
        paths = self.lib.get(key)
        if self.dry:
            fb = name if name in self.snd else (row[7] if row and row[7] in self.snd else None)
            src = "lib" if paths and row else ("fallback:" + fb if fb else None)
            if src:
                self.stats[(name, src)] = self.stats.get((name, src), 0) + 1
            return (self if src else None), bool(paths), row
        if paths and row:
            if variant is None:                                      # prefer versions that are ready; get one more ready for next time
                ready = [q for q in paths if self._ready(name, q, far)]
                if len(ready) < len(paths):
                    try:
                        self._lib_load(name, self.rng.choice([q for q in paths if q not in ready]), row, far)
                    except Exception:  # noqa: BLE001
                        pass
                paths = ready or paths
            for _ in range(len(paths)):
                last = self._last.get(name)
                if variant is not None:                              # a fixed version (e.g. one car always has the same engine recording)
                    p = sorted(paths)[(variant + _) % len(paths)]
                else:
                    p = self.rng.choice(paths) if len(paths) < 2 else self.rng.choice([q for q in paths if q != last])
                self._last[name] = p
                try:
                    s = self._lib_load(name, p, row, far)
                except Exception:  # noqa: BLE001
                    s = None
                if s is not None:
                    return s, True, row
                paths = [q for q in paths if q != p]
                if not paths:
                    break
        fb = name if name in self.snd else (row[7] if row and row[7] in self.snd else None)
        s = self.snd[fb] if fb else None
        if s is not None and far and bus in ("ambient", "engine") and fb in self._ambient_keys:
            muffled = self._muffled_fallback(fb)
            if muffled is not None:
                s = muffled
        return s, False, row

    def at(self, name, x, y, vol=1.0, pitch=1.0, bus="sfx", maxd=140.0, ref=8.0, delayed=True):
        """One-shot placed in the world: quieter with distance (silent beyond maxd), panned by where it is from the listener,
        arriving late by distance / speed of sound (an explosion 300 m away is heard about a second after it is seen)."""
        d = math.hypot(x - self.lx, y - self.ly)
        if d >= maxd:
            return
        k = (ref / max(d, ref)) * (1.0 - (d / maxd) ** 2)
        pan = 0.5 + 0.45 * max(-1.0, min(1.0, (x - self.lx) / max(d, 12.0)))
        far = d > 45.0 or self.zoom < 0.3 or self.cabin             # distant, zoomed far out or heard from inside a car: the muffled copy
        if self.cabin:
            k *= CABIN
        t = d / 343.0
        if delayed and t > 0.07 and len(self.pend) < 64:
            self.pend.append((time.perf_counter() + t, name, vol * k, pitch, bus, pan, far))
        else:
            self.play(name, vol * k, pitch, bus, pan, far=far)

    def horn(self, name, x, y, pitch=1.0):
        """A vehicle horn: the loudest thing on the street, heard through your own car's body too."""
        d = math.hypot(x - self.lx, y - self.ly)
        if d >= HORN_MAXD or not self.ok or self.muted:
            return
        now = time.perf_counter()
        if now - self._lastp.get(name, -9.0) < 0.04:
            return
        self._lastp[name] = now
        k = 1.0 if d <= HORN_REF else (HORN_REF / d) ** 0.8 * (1.0 - (d / HORN_MAXD) ** 2)
        try:
            s = self._pick(name, False)[0]
            if s is None or self.dry:
                return
            base = k * HORN_BOOST * self.master * self.bus.get("sfx", 1.0)
            self._snd_vol[id(s)] = (s, base)
            rl.set_sound_volume(s, base * self.duck)
            rl.set_sound_pitch(s, pitch)
            rl.set_sound_pan(s, 0.5 + 0.45 * max(-1.0, min(1.0, (x - self.lx) / max(d, 12.0))))
            rl.play_sound(s)
        except Exception:  # noqa: BLE001
            pass

    def set_duck(self, factor):
        """Scale all non-speech audio (loops, engine streams, active one-shots) by factor in [0, 1]."""
        factor = max(0.0, min(1.0, float(factor)))
        if abs(factor - self.duck) < 1e-4:
            return
        self.duck = factor
        if not self.ok or self.dry:
            return
        for name in list(self._mplay):
            m_ = self.mus.get(name)
            if m_ is not None:
                try:
                    rl.set_music_volume(m_, self._mus_vol.get(name, 0.0) * factor)
                except Exception:  # noqa: BLE001
                    pass
        for sid, (s, base) in list(self._snd_vol.items()):
            try:
                if rl.is_sound_playing(s):
                    rl.set_sound_volume(s, base * factor)
                else:
                    self._snd_vol.pop(sid, None)
            except Exception:  # noqa: BLE001
                self._snd_vol.pop(sid, None)

    def drain_speech(self):
        """Start any freshly levelled speech clip directly from memory (zero temp WAV disk I/O)."""
        latest = None
        try:
            while True:
                latest = self._speak_done.get_nowait()
        except queue.Empty:
            pass
        if latest is not None:
            seq, pcm_out, sr, vol, gain, clear = latest
            try:
                if self.ok and not self.muted and pcm_out is not None and len(pcm_out):
                    for o, _k in self.dyn:
                        rl.stop_sound(o)
                    w = rl.Wave(len(pcm_out), int(sr), 16, 1, rl.ffi.from_buffer(pcm_out))
                    s = rl.load_sound_from_wave(w)
                    self._frame_loads += 1
                    sp_bus = self.bus.get("speech", 1.0)
                    if clear:
                        v = min(1.0, vol) * self.master * (min(1.0, sp_bus * 1.35) if sp_bus > 0 else 0.0)
                    else:
                        v = min(1.0, vol * (1.0 if gain > 1.0 else self.zk["speech"])) * self.master * sp_bus
                    rl.set_sound_volume(s, v)
                    rl.play_sound(s)
                    self.dyn.append((s, seq))
            except Exception:  # noqa: BLE001
                pass

    def update(self, paused=False):
        """Play the sounds whose travel time has passed; feed the engine streams that are playing; drain prepared speech."""
        self._frame_loads = 0
        self.drain_speech()
        for n_ in self._mplay:
            rl.update_music_stream(self.mus[n_])
        if not paused and self.pend:
            now = time.perf_counter()
            due = [q for q in self.pend if q[0] <= now]
            if due:
                self.pend = [q for q in self.pend if q[0] > now]
                for _t, name, vol, pitch, bus, pan, far in due:
                    self.play(name, vol, pitch, bus, pan, far=far)

    def set_zoom(self, c):
        """c: 0 = camera far out, 1 = right down in the street.  Close: street detail and speech.  Far: those fade, the muffled city and wind bed takes over."""
        self.zoom = c
        self.zk = {"sfx": 0.3 + 0.7 * c, "engine": 0.35 + 0.65 * c, "traffic": 0.35 + 0.65 * c, "ambient": 0.3 + 0.7 * c, "speech": 0.08 + 0.92 * c ** 1.3}

    BED = ("city", "wind", "amb_city_far", "amb_wind_high", "amb_wind_trees", "amb_hill_wind")

    def _set(self, s, vol, pitch, bus, pan, name=None, boost=1.0):
        z = (0.6 + 0.8 * (1.0 - self.zoom)) if name in self.BED else self.zk.get(bus, 1.0)       # the bed grows as you zoom out, the detail fades
        base = min(1.0, vol * z) * boost * self.master * self.bus.get(bus, 1.0)
        if bus != "speech":
            self._snd_vol[id(s)] = (s, base)
        rl.set_sound_volume(s, base * (1.0 if bus == "speech" else self.duck))
        rl.set_sound_pitch(s, pitch)
        rl.set_sound_pan(s, pan)

    def play(self, name, vol=1.0, pitch=1.0, bus="sfx", pan=0.5, far=False):
        if not self.ok or self.muted or vol <= 0.01:
            return
        try:
            if bus == "ambient" and self.chase_ambience > 0.0:
                vol *= 1.0 - 0.65 * self.chase_ambience
                far = far or self.chase_ambience > 0.15
                if vol <= 0.01:
                    return
            now = time.perf_counter()
            if now - self._lastp.get(name, -9.0) < 0.04:            # the same sound twice within 40 ms is one hit, not two voices
                return
            self._lastp[name] = now
            s, lib, row = self._pick(name, far, bus=bus)
            if s is None:
                return
            if self.dry:
                return
            if lib and not row[2]:
                v = soundcat.pitch_var(row)                         # real recordings already vary; a category-sized random detune on top
                pitch = 1.0 + self.rng.uniform(-v, v)
            self._set(s, vol, pitch, bus, pan, name)
            rl.play_sound(s)
        except Exception:  # noqa: BLE001
            pass

    def loop(self, name, vol, pitch=1.0, bus="ambient", pan=0.5, variant=None, boost=1.0):
        """Keep a looping sound going at the given volume (0 stops it).  A library loop starts another version each time it wraps.
        boost: amplification on top of the 0..1 volume (a loud exhaust)."""
        if not self.ok:
            return
        try:
            if self.dry:
                if vol > 0.01:
                    self._pick(name, False, variant)
                return
            playing = self.__dict__.setdefault("_playing", set())
            if vol <= 0.01 and name not in playing and name not in self._mplay:
                if bus == "ambient" and name in self._vol:
                    v0 = self._vol[name]
                    if v0 <= 0.01:
                        return
                else:
                    return
            ego = bus == "engine" and name.startswith("engine")
            filtered = ego and self.chase_ambience > 0.15
            if ego:
                vol *= 1.0 - 0.65 * self.chase_ambience
            m_ = self.mus.get(name)
            if filtered and name in self._ambient_snd and m_ is not None:
                if name in self._mplay:
                    rl.stop_music_stream(m_)
                    self._mplay.discard(name)
                m_ = None
            if m_ is not None and not self.lib.get(soundcat.ALIAS.get(name, name)):
                if ego and name in playing:
                    rl.stop_sound(self._cur.pop(name))
                    playing.discard(name)
                if self.cabin and not name.startswith("engine_"):
                    vol *= CABIN
                if vol <= 0.01 or self.muted:
                    if name in self._mplay:
                        rl.stop_music_stream(m_)
                        self._mplay.discard(name)
                    return
                base = min(1.0, vol * self.zk.get(bus, 1.0)) * boost * self.master * self.bus.get(bus, 1.0)
                self._mus_vol[name] = base
                rl.set_music_volume(m_, base * self.duck)
                rl.set_music_pitch(m_, pitch)
                rl.set_music_pan(m_, pan)
                if name not in self._mplay:
                    rl.play_music_stream(m_)
                    self._mplay.add(name)
                return
            s = self._cur.get(name)
            muff = filtered or self.cabin and not name.startswith("engine_")     # inside a car: everything but your own engine through the body
            if bus == "ambient" and self.chase_ambience > 0.15:
                muff = True
                vol *= 1.0 - 0.65 * self.chase_ambience
            if muff:
                vol *= CABIN
            if s is not None and self._cur_far.get(name, False) != muff:
                rl.stop_sound(s)                                    # got in / out: swap to the muffled / clear recording
                s = self._cur[name] = None
                playing.discard(name)
            if self.muted:
                vol = self._vol[name] = 0.0
            elif bus == "ambient":                                  # ambience eases in and out instead of jumping with the place
                v0 = self._vol.get(name, 0.0)
                vol = self._vol[name] = v0 + (vol - v0) * 0.05 if abs(vol - v0) > 0.004 else vol
            if vol <= 0.01 or self.muted:
                if s is not None and name in playing:
                    if rl.is_sound_playing(s):
                        rl.stop_sound(s)
                    playing.discard(name)
                return
            if s is not None and variant is not None and self._cur_var.get(name) != variant:
                rl.stop_sound(s)                                    # another car: its own recording
                s = None
                playing.discard(name)
            if s is None or not rl.is_sound_playing(s):
                s = self._pick(name, muff, variant, bus)[0]
                if s is None:
                    playing.discard(name)
                    return
                self._cur[name], self._cur_var[name], self._cur_far[name] = s, variant, muff
                playing.add(name)
                self._set(s, vol, pitch, bus, pan, name, boost)
                rl.play_sound(s)
                return
            self._set(s, vol, pitch, bus, pan, name, boost)
        except Exception:  # noqa: BLE001
            pass

    def _speak_loop(self):
        """Worker thread: level & filter speech clips into in-memory int16 PCM (no temp WAV disk I/O)."""
        while True:
            seq, pcm, vol, sr, muffle, gain, clear, who = self._speak_q.get()
            if seq < self._speak_seq:
                continue
            try:
                x = pcm.astype(np.float32) / 32768.0
                pv = float(np.abs(x).max())
                target_lufs = (loudness.SPEECH_LUFS + 5.0) if clear else (loudness.SPEECH_LUFS + 20 * math.log10(max(pv, 0.3)))
                x = loudness.level(x, sr, target_lufs)
                if clear:
                    pk = float(np.abs(x).max()) or 1.0
                    if pk > 0.96:
                        x = x * (0.96 / pk)
                if muffle and len(x) > 16:
                    fq = np.fft.rfftfreq(len(x), 1.0 / sr)
                    x = np.fft.irfft(np.fft.rfft(x) / np.sqrt(1.0 + (fq / 650.0) ** 6), len(x)).astype(np.float32)
                    vol *= CABIN
                if gain != 1.0:
                    x = np.tanh(x * gain)
                pcm_out = np.ascontiguousarray((np.clip(x, -1.0, 1.0) * 32767.0).astype(np.int16))
                if who:                                      # loudness every 20 ms, the loudest = a wide open mouth
                    n = max(1, int(sr) // 50)
                    env = np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(axis=1))
                    self._own[seq] = [None, env * .28 / max(1e-6, float(env.max(initial=0.0))), who]
                self._speak_done.put((seq, pcm_out, sr, vol, gain, clear))
            except Exception:  # noqa: BLE001
                pass

    def speak(self, pcm, vol, sr=SR, muffle=False, gain=1.0, clear=False, who=None):
        """muffle: someone outside while you sit in a car - low-passed through the car body, quieter.
        clear: louder, undistorted foreground narration (bypasses zoom/muffle).
        who: who is talking (voice_level moves the mouth)."""
        if not self.ok or self.muted:
            return
        try:
            self._speak_seq += 1
            if self._speak_worker is None:
                self._speak_worker = threading.Thread(target=self._speak_loop, name="audio-speech", daemon=True)
                self._speak_worker.start()
            self._speak_q.put((self._speak_seq, pcm, vol, sr, muffle, gain, clear, who))
        except Exception:  # noqa: BLE001
            pass

    def speaking(self):
        return bool(self._speak_worker and (not self._speak_q.empty() or not self._speak_done.empty())) or any(rl.is_sound_playing(s) for s, _p in self.dyn)

    def voice_level(self, now):
        """(who is saying a line, how loud right now on the scale of voice.level_of); (None, 0) in silence."""
        for s, p in self.dyn:
            line = self._own.get(p)
            if line is not None and rl.is_sound_playing(s):
                if line[0] is None:
                    line[0] = now
                i = int((now - line[0]) * 50)
                return line[2], float(line[1][i]) if i < len(line[1]) else 0.0
        return None, 0.0

    def stop_speech(self):
        """Immediately silence any active or queued speech clip."""
        self._speak_seq += 1
        while not self._speak_done.empty():
            try:
                self._speak_done.get_nowait()
            except queue.Empty:
                break
        for s, _k in self.dyn:
            try:
                if rl.is_sound_playing(s):
                    rl.stop_sound(s)
            except Exception:  # noqa: BLE001
                pass

    def reap(self):
        keep = []
        for s, k in self.dyn:
            try:
                if rl.is_sound_playing(s):
                    keep.append((s, k))
                else:
                    rl.unload_sound(s)
                    self._own.pop(k, None)
            except Exception:  # noqa: BLE001
                pass
        self.dyn = keep

    def close(self):
        try:
            if self._ambient_worker is not None:
                self._ambient_worker.join()
            for s in self._ambient_snd.values():
                rl.unload_sound(s)
            for s in self.snd.values():
                rl.unload_sound(s)
            for s, _mb in self._ls.values():
                rl.unload_sound(s)
            for m_ in self.mus.values():
                rl.unload_music_stream(m_)
            rl.close_audio_device()
        except Exception:  # noqa: BLE001
            pass
