"""Circular, pre-rendered engine stems. Only gains and playback rates change in the game."""
from typing import NamedTuple

import numpy as np

SR = 22050


class Motor(NamedTuple):
    idle: int
    shift: int
    # Relative pulse strengths in firing order over a complete repeating cycle.
    pattern: tuple
    body: int
    intake: int
    clatter: float = 0.0
    two_stroke: bool = False


PROFILES = {
    "i4": Motor(800, 3700, (1, .94, .98, .92), 105, 480),
    "small": Motor(880, 4000, (1, .82, .93, .76), 139, 730),
    "twin": Motor(860, 3750, (1, .76), 122, 620),
    "two": Motor(930, 3900, (1, .81), 163, 890, two_stroke=True),
    # Uneven bank contribution at the tailpipe of a cross-plane eight.
    "v8": Motor(710, 4150, (1, .55, 1, .93, .55, 1, .54, .58), 84, 360),
    "diesel": Motor(770, 2950, (1, .82, .95, .89), 94, 420, .87),
    "tdi": Motor(850, 3450, (1, .93, .89, .96), 119, 620, 1.0),
    "bus": Motor(620, 2080, (1, .92, .87, .96, .91, .86), 78, 325, .57),
    "truck": Motor(590, 1950, (1, .79, .96, .88, .92, .83), 66, 270, .72),
    "tractor": Motor(690, 2130, (1, .73, .89), 82, 390, 1.12),
    "moto": Motor(1450, 6750, (1,), 204, 1210, two_stroke=True),
    "scooter": Motor(1550, 6350, (1,), 173, 1050),
}

# One continuously pitched low-order voice. Only the noisy, fixed-resonance detail
# crossfades. A stream coming in from sample zero cannot cancel the crank fundamental.
LAYERS = (("_idle", 1.), ("_low", 1.32), ("_mid", 1.7), ("_run", 2.15),
          ("_pull", 2.85), ("_high", 3.85), ("_top", 5.2))
CORE = 2.15


def _cycles(p, mult):
    return round(1.6 * p.idle * mult / (60 if p.two_stroke else 120))


def _rpm(p, mult):
    return _cycles(p, mult) * (60 if p.two_stroke else 120) / 1.6


# Pitch from the actual RPM after rounding to whole cycles, including low-speed diesels.
ANCHORS = {"engine_" + k: tuple((suffix, _rpm(p, m)) for suffix, m in LAYERS) for k, p in PROFILES.items()}


def _unit(x):
    return x / (np.abs(x).max() + 1e-12)


def _band(noise, f, center, width):
    return np.fft.irfft(noise * np.exp(-.5 * ((f - center) / width) ** 2), 2 * (len(f) - 1))


def _stem(p, mult, seed, core=False):
    """Make complete engine cycles. All impulses, filter tails and envelopes wrap."""
    cycles, n = _cycles(p, mult), int(1.6 * SR)
    rng = np.random.default_rng(seed)
    strength = np.tile(p.pattern, cycles).astype(float)
    count = len(strength)
    step = n / count
    jitter = (.033 if p.clatter else .017) / mult
    pos = np.rint(step * (np.arange(count) + rng.normal(0, jitter, count))).astype(int) % n
    strength *= 1 + rng.normal(0, .065 if p.clatter else .04, count)
    impulses = np.zeros(n)
    impulses[pos] = strength
    f = np.fft.rfftfreq(n, 1 / SR)
    if core:
        # Broad exhaust modes and the leading edge of each pressure pulse.
        body = p.body * (1.32 if p.clatter else 1.6)
        shape = (1 - np.exp(-(f / 27) ** 2)) / (1 + (f / (body * 1.65)) ** 2)
        shape *= 1 + 1.65 * np.exp(-.5 * ((f - body) / (.32 * body)) ** 2)
        # Sustain the first orders on a single cylinder between sparse exhaust pulses.
        if len(p.pattern) == 1:
            shape *= 1 + 1.7 * np.exp(-.5 * (f / 80) ** 2)
        delay = np.exp(-2j * np.pi * f / (body * 3.5))
        x = np.fft.irfft(np.fft.rfft(impulses) * shape * (1 - .42 * delay), n)
        # Unequal bank paths on a V8 introduce a secondary, delayed pressure front.
        if len(p.pattern) == 8:
            bank = impulses.copy()
            bank[pos[strength > .75]] = 0
            x += np.fft.irfft(np.fft.rfft(bank) * shape * (delay ** 3 - 1), n)
        return (.74 * np.tanh(1.16 * _unit(x))).astype(np.float32)

    t = np.arange(n) / SR
    spectrum = np.fft.rfft(impulses)
    # Exhaust turbulence opens on each firing. Higher orders pass through
    # stationary intake and block resonances as their frequency sweeps up.
    env = np.fft.irfft(spectrum * np.fft.rfft(np.exp(-t * (95 + 18 * mult))), n)
    noise = np.fft.rfft(rng.standard_normal(n))
    growl = _band(noise, f, p.intake, .39 * p.intake)
    x = growl * (.10 + env) + .09 * _band(noise, f, 2.3 * p.intake, .65 * p.intake) * env
    # Short valve impacts trail the main event. Noise rather than a sine avoids a ringing whistle.
    valve = np.roll(np.fft.irfft(spectrum * np.fft.rfft(np.exp(-t * 650)), n), round(.37 * step))
    x += (.075 + .09 * p.clatter) * _band(noise, f, 3400, 1100) * valve
    if p.clatter:
        # A softer pilot, sharp pressure rise, then decaying block radiation.
        # Older diesels knock harder at idle. Under load the mix brings this stem forward.
        hit = np.fft.irfft(spectrum * np.fft.rfft(np.exp(-t * 530) - np.exp(-t * 6000)), n)
        pilot = np.roll(hit, -round(.0011 * SR))
        metal = _band(noise, f, 1450 + p.intake, 630) + .36 * _band(noise, f, 3750, 940)
        x += p.clatter * (1.15 * hit + .34 * pilot) * metal
        x += .64 * p.clatter * _band(noise, f, 340 + p.intake, 245) * np.roll(env, round(.002 * SR))
        # A second, slightly irregular slap against the liner. Damped modes vary
        # between cylinders, with a much more distinct double tap at idle.
        age = np.arange(round(.009 * SR)) / SR
        modes = rng.normal(1350 + p.intake, 140, (count, 1))
        ring = (np.sin(2 * np.pi * modes * age) + .55 * np.sin(2 * np.pi * 1.67 * modes * age))
        ring *= np.exp(-age * 490) * strength[:, None]
        lag = rng.normal(.0039, .00052, count) * SR
        ix = (pos[:, None] + lag.astype(int)[:, None] + np.arange(len(age))) % n
        np.add.at(x, ix, ring * (.36 * p.clatter / mult))
    return (.78 * np.tanh(1.45 * _unit(x))).astype(np.float32)


def _driveline():
    n = 2 * SR
    f = np.fft.rfftfreq(n, 1 / SR)
    noise = np.fft.rfft(np.random.default_rng(121).standard_normal(n))
    turbo = _band(noise, f, 1560, 16) + .078 * _band(noise, f, 1900, 730)
    # Gear mesh, neighbouring sidebands from the shaft, and softer bearing noise.
    phase = 2 * np.pi * np.arange(n) / SR
    mesh = np.sin(606 * phase + .34 * np.sin(18 * phase)) + .23 * np.sin(1212 * phase)
    gearbox = .085 * mesh + _band(noise, f, 606, 27) + .26 * _band(noise, f, 920, 160)
    # Reverse idler mesh and its harmonics, modulated by shaft rotation.
    teeth = 620 * phase + .25 * np.sin(20 * phase)
    reverse = np.sin(teeth) + .49 * np.sin(2 * teeth) + .19 * np.sin(3 * teeth)
    reverse += 5 * _band(noise, f, 620, 19)
    return {"engine_turbo": _unit(turbo).astype(np.float32),
            "engine_reverse": _unit(reverse).astype(np.float32),
            "engine_gearbox": _unit(gearbox).astype(np.float32)}


def bank():
    sounds = _driveline()
    for i, (name, p) in enumerate(PROFILES.items()):
        key = "engine_" + name
        sounds[key] = _stem(p, CORE, i, True)
        for j, (suffix, mult) in enumerate(LAYERS):
            sounds[key + suffix] = _stem(p, mult, 20 + i * len(LAYERS) + j)
        # Traffic has one crank and one broad detail voice, both locked to the same RPM.
        sounds["ai_" + key] = sounds[key].copy()
        sounds["ai_" + key + "_run"] = sounds[key + "_run"].copy()
    t = np.arange(SR) / SR
    noise = np.random.default_rng(42).standard_normal(SR)
    sounds["engine_cycle"] = (.35 * np.diff(noise, prepend=noise[-1]) * np.exp(-25 * ((t * 32) % 1))).astype(np.float32)
    sounds["shift_bite"] = ((.85 * np.sin(2 * np.pi * 93 * t) + noise * .12) * np.exp(-48 * t)
                            * np.minimum(1, t * 850))[:SR // 6].astype(np.float32)
    # Dryer exhaust at compressor cut-out. Valve opens with a low pop, then
    # the bright jet dies away faster than the remaining rush through the vent.
    f = np.fft.rfftfreq(SR, 1 / SR)
    z = np.fft.rfft(noise)
    pop = _band(z, f, 260, 145) * 1.65 * np.exp(-45 * t)
    jet = _band(z, f, 4750, 1800) * np.exp(-4.3 * t)
    tail = _band(z, f, 2200, 810) * np.exp(-2.6 * t)
    sounds["dryer_purge"] = (_unit(pop + jet + tail) * np.minimum(1, t * 160)
                             * np.minimum(1, (1 - t) * 7)).astype(np.float32)
    return sounds


# long-term spectra (dB per band, 24 log-spaced bands 50 Hz..9 kHz) measured from two real damaged-engine recordings
_EDGES = np.geomspace(50, 9000, 25)
_DMG_SPEC = {
    "rough": [-18, -18, -19, 0, -4, -11, -9, -11, -16, -22, -18, -18, -22, -29, -30, -30, -32, -33, -38, -38, -44, -47, -52, -49],       # chugging, uneven firing
    "clunk": [-13, -8, -4, 0, -6, -10, -10, -12, -15, -9, -12, -13, -10, -13, -15, -17, -15, -14, -19, -18, -25, -30, -31, -35],         # heavy loose-metal clunks
}


def _damage(kind, mean_iv, sd_iv, thump, seed, dur=1.6):
    """Irregular heavy pulses (spacing mean/sd as measured on the recordings); each is noise shaped by the measured spectrum plus a low thump."""
    n = int(SR * dur)
    rng = np.random.default_rng(seed)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    db = np.interp(np.log(np.maximum(f, 1.0)), np.log(np.sqrt(_EDGES[:-1] * _EDGES[1:])), _DMG_SPEC[kind])
    h = 10 ** (db / 20.0) * (1 - np.exp(-f / 60.0))
    m = int(0.09 * SR)
    tt = np.arange(m) / SR
    x = np.zeros(n)
    t = rng.uniform(0, mean_iv)
    while t < dur:
        s = int(t * SR)
        a = rng.gamma(3.0, 1 / 3.0)
        burst = np.fft.irfft(np.fft.rfft(rng.standard_normal(m)) * np.interp(np.fft.rfftfreq(m, 1.0 / SR), f, h), m)
        pulse = (burst / (np.abs(burst).max() + 1e-9) + np.sin(2 * np.pi * thump * rng.uniform(0.9, 1.1) * tt) * 0.8) * np.exp(-tt * 40) * a
        x[(np.arange(m) + s) % n] += pulse
        t += max(0.02, rng.normal(mean_iv, sd_iv))
    return (np.tanh(x / np.abs(x).max() * 1.5) * 0.7).astype(np.float32)


def misfire_loop(seed=3, dur=1.6):
    """Rough chugging (reference: pulses about every 67 ms, +-20 %)."""
    return _damage("rough", 0.067, 0.014, 115, seed, dur)


def knock_loop(seed=5, dur=1.6):
    """Heavy loose-metal clunking (reference: pulses about every 50 ms, +-44 %)."""
    return _damage("clunk", 0.050, 0.022, 100, seed, dur)


def stall(kind="i4", dur=2.4, seed=11):
    """Slow the same crank voice down through a few missed beats."""
    p = PROFILES[kind]
    x = _stem(p, CORE, seed, True)
    t = np.arange(round(SR * dur)) / SR
    pos = np.cumsum(np.exp(-t * .95) / CORE)
    gain = np.interp(t, [0, .55, .63, .76, .9, 1.07, 1.18, 1.6, dur], [1, .75, .1, .85, .3, .92, .35, 0, 0])
    return (gain * np.interp(pos, np.arange(len(x)), x)).astype(np.float32)


def _triangle(phase):
    """Band-softened periodic triangle wave from phase in radians."""
    return (2.0 / np.pi) * np.arcsin(np.sin(phase))


def _fft_biquad_mag(freqs, fc, q, mode):
    """Smooth magnitude response for circular FFT filtering ('lp' or 'bp')."""
    f = np.maximum(freqs, 1e-3)
    w = f / max(fc, 1.0)
    if mode == "lp":
        return 1.0 / np.sqrt((1.0 - w * w) ** 2 + (w / q) ** 2)
    return (w / q) / np.sqrt((1.0 - w * w) ** 2 + (w / q) ** 2)


def ev_avas_loop(reverse=False, dur=2.0, seed=41):
    """EU AVAS (UN R138) seamless circular loop using the VW ID-style Euro Hum profile.
    All partials and LFOs complete exact integer cycles over `dur` so it wraps without a click."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed + (1 if reverse else 0))
    step = 1.0 / dur
    rev = 0.92 if reverse else 1.0

    # VW ID-style warm detuned fifth/octave Euro Hum partials
    partials = (
        (185.0, "tri", 0.34),
        (187.0, "sin", 0.24),
        (277.5, "sin", 0.22),
        (370.0, "sin", 0.14),
        (555.0, "sin", 0.09),
        (740.0, "sin", 0.045),
    )
    lfo_rate = round(0.5 / step) * step          # 0.5 Hz -> exact 1 cycle per 2 s
    lfo_phase_mod = -(2.2 / lfo_rate) * np.cos(2.0 * np.pi * lfo_rate * t)

    x = np.zeros(n, dtype=np.float64)
    for i, (freq, shape, gain) in enumerate(partials):
        f = round((freq * rev) / step) * step
        ph = 2.0 * np.pi * f * t + (lfo_phase_mod if i > 0 else 0.0)
        x += (_triangle(ph) if shape == "tri" else np.sin(ph)) * gain

    if reverse:
        f_rev = round(640.0 / step) * step
        rev_lfo = round(1.5 / step) * step
        x += np.sin(2.0 * np.pi * f_rev * t) * (0.5 + 0.45 * np.sin(2.0 * np.pi * rev_lfo * t)) * 0.14

    # Bandpass-filtered pink noise bed (680 Hz, Q=2.0), circular in frequency domain
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    pink = np.fft.rfft(rng.standard_normal(n)) / np.sqrt(np.maximum(freqs, 20.0))
    pink[0] = 0.0
    bp = _fft_biquad_mag(freqs, 680.0, 2.0, "bp")
    nz = np.fft.irfft(pink * bp, n)
    nz = nz / (np.abs(nz).max() + 1e-9) * 0.09
    x = x + nz

    # Lowpass tone filter at 2600 Hz (circular)
    lp = _fft_biquad_mag(freqs, 2600.0, 0.7, "lp")
    y = np.fft.irfft(np.fft.rfft(x) * lp, n)
    return (y / (np.abs(y).max() + 1e-9) * 0.55).astype(np.float32)


def ev_motor_loop(dur=2.0, seed=43):
    """Helical reduction gear and inverter at a 60 km/h reference."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    step = 1.0 / dur
    freqs = np.fft.rfftfreq(n, 1.0 / SR)

    # Single-speed helical reduction gear / stator whir (reference 60 km/h: ~370 Hz)
    f_stator = round(370.0 / step) * step
    f_stator2 = round(741.0 / step) * step
    whir = _triangle(2.0 * np.pi * f_stator * t) * 0.24 + np.sin(2.0 * np.pi * f_stator2 * t) * 0.14
    whir = np.fft.irfft(np.fft.rfft(whir) * _fft_biquad_mag(freqs, 540.0, 1.6, "bp"), n)

    # Permanent-magnet motor / inverter whine (reference 60 km/h: ~1840 Hz + 2760 Hz)
    f_inv = round(1840.0 / step) * step
    f_inv2 = round(2760.0 / step) * step
    inv = np.sin(2.0 * np.pi * f_inv * t) * 0.11 + _triangle(2.0 * np.pi * f_inv2 * t) * 0.045
    inv = np.fft.irfft(np.fft.rfft(inv) * _fft_biquad_mag(freqs, 3000.0, 0.8, "lp"), n)

    # Bearings and gear contact broaden the narrow motor lines. Keep air/road noise separate.
    noise = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
    mesh = _band(noise, freqs, 430, 175) + .24 * _band(noise, freqs, 1100, 360)
    y = .62 * whir + .21 * inv + .68 * mesh
    return (y / (np.abs(y).max() + 1e-9) * 0.50).astype(np.float32)


def ev_mix(kmh, reversing=False, is_car=True):
    """Return (avas_vol, avas_pitch, motor_vol, motor_pitch) for an electric vehicle at `kmh`.
    Cars use EU AVAS (0-20 km/h with +30% low-speed fade-in, fading out by 30 km/h) handing off
    to the electric motor after 30 km/h; electric bikes/scooters use the motor layer only."""
    if not is_car:
        if kmh <= 0.5:
            return 0.0, 1.0, 0.0, 0.55
        u = min(1.0, kmh / 40.0)
        return 0.0, 1.0, 0.25 + 0.75 * u, 0.55 + 1.15 * u

    if reversing:
        clamped = min(kmh, 20.0)
        avas_vol = min(1.0, (0.55 + 0.35 * (clamped / 20.0)) * 1.30)
        avas_pitch = 1.025 ** clamped
        motor_vol = min(0.20, (clamped / 20.0) * 0.20)
        motor_pitch = 0.45 + 0.011 * clamped
        return avas_vol, avas_pitch, motor_vol, motor_pitch

    # Forward Drive (D): AVAS 0-20 km/h (+30% low-speed fade-in), fade-out 20-30 km/h
    if kmh <= 0.2:
        avas_vol = 0.14 * 1.30
    elif kmh <= 20.0:
        avas_vol = min(1.0, (0.32 + 0.68 * (kmh / 20.0)) * 1.30)
    elif kmh < 30.0:
        avas_vol = 1.0 - (kmh - 20.0) / 10.0
    else:
        avas_vol = 0.0
    avas_pitch = 1.025 ** min(kmh, 30.0)

    # Electric motor fades in gently 18-30 km/h and overpowers AVAS after 30 km/h
    if kmh <= 18.0:
        motor_vol = 0.0
    elif kmh < 30.0:
        t = (kmh - 18.0) / 12.0
        motor_vol = t * t * 0.42
    else:
        t = min(1.0, (kmh - 30.0) / 70.0)
        motor_vol = 0.42 + 0.58 * (t ** 0.78)
    motor_pitch = min(2.4, 0.30 + 0.0117 * kmh)
    return avas_vol, avas_pitch, motor_vol, motor_pitch
