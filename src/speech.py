"""Procedural Macedonian-ish speech: a small formant synthesiser driven by the Latin-script text the game shows.

Text -> phoneme list (letters / digraphs map one-to-one in Macedonian) -> per-sample formant, voicing and noise
tracks -> harmonic source shaped by three formant resonances plus band-shaped noise for fricatives and bursts.
It is deliberately robotic; it only needs to be recognisably 'someone saying this'.  numpy only.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # embedded Python (._pth) does not add the script folder
from texts import TXT  # noqa: E402
import hashlib
import queue
import threading

import numpy as np

SR = 22050

# phoneme -> kind, formants (F1,F2,F3), duration (s), voiced amp, noise amp, noise band weights (lo, mid, hi)
_V = {"a": (800, 1250, 2600), "e": (520, 1800, 2500), "i": (300, 2250, 3000), "o": (520, 900, 2500), "u": (330, 850, 2300)}
PH = {}
for _k, _f in _V.items():
    PH[_k] = (_f, 0.115, 1.0, 0.0, (0, 0, 0))
PH.update({
    "j": ((290, 2200, 3000), 0.06, 0.7, 0.0, (0, 0, 0)),
    "l": ((380, 1100, 2700), 0.07, 0.65, 0.0, (0, 0, 0)),
    "r": ((450, 1300, 2400), 0.07, 0.6, 0.0, (0, 0, 0)),
    "m": ((260, 1100, 2200), 0.08, 0.5, 0.0, (0, 0, 0)),
    "n": ((260, 1500, 2500), 0.075, 0.5, 0.0, (0, 0, 0)),
    "v": ((300, 1100, 2300), 0.065, 0.35, 0.22, (0, 1, 2)),
    "z": ((260, 1800, 2600), 0.08, 0.3, 0.45, (0, 1, 3)),
    "zh": ((260, 1700, 2500), 0.09, 0.3, 0.5, (1, 3, 1)),
    "s": ((300, 1800, 2600), 0.1, 0.0, 0.8, (0, 1, 4)),
    "sh": ((300, 1800, 2600), 0.11, 0.0, 0.8, (1, 4, 1)),
    "f": ((300, 1800, 2600), 0.09, 0.0, 0.35, (1, 2, 2)),
    "h": ((500, 1500, 2500), 0.08, 0.0, 0.3, (3, 2, 1)),
    "b": ((250, 1000, 2200), 0.05, 0.35, 0.2, (1, 1, 0)),
    "d": ((250, 1700, 2600), 0.05, 0.35, 0.25, (0, 2, 2)),
    "g": ((250, 1300, 2200), 0.055, 0.35, 0.25, (1, 2, 0)),
    "p": ((250, 1000, 2200), 0.06, 0.0, 0.55, (1, 1, 0)),
    "t": ((250, 1700, 2600), 0.06, 0.0, 0.6, (0, 2, 3)),
    "k": ((250, 1300, 2200), 0.065, 0.0, 0.6, (1, 3, 1)),
    "c": ((250, 1700, 2600), 0.09, 0.0, 0.6, (0, 2, 4)),       # ts
    "ch": ((250, 1700, 2600), 0.1, 0.0, 0.65, (1, 4, 2)),
    "dz": ((250, 1700, 2600), 0.08, 0.25, 0.5, (0, 2, 3)),
    "dj": ((250, 2000, 2800), 0.08, 0.3, 0.4, (0, 2, 2)),
})
_DIGRAPH = {"sh": "sh", "ch": "ch", "zh": "zh", "dz": "dz", "dj": "dj", "gj": "dj", "kj": "ch"}
_PAUSE = {",": 0.14, ".": 0.26, "!": 0.3, "?": 0.3, "-": 0.1, ":": 0.14, ";": 0.14, " ": 0.04}
_FOLD = str.maketrans({"é": "e", "è": "e", "á": "a", "à": "a", "ć": "ch", "č": "ch", "š": "sh", "ž": "zh", TXT("speech.0001"): "dj", TXT("speech.0002"): "ch"})


# Cyrillic (the game's own script) -> the Latin spelling the formant synthesiser works with
_C2L = {TXT("speech.0003"): "a", TXT("speech.0004"): "b", TXT("speech.0005"): "v", TXT("speech.0006"): "g", TXT("speech.0007"): "d", TXT("speech.0008"): "dj", TXT("speech.0009"): "e", TXT("speech.0010"): "e", TXT("speech.0011"): "zh", TXT("speech.0012"): "z", TXT("speech.0013"): "dz", TXT("speech.0014"): "i", TXT("speech.0015"): "i",
        TXT("speech.0016"): "j", TXT("speech.0017"): "k", TXT("speech.0018"): "l", TXT("speech.0019"): "lj", TXT("speech.0020"): "m", TXT("speech.0021"): "n", TXT("speech.0022"): "nj", TXT("speech.0023"): "o", TXT("speech.0024"): "p", TXT("speech.0025"): "r", TXT("speech.0026"): "s", TXT("speech.0027"): "t", TXT("speech.0028"): "kj",
        TXT("speech.0029"): "u", TXT("speech.0030"): "f", TXT("speech.0031"): "h", TXT("speech.0032"): "c", TXT("speech.0033"): "ch", TXT("speech.0034"): "dj", TXT("speech.0035"): "sh"}


def cyr_to_latin(text):
    return "".join(_C2L.get(ch, ch) for ch in text.lower())


def _parse(text):
    """-> list of (phoneme | None, extra) with None meaning a pause of `extra` seconds; also word starts and the final mark."""
    s = cyr_to_latin(text).translate(_FOLD)
    out = []
    i = 0
    word_start = True
    while i < len(s):
        c = s[i]
        two = s[i:i + 2]
        if two in _DIGRAPH and not (two == "dz" and False):
            out.append((_DIGRAPH[two], word_start))
            word_start = False
            i += 2
        elif c in PH:
            out.append((c, word_start))
            word_start = False
            i += 1
        elif c in ("q", "x", "w", "y"):
            out.append(({"q": "k", "x": "k", "w": "v", "y": "i"}[c], word_start))
            word_start = False
            i += 1
        elif c in _PAUSE:
            out.append((None, _PAUSE[c]))
            word_start = True
            i += 1
        else:
            i += 1
    return out


def input_warnings(text):
    """Return structural warnings for text sent to the game's speech synthesiser."""
    spoken = cyr_to_latin(text).translate(_FOLD).lower()
    unsupported = sorted({ch for ch in spoken if ch.isalpha() and ch not in PH and ch not in "qxwy"})
    warnings = []
    if unsupported:
        warnings.append("The speech path may skip or misread these letters: " + ", ".join(unsupported) + ".")
    if any(ch.isdigit() for ch in spoken):
        warnings.append("The speech path does not expand digits into spoken Macedonian number words.")
    return warnings


def _smooth(a, n):
    k = np.ones(n, np.float32) / n
    return np.convolve(np.pad(a, (n, n), mode="edge"), k, mode="same")[n:-n]


def _band_noise(n, rng):
    spec = np.fft.rfft(rng.standard_normal(n).astype(np.float32))
    fr = np.fft.rfftfreq(n, 1.0 / SR)
    bands = []
    for lo, hi in ((600, 2200), (2200, 5200), (5200, 10000)):
        m = ((fr >= lo) & (fr <= hi)).astype(np.float32)
        bands.append(np.fft.irfft(spec * m, n).astype(np.float32))
    return bands


def synth(text, f0=125.0, speed=1.0, formant=1.0):
    """-> int16 numpy array of mono speech at SR."""
    seq = _parse(text)
    if not seq:
        return np.zeros(SR // 10, np.int16)
    rng = np.random.default_rng(abs(hash(text)) % (2 ** 32))
    segs = []        # (dur, F, av, an, bands, stress, plosive_gap)
    for ph, extra in seq:
        if ph is None:
            segs.append((extra, (500, 1500, 2500), 0.0, 0.0, (0, 0, 0), False, 0.0))
            continue
        F, d, av, an, bw = PH[ph]
        gap = 0.035 if ph in "pbtdkgc" or ph in ("ch", "dz", "dj") else 0.0
        segs.append((d / speed, F, av, an, bw, bool(extra) and ph in _V, gap / speed))
    q = text.strip()[-1:] if text.strip() else "."
    # --- lay the segments out in time
    tot = sum(s[0] + s[6] for s in segs)
    n = int(tot * SR) + int(0.05 * SR)
    F = np.zeros((3, n), np.float32)
    av = np.zeros(n, np.float32)
    an = np.zeros(n, np.float32)
    bw = np.zeros((3, n), np.float32)
    stress = np.zeros(n, np.float32)
    pos = 0
    last = (500, 1500, 2500)
    for d, f, v, nz, b, st, gap in segs:
        pos += int(gap * SR)
        m = int(d * SR)
        sl = slice(pos, pos + m)
        for k in range(3):
            F[k, sl] = f[k]
        av[sl] = v
        an[sl] = nz
        for k in range(3):
            bw[k, sl] = b[k] / (sum(b) or 1)
        if st:
            stress[sl] = 1.0
        if v > 0.0 and v < 1.0 and an[sl].mean() > 0:
            pass
        last = f
        pos += m
    # coarticulation: smooth every track over ~30 ms
    w = int(0.03 * SR)
    for k in range(3):
        F[k] = _smooth(F[k], w)
        bw[k] = _smooth(bw[k], w)
    av = _smooth(av, int(0.02 * SR))
    an = _smooth(an, int(0.008 * SR))
    stress = _smooth(stress, int(0.04 * SR))
    F *= formant
    # --- pitch contour: declination, stress accent, question rise
    t = np.linspace(0, 1, n, dtype=np.float32)
    f0t = f0 * (1.08 - 0.2 * t) * (1 + 0.1 * stress)
    if q == "?":
        f0t *= 1 + 0.35 * np.clip((t - 0.7) / 0.3, 0, 1)
    elif q == "!":
        f0t *= 1 + 0.12 * np.sin(np.pi * np.clip(t * 1.4, 0, 1))
    f0t *= 1 + 0.012 * np.sin(2 * np.pi * 5.0 * np.arange(n) / SR)          # vibrato = less buzzy
    phase = np.cumsum(2 * np.pi * f0t / SR).astype(np.float32)
    # --- voiced source: harmonics weighted by three formant gaussians
    voiced = np.zeros(n, np.float32)
    K = int(min(5200.0, SR / 2 - 200) / (f0 * 0.9))
    BW = (80.0, 110.0, 170.0)
    G = (1.0, 0.7, 0.35)
    for k in range(1, K + 1):
        fr = k * f0t
        a = np.zeros(n, np.float32)
        for i in range(3):
            a += G[i] * np.exp(-0.5 * ((fr - F[i]) / BW[i]) ** 2)
        a += 0.05 * np.exp(-fr / 900.0)                                            # glottal tilt floor
        voiced += a * np.sin(k * phase) / (k ** 0.35)
    voiced *= av
    nb = _band_noise(n, rng)
    noise = (nb[0] * bw[0] + nb[1] * bw[1] + nb[2] * bw[2]) * an * 1.4
    sig = voiced * 0.22 + noise
    # fade in/out and normalise
    fade = np.minimum(1.0, np.minimum(np.arange(n), n - np.arange(n)) / (0.01 * SR)).astype(np.float32)
    sig *= fade
    pk = float(np.max(np.abs(sig))) or 1.0
    return (sig / pk * 0.85 * 32767).astype(np.int16)


# --- who speaks: gender, age and temper decide pitch / tempo / loudness / roughness (names are the ones the game shows)
_FEMALE = (TXT("speech.0036"), TXT("speech.0037"), TXT("speech.0038"), TXT("speech.0039"), TXT("speech.0040"), TXT("speech.0041"), TXT("speech.0042"), TXT("speech.0043"), TXT("speech.0044"), TXT("speech.0045"), TXT("speech.0046"), TXT("speech.0047"),
           TXT("speech.0048"), TXT("speech.0049"), TXT("speech.0050"), TXT("speech.0051"), TXT("speech.0052"), "baba", "majka", "devojka", "nevesta", "maca", "tetkica")
_CHILD = (TXT("speech.0053"), TXT("speech.0054"), TXT("speech.0055"), "dete", "mali")
_ROUGH = (TXT("speech.0056"), TXT("speech.0057"), TXT("speech.0058"), TXT("speech.0059"), TXT("speech.0060"), TXT("speech.0061"), TXT("speech.0062"), TXT("speech.0063"), TXT("speech.0064"), TXT("speech.0065"), TXT("speech.0066"), TXT("speech.0067"),
          TXT("speech.0068"), TXT("speech.0069"), TXT("speech.0070"), TXT("speech.0071"), TXT("speech.0072"), TXT("speech.0073"), TXT("speech.0074"), TXT("speech.0075"), TXT("speech.0076"), TXT("speech.0077"), TXT("speech.0078"), TXT("speech.0079"), TXT("speech.0080"), TXT("speech.0081"), TXT("speech.0082"), TXT("speech.0083"))
_SOFT = (TXT("speech.0084"), TXT("speech.0085"), TXT("speech.0086"), TXT("speech.0087"), TXT("speech.0088"), TXT("speech.0089"), TXT("speech.0090"), TXT("speech.0091"), TXT("speech.0092"), TXT("speech.0093"), TXT("speech.0094"), TXT("speech.0095"),
         TXT("speech.0096"), TXT("speech.0097"), TXT("speech.0098"), TXT("speech.0099"), TXT("speech.0100"), TXT("speech.0101"))
_OLD = (TXT("speech.0102"), TXT("speech.0103"), TXT("speech.0104"), TXT("speech.0105"), TXT("speech.0106"), TXT("speech.0107"), TXT("speech.0108"), "baba", "dedo")


# voice gender/age of every pedestrian kind and hero, taken from how its 3D model is styled (gl3d: skirt, long hair, bun,
# headscarf, child scale), so the voice matches what you see.  'f' female, 'm' male, 'c' child; True = old.
PED_VOICE = {"Chichko": ("m", True), "Baba": ("f", True), "Biznismen": ("m", False), "Student": ("m", False), "Navivach": ("m", False),
             "Dete": ("c", False), "Rabotnik": ("m", False), "Devojka": ("f", False), "Buregdzija": ("m", False), "Ti": ("m", False),
             "Pandur": ("m", False), "Parkingar": ("m", False), "Pop": ("m", False), "Hipster": ("m", False), "Influenser": ("m", False),
             "Telefonash": ("m", False), "Penzioner": ("m", True), "Kafana Chicko": ("m", True), "Turist": ("m", False),
             "Gastarbajter": ("m", False), "Majka so Kolichka": ("f", False), "Partiski Aktivist": ("m", False), "Advokat": ("m", False),
             "Teretana Brat": ("m", False), "Kiosk Chika": ("m", False), "Ribar": ("m", False), "Golabar": ("m", True), "Komunalec": ("m", False),
             "Nevesta": ("f", False), "Dostavuvach": ("m", False), "Velosipedist": ("m", False), "Dedo na Kolo": ("m", True),
             "Moped Tomos": ("m", False), "Glovo Skuter": ("m", False), "Trotinet Dete": ("c", False), "E-Trotinet Hipster": ("m", False),
             "Skejter": ("m", False), "Rolerash": ("m", False), "Kocija": ("m", False), "Jogger": ("m", False), "Vojnik": ("m", False), "Paramedik": ("m", False), "Patar": ("m", False)}
from street_cast import ROLES
PED_VOICE.update({key: ("f", role.routine == "elder") for key, role in ROLES.items()})
PED_VOICE["Obezbeduvanje"] = ("m", False)
HERO_VOICE = {"kumplung": ("m", False), "maca": ("f", False), "mile": ("m", False), "stojan": ("m", False), "influenser": ("m", False),
              "influenserka": ("f", False), "tetkica": ("f", False), "baba": ("f", True), "dedo": ("m", True), "pandur": ("m", False),
              "doktor": ("m", False), "mali": ("c", False), "radnik": ("m", False), "burek": ("m", False), "boza": ("m", False),
              "fitka": ("f", False), "bilder": ("m", False), "shmizla": ("f", False), "palavko": ("c", False), "srednoskolec": ("m", False),
              "vojnik": ("m", False), "navivac": ("m", False), "administratorka": ("f", False), "nastavnica": ("f", False)}


def voice_kind(who):
    """-> (gender, old, hero id or None) from the model styling tables, or None for speakers that are in neither."""
    base = (who or "").split("#")[0]
    try:
        import hero_names
        for hid, full in hero_names.NAMES.items():
            if full == base and hid in HERO_VOICE:
                return HERO_VOICE[hid] + (hid,)
        import vehicles
        if base in vehicles.PED_NAMES:
            return PED_VOICE.get(vehicles.PED_IDS[vehicles.PED_NAMES.index(base)], ("m", False)) + (None,)
    except Exception:  # noqa: BLE001
        pass
    return None


def profile(who):
    """-> dict: gender 'f'/'m'/'c', k pitch factor of the (female) Suze voice, rate delta, vol, rough 0..1, soft 0..1, vib."""
    w = (who or "").lower()
    h = int(hashlib.md5(w.encode("utf-8")).hexdigest()[:8], 16)
    j = ((h % 1000) / 1000.0 - 0.5) * 0.1                          # every speaker a little different
    child = any(k in w for k in _CHILD)
    female = not child and any(k in w for k in _FEMALE)
    old = any(k in w for k in _OLD)
    rough = any(k in w for k in _ROUGH) and not female
    soft = any(k in w for k in _SOFT) and not rough
    if child:
        p = dict(g="c", k=1.28 + j, rate=2, vol=0.95, rough=0.0, soft=0.0)
    elif female:
        p = dict(g="f", k=1.0 + j * 0.6, rate=0, vol=0.9, rough=0.0, soft=0.0)
        if TXT("speech.0109") in w or "baba" in w or TXT("speech.0110") in w:
            p["k"] -= 0.06
    else:
        p = dict(g="m", k=0.8 + j * 0.7, rate=0, vol=0.95, rough=0.0, soft=0.0)
    if rough:
        p.update(k=p["k"] * 0.93, rate=p["rate"] - 1, vol=1.0, rough=0.6 if not child else 0.0)
    if soft:
        p.update(k=p["k"] * 1.04, rate=p["rate"] - 1, vol=0.85, soft=0.7)
    if old:
        p.update(rate=p["rate"] - 2, vib=1.0)
    vk = voice_kind(who)
    if vk is not None and vk[0] != p["g"]:          # the model's styling wins over the name keywords
        p.update(g=vk[0], k={"m": 0.8, "f": 1.0, "c": 1.28}[vk[0]] + j * 0.6)
    if vk is not None:
        p["vib"] = 1.0 if vk[1] else 0.0
        if vk[0] == "f":
            p["rough"] = 0.0
    p.setdefault("vib", 0.0)
    p["k"] = max(0.68, min(1.5, p["k"]))
    return p


def voice_for(who):
    """Formant-voice fallback: (f0, speed, formant scale) from the same profile."""
    p = profile(who)
    f0 = {"m": 118.0, "f": 205.0, "c": 290.0}[p["g"]] * (p["k"] / {"m": 0.8, "f": 1.0, "c": 1.28}[p["g"]])
    speed = 1.2 + 0.05 * p["rate"]
    form = {"m": 0.92, "f": 1.08, "c": 1.2}[p["g"]]
    return float(f0), speed, form


# ----------------------------------------------------------------------------------- Suze (RHVoice) voice
_MK_DI = (("dzh", TXT("speech.0111")), ("dz", TXT("speech.0112")), ("lj", TXT("speech.0113")), ("nj", TXT("speech.0114")), ("gj", TXT("speech.0115")), ("kj", TXT("speech.0116")), ("sh", TXT("speech.0117")), ("ch", TXT("speech.0118")), ("zh", TXT("speech.0119")), ("dj", TXT("speech.0120")))
_MK_1 = {"a": TXT("speech.0121"), "b": TXT("speech.0122"), "c": TXT("speech.0123"), "d": TXT("speech.0124"), "e": TXT("speech.0125"), "f": TXT("speech.0126"), "g": TXT("speech.0127"), "h": TXT("speech.0128"), "i": TXT("speech.0129"), "j": TXT("speech.0130"), "k": TXT("speech.0131"), "l": TXT("speech.0132"),
         "m": TXT("speech.0133"), "n": TXT("speech.0134"), "o": TXT("speech.0135"), "p": TXT("speech.0136"), "r": TXT("speech.0137"), "s": TXT("speech.0138"), "t": TXT("speech.0139"), "u": TXT("speech.0140"), "v": TXT("speech.0141"), "z": TXT("speech.0142"), "q": TXT("speech.0143"), "w": TXT("speech.0144"),
         "x": TXT("speech.0145"), "y": TXT("speech.0146")}


def latin_to_mk(text):
    """Latin-script Macedonian (as the game writes it) -> Cyrillic, which the neural model expects."""
    if any(TXT("speech.0147") <= ch <= TXT("speech.0148") for ch in text):          # already Cyrillic: keep letters and pauses
        return "".join(ch for ch in text.lower() if (TXT("speech.0149") <= ch <= TXT("speech.0150")) or ch in " ,.!?-:;").strip()
    s = text.lower().translate(_FOLD)
    out, i = [], 0
    while i < len(s):
        for dg, cy in _MK_DI:
            if s.startswith(dg, i):
                out.append(cy)
                i += len(dg)
                break
        else:
            c = s[i]
            out.append(_MK_1.get(c, c if c in " ,.!?-:;" else ""))
            i += 1
    return "".join(out).strip()


class SuzeVoice:
    """Suze - the Macedonian RHVoice voice (FEEIT UKIM / UNICEF, CC BY-NC-ND 4.0), used through Windows speech (SAPI).
    setup.ps1 installs the RHVoice engine + Suze; the game only talks to SAPI (comtypes). All COM calls happen on the
    speech worker thread. If Suze is missing the built-in formant voice speaks instead."""

    NAME = "Suze"

    def __init__(self):
        self.state = "idle"            # idle | ready | missing | error
        self.note = ""
        self._v = self._cc = None

    def load(self):
        """Call on the thread that will synthesise (COM is per thread)."""
        if self.state in ("ready", "missing", "error"):
            return
        try:
            import comtypes
            import comtypes.client as cc
            comtypes.CoInitialize()
            v = cc.CreateObject("SAPI.SpVoice")
            toks = v.GetVoices()
            tok = next((toks.Item(i) for i in range(toks.Count) if self.NAME.lower() in toks.Item(i).GetDescription().lower()), None)
            if tok is None:
                self.state, self.note = "missing", TXT("speech.0151")
                return
            v.Voice = tok
            fmt = cc.CreateObject("SAPI.SpAudioFormat")
            fmt.Type = 22
            self._v, self._cc, self._fmt = v, cc, fmt
            self.state, self.note = "ready", ""
            # Warm RHVoice immediately in background so the first player shout does not pay the ~4 s cold init.
            try:
                self.synth_raw("а", 1.3)
            except Exception:
                pass
        except Exception as e:  # noqa: BLE001 - not Windows / no SAPI: formant voice
            self.state, self.note = "error", (TXT("speech.0153") + f'{str(e)[:80]}')

    def synth_raw(self, text, speed=1.0):
        """Plain Suze at the given speed -> float32 array at 22050 Hz (input of the voice colour stage) or None."""
        if self.state != "ready" or not text.strip():
            return None
        self._v.Rate = max(-10, min(10, int(round((speed - 1.0) * 10))))
        ms = self._cc.CreateObject("SAPI.SpMemoryStream")
        ms.Format = self._fmt
        self._v.AudioOutputStream = ms
        self._v.Speak(text.strip(), 0)
        wav = np.frombuffer(bytes(ms.GetData()), dtype=np.int16).astype(np.float32) / 32768.0
        return wav if wav.size >= 100 else None

    def synth(self, text, who="", speed=1.0):
        """-> (int16 array, sample rate) or None.  Suze is a female voice: males are pitched down, children up, and
        rough / soft / old speakers get rate, loudness, grit or a tremble from `profile`."""
        if self.state != "ready":
            return None
        p = profile(who)
        self._v.Rate = max(-10, min(10, int(round((speed - 1.0) * 10)) + p["rate"] + int(round((1.0 - p["k"]) * 10))))
        text = text.strip()
        if not text:
            return None
        ms = self._cc.CreateObject("SAPI.SpMemoryStream")
        ms.Format = self._fmt
        self._v.AudioOutputStream = ms
        self._v.Speak(text, 0)
        wav = np.frombuffer(bytes(ms.GetData()), dtype=np.int16).astype(np.float32)
        if wav.size < 100:
            return None
        return shape(wav, p), 22050


def shape(wav, p):
    """Pitch (resampling), grit, softness, tremble and loudness of one clip according to the speaker profile."""
    k = p["k"]
    if abs(k - 1.0) > 0.02:
        n = int(len(wav) / k)
        wav = np.interp(np.linspace(0, len(wav) - 1, n), np.arange(len(wav)), wav)
    wav = wav / (float(np.max(np.abs(wav))) or 1.0)
    if p["rough"] > 0:                                    # grit: drive into a soft clip + a little breath noise
        wav = np.tanh(wav * (1.0 + 2.2 * p["rough"])) / np.tanh(1.0 + 2.2 * p["rough"])
        wav = wav + np.random.default_rng(7).normal(0, 0.03 * p["rough"], len(wav))
    if p["soft"] > 0:                                     # softer: dull the top end
        a = 0.35 * p["soft"]
        wav = np.convolve(wav, [a, 1 - 2 * a, a], mode="same")
    if p.get("vib"):                                      # old voices wobble
        tt = np.arange(len(wav)) / 22050.0
        wav = wav * (1.0 + 0.12 * np.sin(2 * np.pi * 5.5 * tt))
    wav = wav / (float(np.max(np.abs(wav))) or 1.0)
    return (wav * p["vol"] * 32767).astype(np.int16)


_VL = []


def _voicelab():
    """The voice colour module, or None when pyworld/scipy are not installed (then plain Suze speaks)."""
    if not _VL:
        try:
            import voicelab
            _VL.append(voicelab)
        except Exception:  # noqa: BLE001
            _VL.append(None)
    return _VL[0]


def _colour_full_job(x, who, prof):
    """Single-IPC fused WORLD analyse + transform for background NPC speech (avoids pickling 3 MB sp/ap matrices)."""
    vl = _voicelab()
    if vl is None:
        return None
    y = vl.transform(x, vl.params_for(who, prof), 22050)
    return (y * prof["vol"] * 32767).astype(np.int16)


def _synth_job(text, f0, sp, fm):
    return synth(text, f0, sp, fm)


_CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "cache", "speech")
_CACHE_MAX = 400


def _disk_path(text, who, eff, speed, clear):
    import hashlib
    h = hashlib.sha1(f"v2|{eff}|{int(clear)}|{speed:.2f}|{who}|{text}".encode("utf-8")).hexdigest()[:20]
    return os.path.join(_CACHE_DIR, h + ".pcm")


def _disk_get(text, who, eff, speed, clear):
    p = _disk_path(text, who, eff, speed, clear)
    try:
        raw = open(p, "rb").read()
        if len(raw) < 8:
            return None
        sr = int.from_bytes(raw[:4], "little")
        pcm = np.frombuffer(raw[4:], dtype=np.int16).copy()
        return (pcm, sr) if pcm.size >= 100 else None
    except OSError:
        return None


def _disk_put(text, who, eff, speed, clear, pcm, sr):
    try:
        os.makedirs(_CACHE_DIR, exist_ok=True)
        p = _disk_path(text, who, eff, speed, clear)
        tmp = p + ".tmp"
        with open(tmp, "wb") as f:
            f.write(int(sr).to_bytes(4, "little"))
            f.write(np.ascontiguousarray(pcm, np.int16).tobytes())
        os.replace(tmp, p)
        # Cheap opportunistic trim when cache grows past _CACHE_MAX
        if hash(p) & 31 == 0:
            entries = [os.path.join(_CACHE_DIR, n) for n in os.listdir(_CACHE_DIR) if n.endswith(".pcm")]
            if len(entries) > _CACHE_MAX:
                entries.sort(key=os.path.getmtime)
                for old in entries[:-_CACHE_MAX]:
                    try:
                        os.remove(old)
                    except OSError:
                        pass
    except OSError:
        pass


class SpeechWorker:
    """Synthesises on a background thread; the main thread polls for finished clips -> (key, pcm int16, sample rate)."""

    def __init__(self):
        self.q = queue.Queue(maxsize=6)
        self._pre_q = queue.Queue(maxsize=4)
        self.done = queue.Queue()
        self.cache = {}
        self.dead = False
        self.speed = 1.3               # talking speed (menu); Suze via SAPI rate, the formant voice directly
        self.colour = True             # per-speaker voice colour (voicelab, WORLD vocoder) on top of Suze
        self._an = {}                  # text -> WORLD analysis of the plain Suze clip (shared by all speakers of that line)
        self.engine = 1                # 0 formant, 1 Suze (falls back to the formant voice when Suze is missing)
        self.neural = SuzeVoice()
        self.go = threading.Event()    # set when the game is up: the voice engine's imports would only slow the loading down
        self.th = threading.Thread(target=self._run, name="speech-worker", daemon=True)
        self.th.start()

    def _eff(self, clear=False):
        eff = 1 if (self.engine == 1 and self.neural.state in ("ready", "idle")) else 0
        if eff and not clear and self.colour and (not _VL or _VL[0] is not None):
            eff = 2
        return eff

    def set_engine(self, e):
        self.engine = e

    def set_colour(self, on):
        if bool(on) != self.colour:
            self.colour = bool(on)
            self.cache.clear()

    def set_speed(self, mult):
        if abs(mult - getattr(self, "speed", 1.0)) > 1e-3:
            self.speed = mult
            self.cache.clear()

    def status(self):
        return self.neural.note if self.engine == 1 else ""

    def request(self, key, text, who, clear=False, prio=False):
        eff = self._eff(clear)
        self.go.set()
        ck = (key, eff, bool(clear))
        hit = self.cache.get(ck)
        if hit is None:
            hit = _disk_get(text, who, eff, self.speed, bool(clear))
            if hit is not None:
                self.cache[ck] = hit
        if hit is not None:
            pcm, sr = hit
            self.done.put((key, pcm, sr))
            return
        try:
            self.q.put_nowait((key, text, who, eff, bool(clear), bool(prio)))
        except queue.Full:
            pass

    def prefetch(self, text, who, clear=False):
        """Pre-synthesise a likely upcoming shout (e.g. next H-key hero line) silently when the worker is idle."""
        if not text:
            return
        eff = self._eff(clear)
        key = (text, who or "")
        ck = (key, eff, bool(clear))
        if ck in self.cache:
            return
        hit = _disk_get(text, who or "", eff, self.speed, bool(clear))
        if hit is not None:
            self.cache[ck] = hit
            return
        self.go.set()
        try:
            self._pre_q.put_nowait((key, text, who or "", eff, bool(clear)))
        except queue.Full:
            pass

    def flush(self):
        """Drop lines still waiting to be synthesised (a priority line replaces them: no backlog of stale speech)."""
        try:
            while True:
                self.q.get_nowait()
        except queue.Empty:
            pass

    def _synth_one(self, text, who, eff, clear, prio):
        eff = (2 if eff == 2 and not clear else 1) if eff and self.neural.state == "ready" else 0
        hit = _disk_get(text, who, eff, self.speed, clear)
        if hit is not None:
            return hit, eff
        res = None
        if clear and eff:
            wav = self.neural.synth_raw(text, self.speed)
            if wav is not None:
                pk = float(np.max(np.abs(wav))) or 1.0
                res = ((wav / pk * 0.95 * 32767).astype(np.int16), 22050)
        else:
            res = self._coloured(text, who, prio=prio) if eff == 2 else None
            if res is None and eff:
                res = self.neural.synth(text, who, self.speed)
        if res is None:
            f0_, sp_, fm_ = (155.0, 1.05 * self.speed, 1.0) if clear else (*voice_for(who)[:1], voice_for(who)[1] * self.speed, voice_for(who)[2])
            if not prio:
                try:
                    import modelpool
                    if modelpool._EX is not None:
                        pcm = modelpool.call(_synth_job, text, f0_, sp_, fm_)
                    else:
                        pcm = synth(text, f0_, sp_, fm_)
                except Exception:
                    pcm = synth(text, f0_, sp_, fm_)
            else:
                pcm = synth(text, f0_, sp_, fm_)
            res = (pcm, SR)
        if res is not None:
            _disk_put(text, who, eff, self.speed, clear, res[0], res[1])
        return res, eff

    def _run(self):
        self.go.wait()
        self.neural.load()                          # COM objects live on this thread
        if self.colour:
            _voicelab()                             # import pyworld here, not on the game thread at the first line
        while not self.dead:
            is_pre = False
            try:
                key, text, who, eff, clear, prio = self.q.get(timeout=0.08)
            except queue.Empty:
                try:
                    key, text, who, eff, clear = self._pre_q.get_nowait()
                    prio, is_pre = False, True
                except queue.Empty:
                    continue
            try:
                ck_in = (key, eff, clear)
                if ck_in in self.cache:
                    if not is_pre:
                        pcm, sr = self.cache[ck_in]
                        self.done.put((key, pcm, sr))
                    continue
                res, eff_out = self._synth_one(text, who, eff, clear, prio)
                if res is not None:
                    self.cache[(key, eff_out, clear)] = res
                    if eff_out != eff:
                        self.cache[ck_in] = res
                    if len(self.cache) > 160:
                        self.cache.pop(next(iter(self.cache)))
                    if not is_pre:
                        self.done.put((key, res[0], res[1]))
            except Exception:  # noqa: BLE001 - speech is decoration, never fatal
                pass

    def _coloured(self, text, who, prio=False):
        """Suze -> voicelab (this speaker's own formants / pitch / texture).  None -> caller uses the plain path."""
        vl = _voicelab()
        if vl is None:
            return None
        try:
            ck = (text, self.speed)
            an_entry = self._an.get(ck)
            if an_entry is None:
                x = self.neural.synth_raw(text, self.speed)
                if x is None:
                    return None
                # Background non-priority NPC speech uses a single fused modelpool IPC call (no 3 MB matrix pickling).
                # Priority speech (hero H-key / cop / encounter) runs locally in C++ pyworld (nogil, P-core, ~2x faster).
                if not prio:
                    try:
                        import modelpool
                        if modelpool._EX is not None:
                            pcm = modelpool.call(_colour_full_job, x, who, profile(who))
                            return (pcm, 22050) if pcm is not None else None
                    except Exception:
                        pass
                an = vl.analyse(x, 22050)
                self._an[ck] = (x, an)
                if len(self._an) > 16:
                    self._an.pop(next(iter(self._an)))
                an_entry = (x, an)
            x, an = an_entry
            prof = profile(who)
            y = vl.transform(x, vl.params_for(who, prof), 22050, an)
            return (y * prof["vol"] * 32767).astype(np.int16), 22050
        except Exception:  # noqa: BLE001 - never fatal: plain Suze takes over
            return None

    def poll(self):
        try:
            return self.done.get_nowait()
        except queue.Empty:
            return None


if __name__ == "__main__":                       # setup.ps1: prove that Suze speaks
    import sys
    import wave
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # cp1252 consoles choke on Cyrillic
    sv = SuzeVoice()
    sv.load()
    print("[voice]", sv.state, sv.note)
    if sv.state != "ready":
        sys.exit(1)
    pcm, sr = sv.synth(TXT("speech.0154"), "test")
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs", "voice_test.wav")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with wave.open(out, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes(pcm.tobytes())
    print(f"[voice] OK: {len(pcm) / sr:.1f} s of speech -> {out}")
