"""Generate 50 procedural car wear-and-tear textures (rust, scratches, mud/road grime, faded paint, dings) in assets/car_wear/."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "car_wear")


def _noise(n, rng, scale):
    f = np.fft.fftfreq(n)
    fx, fy = np.meshgrid(f, f)
    r = np.sqrt(fx * fx + fy * fy) + 1e-6
    spec = np.fft.fft2(rng.standard_normal((n, n))) * np.exp(-(r * scale) ** 2) / (r ** 0.65)
    a = np.real(np.fft.ifft2(spec))
    return (a - a.min()) / (a.max() - a.min() + 1e-9)


def make_one(idx, size=256):
    rng = np.random.default_rng(24200 + idx)
    # Base neutral grey (128,128,128,0) = no wear; RGB = wear tint, A = wear strength
    rgba = np.zeros((size, size, 4), np.float32)
    rgba[..., :3] = 0.5

    # 1) Road grime / mud splatter gradient (stronger near bottom of panels)
    grime_n = _noise(size, rng, 6.0) * 0.65 + _noise(size, rng, 18.0) * 0.35
    y_grad = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None] ** 1.6
    grime = np.clip((grime_n - (0.45 - 0.25 * (idx % 5) / 4.0)) * 2.4, 0.0, 1.0) * y_grad
    mud_col = np.array([0.32 + rng.uniform(-0.05, 0.06), 0.27 + rng.uniform(-0.04, 0.05), 0.21], np.float32)
    rgba[..., :3] = rgba[..., :3] * (1.0 - grime[..., None]) + mud_col * grime[..., None]
    rgba[..., 3] = np.maximum(rgba[..., 3], grime * rng.uniform(0.35, 0.72))

    # 2) Rust spots & wheel-arch corrosion
    rust_n = _noise(size, rng, 9.0) * 0.6 + _noise(size, rng, 28.0) * 0.4
    rust_thr = rng.uniform(0.66, 0.80)
    rust = np.clip((rust_n - rust_thr) / (1.0 - rust_thr), 0.0, 1.0) ** 0.85
    rust_col = np.array([0.46 + rng.uniform(-0.06, 0.08), 0.20 + rng.uniform(-0.04, 0.05), 0.09], np.float32)
    rgba[..., :3] = rgba[..., :3] * (1.0 - rust[..., None]) + rust_col * rust[..., None]
    rgba[..., 3] = np.maximum(rgba[..., 3], rust * rng.uniform(0.55, 0.90))

    # 3) Sun-faded clearcoat blotches
    fade_n = _noise(size, rng, 4.5)
    fade = np.clip((fade_n - 0.62) * 2.5, 0.0, 1.0) * rng.uniform(0.15, 0.42)
    rgba[..., :3] = rgba[..., :3] * (1.0 - fade[..., None]) + np.array([0.78, 0.77, 0.75], np.float32) * fade[..., None]
    rgba[..., 3] = np.maximum(rgba[..., 3], fade * 0.55)

    im = Image.fromarray((np.clip(rgba, 0.0, 1.0) * 255).astype(np.uint8), "RGBA")
    dr = ImageDraw.Draw(im)

    # 4) Fine key scratches & brush scrapes
    for _ in range(int(rng.integers(12, 42))):
        x0, y0 = int(rng.integers(0, size)), int(rng.integers(0, size))
        ang = rng.uniform(-0.45, 0.45) + (0.0 if rng.random() < 0.75 else 1.57)
        ln = rng.uniform(12.0, 68.0)
        x1, y1 = int(x0 + np.cos(ang) * ln), int(y0 + np.sin(ang) * ln)
        bright = int(rng.integers(190, 245))
        dr.line([(x0, y0), (x1, y1)], fill=(bright, bright, bright - 8, int(rng.integers(95, 195))), width=1)

    # 5) Small stone chips & dings
    for _ in range(int(rng.integers(10, 35))):
        cx, cy = int(rng.integers(0, size)), int(rng.integers(0, size))
        r = int(rng.integers(1, 4))
        dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(62, 58, 56, int(rng.integers(110, 185))))

    im = im.filter(ImageFilter.GaussianBlur(0.35))
    im.save(os.path.join(OUT, f"wear_{idx:02d}.png"))


def main():
    os.makedirs(OUT, exist_ok=True)
    for i in range(50):
        make_one(i)
    print(f"Generated 50 procedural car wear textures in {OUT}")


if __name__ == "__main__":
    main()
