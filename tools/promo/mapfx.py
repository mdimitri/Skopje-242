"""2D / orthographic city graphics drawn from the game's own map data: streets, footprints, river, trees, bus lines.
A map shot replaces the game picture with draw(d, t, u); the game keeps running (and sounding) underneath."""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import rig
from shots import Shot, span

W, H, SS = 1080, 1920, 2
INK = (12, 18, 34)
WATER = (30, 92, 150)
ROAD = {"primary": (255, 205, 70), "trunk": (255, 205, 70), "secondary": (240, 240, 250), "tertiary": (190, 200, 225)}
MINOR = (105, 125, 170)
LINES = [(255, 82, 82), (255, 196, 0), (0, 210, 170), (90, 170, 255), (215, 110, 255), (255, 128, 60), (130, 235, 80), (255, 90, 170)]


def _data(d):
    w = d.world
    data = getattr(w, "_promo_map", None)
    if data is None:
        b = w.buildings
        mask = np.frombuffer(w.surf, np.uint8, w.ncx * w.ncy).reshape(w.ncy, w.ncx)
        data = w._promo_map = dict(
            rings=[np.asarray(x["ring"], np.float64) for x in b],
            h=np.array([x["h"] for x in b], np.float64),
            c=np.array([((x["bb"][0] + x["bb"][2]) / 2, (x["bb"][1] + x["bb"][3]) / 2) for x in b], np.float64),
            roads=[(np.asarray(e["pts"], np.float64), e["w"], e["cls"], e["drive"]) for e in w.edges],
            water=Image.fromarray(((mask == 1) | (mask == 2)).astype(np.uint8) * 255, "L"),
            trees=np.asarray(w.trees[w.tree_keep][:, :2], np.float64))
        data["rc"] = np.array([r[0].mean(axis=0) for r in data["roads"]])
    return data


class View:
    """Orthographic camera over (cx, cy): ppm pixels per metre, yaw degrees, el degrees (90 = straight down)."""

    def __init__(self, cx, cy, ppm, yaw=0.0, el=90.0):
        self.cx, self.cy, self.s = cx, cy, ppm * SS
        self.c, self.n = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        self.k, self.z = math.sin(math.radians(el)), math.cos(math.radians(el))
        self.ox, self.oy = W * SS / 2, H * SS / 2
        self.reach = math.hypot(W, H) * SS / 2 / self.s / max(0.35, self.k) + 60.0

    def pts(self, p, h=0.0):
        x, y = p[:, 0] - self.cx, p[:, 1] - self.cy
        sx = self.ox + self.s * (self.c * x - self.n * y)
        sy = self.oy + self.s * (self.k * (self.n * x + self.c * y) - self.z * h)
        return np.stack([sx, sy], axis=1)

    def seen(self, c):
        return np.nonzero((np.abs(c[:, 0] - self.cx) < self.reach) & (np.abs(c[:, 1] - self.cy) < self.reach))[0]


def _line(draw, p, fill, width):
    draw.line([tuple(q) for q in p.tolist()], fill=fill, width=max(1, int(width)), joint="curve")


def draw(d, view, roads=1e9, build=1e9, origin=(321, 202), lines=0.0, trees=True, extrude=1.0, labels=False):
    """roads / build: radius (m) from origin up to which they have appeared.  lines: 0..1, how far the bus routes are drawn."""
    data = _data(d)
    img = Image.new("RGB", (W * SS, H * SS), INK)
    g = ImageDraw.Draw(img)
    for gx in range(int((view.cx - view.reach) // 250) * 250, int(view.cx + view.reach) + 250, 250):
        _line(g, view.pts(np.array([(gx, view.cy - view.reach), (gx, view.cy + view.reach)], float)), (24, 34, 60), SS)
    for gy in range(int((view.cy - view.reach) // 250) * 250, int(view.cy + view.reach) + 250, 250):
        _line(g, view.pts(np.array([(view.cx - view.reach, gy), (view.cx + view.reach, gy)], float)), (24, 34, 60), SS)
    # river and lakes: the surface mask warped onto the ground plane
    w = d.world
    s, c, n, k = view.s, view.c, view.n, view.k

    def mask_px(sx, sy):
        a, b = (sx - view.ox) / s, (sy - view.oy) / (s * k)
        return ((view.cx + c * a + n * b + w.hx) / w.cell, (view.cy - n * a + c * b + w.hy) / w.cell)
    o, ex, ey = mask_px(0, 0), mask_px(1, 0), mask_px(0, 1)
    warp = data["water"].transform(img.size, Image.AFFINE, (ex[0] - o[0], ey[0] - o[0], o[0], ex[1] - o[1], ey[1] - o[1], o[1]),
                                   resample=Image.BILINEAR)
    img.paste(WATER, (0, 0), warp)
    g = ImageDraw.Draw(img)
    ox, oy = origin
    for i in view.seen(data["rc"]):
        p, width, cls, drive = data["roads"][i]
        if math.hypot(p[0][0] - ox, p[0][1] - oy) > roads:
            continue
        edge = math.hypot(p[0][0] - ox, p[0][1] - oy) > roads - 60.0
        col = (130, 255, 240) if edge else ROAD.get(cls, MINOR if drive else (58, 74, 112))
        _line(g, view.pts(p), col, width * view.s * (0.55 if drive else 0.2))
    if trees:
        t = data["trees"]
        near = t[view.seen(t)]
        if len(near):
            near = near[:: max(1, len(near) // 6000)]
            near = near[np.hypot(near[:, 0] - ox, near[:, 1] - oy) < roads]
            r = max(1.0, 1.6 * view.s)
            for x, y in view.pts(near).tolist():
                g.ellipse((x - r, y - r * view.k, x + r, y + r * view.k), fill=(46, 128, 92))
    idx = view.seen(data["c"])
    dist = np.hypot(data["c"][idx, 0] - ox, data["c"][idx, 1] - oy)
    idx, dist = idx[dist < build], dist[dist < build]
    depth = view.n * (data["c"][idx, 0] - view.cx) + view.c * (data["c"][idx, 1] - view.cy)
    for j in np.argsort(depth):                                     # far ones first
        i = idx[j]
        ring, fresh = data["rings"][i], min(1.0, (build - dist[j]) / 120.0)
        h = data["h"][i] * extrude * rig.out(fresh)
        low = view.pts(ring)
        glow = 1.0 - fresh
        roof = (int(70 + 60 * glow + min(90, data["h"][i] * 2.2)), int(90 + 150 * glow + min(70, data["h"][i] * 1.6)), int(150 + 90 * glow))
        if view.z > 0.02 and h > 0.5:
            high = view.pts(ring, h)
            m = len(ring)
            for a in range(m):
                b = (a + 1) % m
                shade = 34 + int(40 * abs(low[b][0] - low[a][0]) / (np.hypot(*(low[b] - low[a])) + 1e-6))
                g.polygon([tuple(low[a]), tuple(low[b]), tuple(high[b]), tuple(high[a])], fill=(shade, shade + 14, shade + 52))
        else:
            high = low
        g.polygon([tuple(q) for q in high.tolist()], fill=roof, outline=(160, 190, 255))
    if lines > 0.0:
        seen_ref = []
        for ln in d.sim.transit.lines:
            if ln.ref in seen_ref:
                continue
            seen_ref.append(ln.ref)
            col = LINES[(len(seen_ref) - 1) % len(LINES)]
            p = np.asarray(ln.pts, np.float64)
            along = ln.length * min(1.0, lines)
            m = int(np.searchsorted(ln.cum, along)) + 1
            if m >= 2:
                q = view.pts(p[:m])
                _line(g, q, col, 5 * SS)
                x, y = q[-1]
                g.ellipse((x - 9 * SS, y - 9 * SS, x + 9 * SS, y + 9 * SS), fill=(255, 255, 255), outline=col, width=3 * SS)
                if labels:
                    g.text((x + 12 * SS, y - 12 * SS), str(ln.ref), font=_font(), fill=col, stroke_width=3 * SS, stroke_fill=INK)
    return img.resize((W, H), Image.LANCZOS)


_FONT = []


def _font():
    if not _FONT:
        import post
        _FONT.append(ImageFont.truetype(post.FONT, 30 * SS))
    return _FONT[0]


def shot(beats, at, ppm=(1.0, 1.0), yaw=(0.0, 0.0), el=(90.0, 90.0), to=None, roads=None, build=None, lines=None,
         extrude=1.0, labels=False, hour=17.5, warm=1.0, trees=True, origin=None):
    """An animated map.  Pairs are (from, to) over the shot; to = where the camera drifts; roads / build radii and lines
    are (from, to) pairs too, or None for everything (lines: none)."""
    def setup(d):
        rig.foot(d, at[0], at[1], snap=True)
        rig.env(d)

    def paint(d, t, u):
        k = rig.ease(u) * 0.5 + u * 0.5
        end = to or at
        view = View(rig.lerp(at[0], end[0], k), rig.lerp(at[1], end[1], k), span(ppm, k), span(yaw, k), span(el, k))
        return draw(d, view, roads=1e9 if roads is None else span(roads, u), build=1e9 if build is None else span(build, u),
                    origin=origin or at, lines=0.0 if lines is None else span(lines, u), extrude=extrude, labels=labels, trees=trees)
    s = Shot(beats, setup=setup, hour=hour, warm=warm)
    s.paint = paint
    return s
