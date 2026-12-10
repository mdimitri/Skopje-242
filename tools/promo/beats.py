"""Tempo and best excerpt of every song in music/ -> music.json (bpm and the start, in seconds, of a strong 21 s part
that begins on a beat).  Reel scripts cut on these beats."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import vaudio  # noqa: E402

HOP = 512


def analyse(path):
    x, sr = vaudio.decode(path)
    mono = x.mean(1)
    n = (len(mono) - 2048) // HOP
    frames = np.lib.stride_tricks.sliding_window_view(mono, 2048)[::HOP][:n]
    spec = np.log1p(30 * np.abs(np.fft.rfft(frames * np.hanning(2048), axis=1)))
    flux = np.maximum(0, np.diff(spec, axis=0)).sum(1)
    low = np.maximum(0, np.diff(spec[:, 1:9], axis=0)).sum(1)          # kick drum
    env = flux / (flux.std() or 1) + low / (low.std() or 1)
    env = env - np.convolve(env, np.ones(43) / 43, "same")
    env = np.maximum(env, 0)
    fps = sr / HOP
    best = None
    for bpm in np.arange(80.0, 168.0, 0.05):
        period = 60.0 / bpm * fps
        grid = np.arange(0, len(env) - 1, period)
        phases = np.arange(0, period, 1.0)
        score = [np.interp(grid + p, np.arange(len(env)), env).mean() for p in phases]
        i = int(np.argmax(score))
        s = score[i] * np.exp(-0.5 * (np.log2(bpm / 122.0) / 0.6) ** 2)     # prefer ordinary dance tempos
        if best is None or s > best[0]:
            best = (s, float(bpm), phases[i] / fps)
    _, bpm, phase = best
    beat = 60.0 / bpm
    rms = np.sqrt(np.convolve(mono ** 2, np.ones(HOP) / HOP, "same")[::HOP])
    need = 21.0
    cands = []
    t = phase + 2048 / 2 / sr
    while t + need < len(mono) / sr - 3:
        a, b = int(t * fps), int((t + need) * fps)
        # loud, and louder than what came just before (the start of a chorus / drop)
        before = rms[max(0, a - int(3 * fps)):a].mean() if a > fps else 0.0
        cands.append((rms[a:b].mean() + 0.5 * max(0.0, rms[a:a + int(3 * fps)].mean() - before) + 0.15 * low[a:a + 4].max() / (low.max() or 1), t))
        t += beat
    start = max(c for c in cands if c[1] > 8.0)[1]
    return dict(bpm=round(bpm, 2), start=round(float(start), 3))


if __name__ == "__main__":
    out = {}
    music = os.path.join(ROOT, "music")
    for folder, _dirs, files in sorted(os.walk(music)):
        for f in sorted(files):
            if f.lower().endswith((".mp3", ".ogg", ".wav", ".flac")):
                rel = os.path.relpath(os.path.join(folder, f), music).replace("\\", "/")
                out[rel] = analyse(os.path.join(folder, f))
                print(rel, out[rel], flush=True)
    with open(os.path.join(HERE, "music.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=0)
