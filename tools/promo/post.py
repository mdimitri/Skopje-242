"""Frames + game sound from capture.py -> finished reel: grade, cut accents, Macedonian text overlays, end card,
music on the beat, sound effects, loudness, H.264/AAC .mp4.

  python tools/promo/post.py REEL_ID FRAMEDIR OUT.mp4 [--sheet SHEET.jpg]"""
import argparse
import json
import math
import os
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, HERE)

import loudness  # noqa: E402
import mp4  # noqa: E402
import reels  # noqa: E402
import vaudio  # noqa: E402

W, H, FPS, SR = 1080, 1920, 30, 48000
YELLOW, WHITE = (255, 208, 36), (255, 255, 255)
FONT = os.path.join(ROOT, "assets", "fonts", "Oswald-SemiBold.ttf")
END_S = 2.8


def font(size):
    return ImageFont.truetype(FONT, size)


def text_layer(text, size, max_w=920, box=False, color=WHITE):
    """Centred multi-line text; *words* in asterisks are yellow.  -> RGBA image."""
    f = font(size)
    lines = []
    hot = False
    for para in text.split("\n"):
        line = []
        for word in para.split():
            if word.startswith("*"):
                hot, word = True, word[1:]
            end = "*" in word
            item = (word.replace("*", ""), YELLOW if hot else color)
            if end:
                hot = False
            if line and f.getlength(" ".join(w for w, _c in line + [item])) > max_w:
                lines.append(line)
                line = []
            line.append(item)
        lines.append(line)
    asc, desc = f.getmetrics()
    lh = int((asc + desc) * 0.98)
    pad = 40
    width = int(max(f.getlength(" ".join(w for w, _c in ln)) for ln in lines)) + pad * 2
    img = Image.new("RGBA", (width, lh * len(lines) + pad * 2), (0, 0, 0, 0))
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    stroke = max(3, size // 16)
    for layer, is_shadow in ((shadow, True), (img, False)):
        d = ImageDraw.Draw(layer)
        for i, ln in enumerate(lines):
            x = (width - f.getlength(" ".join(w for w, _c in ln))) / 2
            y = pad + i * lh
            for word, c in ln:
                if is_shadow:
                    d.text((x, y + 8), word, font=f, fill=(0, 0, 0, 200), stroke_width=stroke + 4, stroke_fill=(0, 0, 0, 200))
                elif box:
                    d.text((x, y), word, font=f, fill=c)
                else:
                    d.text((x, y), word, font=f, fill=c, stroke_width=stroke, stroke_fill=(12, 12, 14))
                x += f.getlength(word + " ")
    if box:
        back = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(back).rounded_rectangle((6, pad - 14, width - 6, img.size[1] - pad + 18), 22, fill=(12, 12, 16, 205))
        return Image.alpha_composite(back, img)
    return Image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(9)), img)


STYLE = {"hook": dict(size=100, y=600), "cap": dict(size=76, y=1320, box=True), "big": dict(size=170, y=860),
         "top": dict(size=80, y=370, box=True), "low": dict(size=100, y=1250)}


def paste_anim(frame, layer, y, age, left):
    """Pop in (overshoot), hold with a slow drift, fade out."""
    k = min(1.0, age / 0.16)
    scale = 1.0 + 0.28 * (1 - k) ** 2 + 0.012 * min(age, 4.0)
    alpha = min(1.0, age / 0.08 + 0.25, left / 0.12)
    if alpha <= 0:
        return
    # Reserve side margins even during the overshoot animation.
    scale = min(scale, 940 / layer.width)
    lw, lh = int(layer.width * scale), int(layer.height * scale)
    img = layer.resize((lw, lh), Image.BILINEAR)
    if alpha < 1:
        img.putalpha(img.getchannel("A").point(lambda v: int(v * alpha)))
    frame.alpha_composite(img, ((W - lw) // 2, int(y - lh / 2)))


def grade_maps(look):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r2 = ((xx - W / 2) / (W * 0.78)) ** 2 + ((yy - H / 2) / (H * 0.66)) ** 2
    vig = (1.0 - 0.26 * np.clip(r2 - 0.25, 0, 1))[..., None]
    v = np.arange(256, dtype=np.float32) / 255.0
    tint = dict(day=(1.015, 1.0, 0.985), warm=(1.06, 1.0, 0.93), night=(0.97, 1.0, 1.07), cold=(0.95, 1.0, 1.06))[look]
    luts = []
    for t in tint:
        c = v * t
        c = np.clip(c + 0.10 * (c - 0.5) * (1 - np.abs(2 * c - 1)), 0, 1)          # gentle S curve
        luts.append((c * 255).astype(np.float32))
    return vig, luts


def graded(img, vig, luts, zoom=1.015, flash=0.0):
    cw, ch = W / zoom, H / zoom
    img = img.resize((W, H), Image.BICUBIC, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
    img = ImageEnhance.Color(img).enhance(1.12)
    a = np.asarray(img)
    out = np.empty(a.shape, np.float32)
    for c in range(3):
        out[..., c] = luts[c][a[..., c]]
    out *= vig
    if flash > 0:
        out += (255 - out) * flash
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def end_card(frame, age, cta):
    k = min(1.0, age / 0.35)
    small = frame.resize((W // 6, H // 6), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3 * k)).resize((W, H), Image.BICUBIC)
    out = Image.blend(frame, small, k)
    out = Image.blend(out, Image.new("RGB", (W, H), (8, 8, 14)), 0.55 * k).convert("RGBA")
    return out


# ------------------------------------------------------------ sound
def whoosh(rng, dur=0.42):
    n = int(SR * dur)
    x = rng.standard_normal(n).astype(np.float32)
    f = np.fft.rfftfreq(n, 1 / SR)
    t = np.linspace(0, 1, n, dtype=np.float32)
    low = np.fft.irfft(np.fft.rfft(x) * np.exp(-((f - 500) / 450) ** 2), n)
    high = np.fft.irfft(np.fft.rfft(x) * np.exp(-((f - 3200) / 1800) ** 2), n)
    y = (low * (1 - t) + high * t) * np.sin(np.pi * t ** 0.8) ** 3
    return (y / np.abs(y).max()).astype(np.float32)


def hit(dur=0.9):
    t = np.arange(int(SR * dur)) / SR
    y = np.sin(2 * np.pi * (46 * t + 40 * (1 - np.exp(-t * 18)) / 18)) * np.exp(-t * 5.0)
    return y.astype(np.float32)


def add(dst, clip, at, gain):
    i = int(at * SR)
    if i < 0:
        clip, i = clip[-i:], 0
    n = min(len(clip), len(dst) - i)
    if n > 0:
        dst[i:i + n] += (clip[:n] * gain)[:, None] if clip.ndim == 1 else clip[:n] * gain


def lufs(x):
    # Sum channel energies rather than downmixing: opposing stereo channels
    # must not cancel when estimating the level of the programme.
    levels = [loudness.lufs(x[:, c].astype(np.float32), SR, True) for c in range(x.shape[1])]
    return 10 * math.log10(sum(10 ** (level / 10) for level in levels))


def to_lufs(x, target, max_gain_db=18.0):
    have = lufs(x)
    return x * 10 ** (min(max_gain_db, target - have) / 20.0) if have > -70 else x


def estimated_peak(x):
    """Four-times interpolated peak estimate; verify the encoded AAC separately."""
    n = len(x)
    return max(float(np.max(np.abs(np.fft.irfft(np.fft.rfft(x[:, c]), n=4 * n) * 4))) for c in range(x.shape[1]))


def soundtrack(reel, frames_dir, total, cuts):
    n = int(total * SR)
    music = np.zeros((n, 2), np.float32)
    x, sr = vaudio.decode(os.path.join(ROOT, "music", reel.music))
    if sr != SR:
        i = np.arange(int(len(x) * SR / sr)) * sr / SR
        x = np.stack([np.interp(i, np.arange(len(x)), x[:, c]) for c in range(2)], 1).astype(np.float32)
    seg = x[int(reel.music_start * SR):][:n]
    music[:len(seg)] = seg
    music = to_lufs(music, -15.0)
    game = np.zeros((n, 2), np.float32)
    path = os.path.join(frames_dir, "game.wav")
    if os.path.exists(path):
        with wave.open(path, "rb") as f:
            g = np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1, 2).astype(np.float32) / 32768.0
        game[:min(n, len(g))] = g[:n]
        fade = int(0.012 * SR)
        for c in cuts[1:]:                                  # no clicks where two takes meet
            i = int(c / FPS * SR)
            if fade < i < n - fade:
                ramp = np.abs(np.linspace(-1, 1, 2 * fade, dtype=np.float32))
                game[i - fade:i + fade] *= ramp[:, None]
        game = to_lufs(game, reel.game_lufs, 14.0)
    mix = music * reel.music_gain + game
    rng = np.random.default_rng(reel.seed)
    for c in cuts[1:]:
        add(mix, whoosh(rng), c / FPS - 0.28, 0.09)
    add(mix, hit(), 0.0, 0.32)
    end_s = getattr(reel, "end_seconds", END_S)
    add(mix, hit(), total - end_s, 0.4)
    add(mix, whoosh(rng, 0.6), total - end_s - 0.42, 0.13)
    t = np.arange(n) / SR
    mix *= np.clip((total - t) / 0.7, 0, 1)[:, None].astype(np.float32)
    mix *= np.clip(t / 0.02, 0, 1)[:, None].astype(np.float32)
    mix = to_lufs(mix, -14.0, 12.0)
    knee = 0.72                                            # soft limiter
    over = np.abs(mix) > knee
    mix[over] = np.sign(mix[over]) * (knee + (0.97 - knee) * np.tanh((np.abs(mix[over]) - knee) / (0.97 - knee)))
    peak = estimated_peak(mix)
    if peak > 0.79:  # headroom for intersample peaks and lossy encoding
        mix *= 0.79 / peak
    return mix


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("reel")
    ap.add_argument("frames")
    ap.add_argument("out")
    ap.add_argument("--sheet", default="")
    a = ap.parse_args()
    reel = reels.get(a.reel)
    with open(os.path.join(a.frames, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    if meta["errors"] or meta["preview"] or meta["reel"] != a.reel or meta["fps"] != FPS:
        raise ValueError(f"Invalid capture metadata: {meta}")
    expected = sum(round(s.dur * FPS) for s in reel.shots)
    if meta["frames"] != expected or len(meta["cuts"]) != len(reel.shots):
        raise ValueError(f"Incomplete capture: {meta['frames']}/{expected} frames")
    n = meta["frames"]
    total = n / FPS
    end_s = getattr(reel, "end_seconds", END_S)
    cuts = [c["frame"] for c in meta["cuts"]]
    vig, luts = grade_maps(reel.look)
    layers = []
    for t0, t1, text, style in reel.texts:
        st = dict(STYLE[style])
        y = st.pop("y")
        if t1 is None:
            t1 = total - end_s
        layers.append((t0, min(t1, total - end_s), y, text_layer(text, **st)))
    title = text_layer("СКОПЈЕ *· 242*", 168, max_w=1000)
    sub = text_layer(reel.end_line, 66, max_w=900)
    cta = text_layer("СЛЕДИ ЗА ПОВЕЌЕ", 60, box=True, color=YELLOW)
    tmp = a.out + ".part.mp4"
    writer = mp4.Writer(tmp, W, H, FPS)
    pcm = soundtrack(reel, a.frames, total, cuts)
    per = SR // FPS
    sheet = []
    for i in range(n):
        t = i / FPS
        img = Image.open(os.path.join(a.frames, f"f_{i:05d}.jpg")).convert("RGB")
        since = min((i - c for c in cuts[1:] if i >= c), default=99)
        punch = max(0.0, 1.0 - since / 5.0) if reel.punch else 0.0
        frame = graded(img, vig, luts, 1.015 + 0.07 * punch ** 2, 0.16 * punch ** 3)
        end_age = t - (total - end_s)
        if end_age >= 0:
            frame = end_card(frame, end_age, cta)
            paste_anim(frame, title, 760, end_age, 99)
            if end_age > 0.25:
                paste_anim(frame, sub, 960, end_age - 0.25, 99)
            if end_age > 0.65:
                paste_anim(frame, cta, 1150, end_age - 0.65, 99)
        else:
            frame = frame.convert("RGBA")
            for t0, t1, y, layer in layers:
                if t0 <= t < t1:
                    paste_anim(frame, layer, y, t - t0 + (0.16 if t0 == 0 else 0.0), t1 - t)
        rgb = np.asarray(frame.convert("RGB"))
        writer.video(rgb)
        writer.audio(pcm[i * per:(i + 1) * per])
        if (i + 1) % 150 == 0:
            print(f"[post] {a.reel}: encoded {i + 1}/{n} frames", flush=True)
        if a.sheet and (i % 20 == 0 or i == n - 1):
            sheet.append((i, Image.fromarray(rgb).resize((270, 480), Image.LANCZOS)))
    writer.close()
    os.replace(tmp, a.out)
    with open(a.out + ".json", "w", encoding="utf-8") as f:
        json.dump({**meta, "music_start_seconds": reel.music_start,
                   "music_rights": "Not verified; check rights for the intended platform and use."}, f, ensure_ascii=False, indent=2)
    if a.sheet:
        cols = 8
        im = Image.new("RGB", (cols * 270, ((len(sheet) + cols - 1) // cols) * 480))
        d = ImageDraw.Draw(im)
        for k, (i, thumb) in enumerate(sheet):
            p = ((k % cols) * 270, (k // cols) * 480)
            im.paste(thumb, p)
            d.rectangle((p[0], p[1], p[0] + 44, p[1] + 14), fill=(0, 0, 0))
            d.text((p[0] + 3, p[1] + 2), f"{i / FPS:.1f}s", fill=(255, 255, 0))
        im.save(a.sheet, quality=85)
    print(f"[post] {a.out}: {total:.1f}s, {os.path.getsize(a.out) / 1e6:.1f} MB, {lufs(pcm):.1f} LUFS, peak {np.abs(pcm).max():.2f}")


if __name__ == "__main__":
    main()
