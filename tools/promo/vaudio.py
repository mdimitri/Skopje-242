"""A silent, offline stand-in for raylib's audio device: the game's own Audio / radio code drives it unchanged,
and mix() renders what would have been heard, sample-exact in game time.  Nothing is played on the PC."""
import os

import numpy as np
import pyray as rl

SR = 48000
live = set()
_cache = {}


class VSound:
    def __init__(self, data, sr, loop=False):
        self.data, self.sr, self.looping = data, sr, loop
        self.vol, self.pitch, self.pan, self.pos = 1.0, 1.0, 0.5, 0.0


def wave_array(w):
    """raylib Wave -> (float32 (n, 2), sample rate)."""
    n, ch = w.frameCount, w.channels
    if n <= 0:
        return np.zeros((1, 2), np.float32), SR
    kind, size, scale = {8: ("unsigned char *", 1, 1 / 128), 16: ("short *", 2, 1 / 32768), 32: ("float *", 4, 1.0)}[w.sampleSize]
    dt = {8: np.uint8, 16: np.int16, 32: np.float32}[w.sampleSize]
    a = np.frombuffer(rl.ffi.buffer(rl.ffi.cast(kind, w.data), n * ch * size), dtype=dt).astype(np.float32)
    if w.sampleSize == 8:
        a -= 128.0
    a = (a * scale).reshape(n, ch)
    return (np.repeat(a, 2, 1) if ch == 1 else a[:, :2].copy()), w.sampleRate


def decode(path):
    """Any mp3 / ogg / wav / flac, also with a Cyrillic path."""
    with open(path, "rb") as f:
        raw = f.read()
    w = rl.load_wave_from_memory(os.path.splitext(path)[1].lower(), raw, len(raw))
    try:
        return wave_array(w)
    finally:
        rl.unload_wave(w)


def _load(path, loop=False):
    path = str(path)
    key = (path, os.path.getsize(path), os.path.getmtime(path))
    if key not in _cache:
        _cache[key] = decode(path)
    return VSound(*_cache[key], loop)


def _from_wave(w):
    return VSound(*wave_array(w))


def _play(s):
    s.pos = 0.0
    live.add(s)


def install():
    def nothing(*_a):
        return None
    for name in ("init_audio_device", "close_audio_device", "unload_sound", "unload_music_stream", "update_music_stream",
                 "set_master_volume", "set_audio_stream_buffer_size_default"):
        setattr(rl, name, nothing)
    rl.is_audio_device_ready = lambda: True
    rl.load_sound = _load
    rl.load_sound_from_wave = _from_wave
    rl.load_music_stream = lambda p: _load(p, True)
    rl.is_sound_valid = lambda s: s is not None
    rl.play_sound = rl.play_music_stream = _play
    rl.stop_sound = rl.stop_music_stream = rl.pause_sound = lambda s: live.discard(s)
    rl.resume_sound = lambda s: live.add(s)
    rl.is_sound_playing = lambda s: s in live
    for kind in ("sound", "music"):
        setattr(rl, f"set_{kind}_volume", lambda s, v: setattr(s, "vol", float(v)))
        setattr(rl, f"set_{kind}_pitch", lambda s, v: setattr(s, "pitch", float(v)))
        setattr(rl, f"set_{kind}_pan", lambda s, v: setattr(s, "pan", float(v)))


def mix(n):
    out = np.zeros((n, 2), np.float32)
    for s in list(live):
        length = len(s.data)
        step = s.sr / SR * max(0.05, s.pitch)
        idx = s.pos + step * np.arange(n)
        s.pos += step * n
        if s.looping:
            idx %= length
            s.pos %= length
        else:
            idx = idx[idx < length - 1]
            if s.pos >= length - 1:
                live.discard(s)
        if not len(idx) or s.vol <= 0.0005:
            continue
        i = idx.astype(np.int64)
        f = (idx - i)[:, None].astype(np.float32)
        x = s.data[i] * (1.0 - f) + s.data[np.minimum(i + 1, length - 1)] * f
        p = min(1.0, max(0.0, s.pan))
        out[:len(x), 0] += x[:, 0] * s.vol * min(1.0, 2.0 * (1.0 - p))
        out[:len(x), 1] += x[:, 1] * s.vol * min(1.0, 2.0 * p)
    return out
