"""Looks of the police stations and army barracks (compounds.py): fences with barbed wire, gates, booths, flags, arch
bunkers, and the МВР / ПОЛИЦИЈА and КАСАРНА / АРМ signs (textures drawn with PIL in the game's own Cyrillic font)."""
import hashlib
import math
import os

import numpy as np
import pyray as rl

import compounds
import gl3d
import startcache

FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts", "DejaVuSans-Bold.ttf")
CELL = 160.0                                   # the static geometry of a compound is cut into cells this big (view culling)
SUN = (0.88, 0.94, 1.0)


class _B:
    """Triangle soup in world space: x east, y up, z = the map's y."""

    def __init__(self):
        self.p, self.c = [], []

    def tri(self, a, b, c, col):
        self.p += [a, b, c]
        self.c.append(col)                       # shaded all at once in model()

    def quad(self, a, b, c, d, col):
        self.tri(a, b, c, col)
        self.tri(a, c, d, col)

    def box(self, x, y, z, h, L, W, H, col, camo=False):
        """Box centred on (x, z) at base height y, heading h (length L along it, width W, height H)."""
        cu, su = math.cos(h), math.sin(h)

        def P(u, v, t):
            return (x + u * cu - v * su, y + t, z + u * su + v * cu)
        a, b = L / 2, W / 2
        c8 = [P(-a, -b, 0), P(a, -b, 0), P(a, b, 0), P(-a, b, 0), P(-a, -b, H), P(a, -b, H), P(a, b, H), P(-a, b, H)]
        faces = ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
        for f in faces:
            cc = col
            if camo:
                q = np.mean([c8[i] for i in f], axis=0)
                j = gl3d._camo_n(q[0] * 0.8, q[1], q[2] * 0.8)
                cc = col if j < 0 else gl3d._CAMO[j]
            self.quad(c8[f[0]], c8[f[1]], c8[f[2]], c8[f[3]], cc)

    def line(self, p0, p1, w, col):
        """A thin wire: two crossed ribbons (seen from the side and from above)."""
        dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        ln = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
        dx, dy, dz = dx / ln, dy / ln, dz / ln
        ux, uy, uz = (0.0, 1.0, 0.0) if abs(dy) < 0.9 else (1.0, 0.0, 0.0)
        ax, ay, az = dy * uz - dz * uy, dz * ux - dx * uz, dx * uy - dy * ux          # d x up
        n = (math.sqrt(ax * ax + ay * ay + az * az) or 1.0) / (w / 2)
        ax, ay, az = ax / n, ay / n, az / n
        bx, by, bz = dy * az - dz * ay, dz * ax - dx * az, dx * ay - dy * ax          # d x s1 (already w/2 long)
        for sx, sy, sz in ((ax, ay, az), (bx, by, bz)):
            self.quad((p0[0] - sx, p0[1] - sy, p0[2] - sz), (p1[0] - sx, p1[1] - sy, p1[2] - sz),
                      (p1[0] + sx, p1[1] + sy, p1[2] + sz), (p0[0] + sx, p0[1] + sy, p0[2] + sz), col)

    def arrays(self):
        if not self.p:
            return None
        pos = np.asarray(self.p, np.float32)
        t = pos.reshape(-1, 3, 3)
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
        k = np.maximum(gl3d._shade(n), gl3d._shade(-n))                  # lit from either side (wires, mesh)
        col = np.repeat(np.minimum(255, (np.asarray(self.c, np.float32) * k[:, None]).astype(np.int32)), 3, 0)
        rgba = np.empty((len(pos), 4), np.uint8)
        rgba[:, :3] = np.clip(col, 0, 255)
        rgba[:, 3] = 255
        return pos, np.zeros((len(pos), 2), np.float32), rgba

    def model(self):
        arrays = self.arrays()
        return gl3d.object_detail(gl3d.make_model(*arrays), "concrete") if arrays is not None else None


def _gy(w, x, y):
    return w.ground_y(x, y)


def _fence(B, w, f, army):
    ax, ay, bx, by, H, barbed = f
    L = math.hypot(bx - ax, by - ay)
    if L < 0.05:
        return
    n = max(1, int(math.ceil(L / 3.0)))
    h = math.atan2(by - ay, bx - ax)
    post = (58, 68, 42) if army else (64, 72, 92)
    wire = (132, 136, 128) if army else (86, 96, 118)
    nx, ny = -math.sin(h), math.cos(h)
    for k in range(n + 1):
        x, y = ax + (bx - ax) * k / n, ay + (by - ay) * k / n
        g = _gy(w, x, y)
        B.box(x, g, y, h, 0.12, 0.12, H + (0.35 if barbed else 0.1), post)
        if barbed:                                                     # outrigger arm with three strands
            B.line((x, g + H + 0.3, y), (x + nx * 0.45, g + H + 0.7, y + ny * 0.45), 0.05, post)
    for k in range(n):
        x0, y0 = ax + (bx - ax) * k / n, ay + (by - ay) * k / n
        x1, y1 = ax + (bx - ax) * (k + 1) / n, ay + (by - ay) * (k + 1) / n
        g0, g1 = _gy(w, x0, y0), _gy(w, x1, y1)
        B.line((x0, g0 + H, y0), (x1, g1 + H, y1), 0.07, post)                 # top rail
        B.line((x0, g0 + 0.15, y0), (x1, g1 + 0.15, y1), 0.05, post)
        if army:                                                       # chain-link: a coarse wire grid
            for j in range(1, 5):
                t = j / 5.0
                B.line((x0, g0 + H * t, y0), (x1, g1 + H * t, y1), 0.025, wire)
            m = 6
            for j in range(m + 1):
                t = j / m
                xx, yy, gg = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, g0 + (g1 - g0) * t
                B.line((xx, gg + 0.15, yy), (xx, gg + H, yy), 0.025, wire)
        else:                                                          # steel bars
            m = max(2, int(math.hypot(x1 - x0, y1 - y0) / 0.28))
            for j in range(1, m):
                t = j / m
                xx, yy, gg = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, g0 + (g1 - g0) * t
                B.line((xx, gg + 0.15, yy), (xx, gg + H, yy), 0.035, wire)
        if barbed:                                                     # concertina coil on top, strands on the arm
            seg = math.hypot(x1 - x0, y1 - y0)
            turns = max(2, int(seg / 0.75))
            pts = []
            for j in range(turns * 4 + 1):
                t = j / (turns * 4)
                a = j * math.pi / 2
                cx, cy, gg = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, g0 + (g1 - g0) * t
                pts.append((cx + nx * 0.28 * math.cos(a), gg + H + 0.35 + 0.28 * math.sin(a), cy + ny * 0.28 * math.cos(a)))
            for p, q in zip(pts, pts[1:]):
                B.line(p, q, 0.022, (176, 178, 182))
            for s in (0.45, 0.58, 0.7):
                B.line((x0 + nx * (s - 0.25) * 1.6, g0 + H + s, y0 + ny * (s - 0.25) * 1.6),
                       (x1 + nx * (s - 0.25) * 1.6, g1 + H + s, y1 + ny * (s - 0.25) * 1.6), 0.02, (150, 152, 156))


def _booth(B, w, x, y, h, army):
    g = _gy(w, x, y)
    if army:
        B.box(x, g, y, h, 2.0, 2.0, 2.5, (78, 92, 52), camo=True)
        B.box(x, g + 2.5, y, h, 2.4, 2.4, 0.18, (52, 62, 36))
        for s in (-1, 1):                                              # sandbag walls round it
            hx, hy = x + math.cos(h + math.pi / 2) * s * 1.55, y + math.sin(h + math.pi / 2) * s * 1.55
            for k in range(3):
                B.box(hx, g + k * 0.3, hy, h + 0.04 * k, 2.6, 0.55, 0.3, (178, 162, 120) if k % 2 else (164, 150, 110))
    else:
        B.box(x, g, y, h, 2.0, 2.0, 2.6, (236, 236, 240))
        B.box(x, g + 1.0, y, h, 2.02, 2.02, 0.9, (40, 52, 64))         # windows all round
        B.box(x, g + 2.0, y, h, 2.04, 2.04, 0.25, (30, 60, 160))        # blue band
        B.box(x, g + 2.6, y, h, 2.4, 2.4, 0.14, (60, 66, 80))


def _gate(B, w, gate, army, sign_h):
    x, y, along, gw, onx, ony = gate
    g = _gy(w, x, y)
    ux, uy = math.cos(along), math.sin(along)
    for s in (-1, 1):
        px, py = x + ux * s * (gw / 2 + 0.3), y + uy * s * (gw / 2 + 0.3)
        if army:
            B.box(px, _gy(w, px, py), py, along, 0.6, 0.6, sign_h + 1.6, (82, 94, 58), camo=True)
        else:
            B.box(px, _gy(w, px, py), py, along, 0.6, 0.6, sign_h + 1.6, (230, 232, 236))
            B.box(px, _gy(w, px, py) + sign_h + 1.2, py, along, 0.64, 0.64, 0.3, (30, 60, 160))
    # sign board between the pillars (the textures are drawn on both faces by the renderer)
    B.box(x, g + sign_h - 0.75, y, along, gw * 0.86, 0.14, 1.5, (40, 44, 40) if army else (24, 40, 110))
    # raised boom barrier: post beside the opening, red / white striped arm pointing up
    bx, by = x - onx * 0.8 - ux * (gw / 2 - 0.2), y - ony * 0.8 - uy * (gw / 2 - 0.2)
    gb = _gy(w, bx, by)
    B.box(bx, gb, by, along, 0.4, 0.4, 1.1, (220, 220, 40) if army else (230, 230, 230))
    for k in range(6):
        y0, y1 = gb + 1.1 + k * 0.7, gb + 1.1 + (k + 1) * 0.7
        B.line((bx + ux * 0.03 * k, y0, by + uy * 0.03 * k), (bx + ux * 0.03 * (k + 1), y1, by + uy * 0.03 * (k + 1)), 0.12,
               (210, 30, 30) if k % 2 == 0 else (240, 240, 240))
    # flag pole with the national flag
    fx, fy = x - onx * 2.5 + ux * (gw / 2 + 4.0), y - ony * 2.5 + uy * (gw / 2 + 4.0)
    gf = _gy(w, fx, fy)
    B.line((fx, gf, fy), (fx, gf + 7.5, fy), 0.1, (200, 200, 204))
    fl = [(fx + ux * 0.05, gf + 7.4, fy + uy * 0.05), (fx + ux * 1.9, gf + 7.4, fy + uy * 1.9),
          (fx + ux * 1.9, gf + 6.4, fy + uy * 1.9), (fx + ux * 0.05, gf + 6.4, fy + uy * 0.05)]
    B.quad(*fl, (206, 26, 30))
    _flag_sun(B, fx, fy, ux, uy, 0.05, 1.9, gf + 6.4, gf + 7.4)


def _flag_sun(B, fx, fy, ux, uy, s0, s1, t0, t1):
    """The sun on the flag (s along it from the pole, t up): eight rays widening out to the edges and a disc, on both faces."""
    gold = (252, 214, 30)
    cs, ct = (s0 + s1) / 2, (t0 + t1) / 2
    for side in (0.012, -0.012):                                       # just off the cloth, front and back
        nx, ny = -uy * side, ux * side

        def P(s, t):
            return (fx + ux * s + nx, t, fy + uy * s + ny)

        def put(*q):
            B.tri(*q, gold)
            B.tri(q[0], q[2], q[1], gold)                              # both windings: seen from either side
        w = 0.11 * (t1 - t0)                                           # half the width where a ray meets the edge
        ends = [((s1, ct - w), (s1, ct + w)), ((s0, ct - w), (s0, ct + w)),           # the 4 to the edges' middles
                ((cs - w * 1.6, t1), (cs + w * 1.6, t1)), ((cs - w * 1.6, t0), (cs + w * 1.6, t0))]
        for es, et in ((s0, t0), (s0, t1), (s1, t0), (s1, t1)):        # the 4 to the corners, cut by the two edges
            ends.append(((es - math.copysign(w * 2.2, es - cs), et), (es, et - math.copysign(w * 1.2, et - ct))))
        for (sa, ta), (sb, tb) in ends:
            dx, dy = (sa + sb) / 2 - cs, (ta + tb) / 2 - ct
            n_ = math.hypot(dx, dy) or 1.0
            px, py = -dy / n_ * 0.02, dx / n_ * 0.02                    # narrow at the disc
            c0, c1 = P(cs + px, ct + py), P(cs - px, ct - py)
            put(c0, P(sa, ta), P(sb, tb))
            put(c0, P(sb, tb), c1)
        r = 0.16 * (t1 - t0)                                           # the disc
        for j in range(12):
            q0, q1 = j * math.pi / 6, (j + 1) * math.pi / 6
            put(P(cs, ct), P(cs + math.cos(q0) * r, ct + math.sin(q0) * r), P(cs + math.cos(q1) * r, ct + math.sin(q1) * r))


def _build_arrays(c, w):
    """Prepare a compound's static geometry in CELL-sized pieces without touching the GPU."""
    army = c.kind == "army"
    public = c.kind == "public"
    cells = {}

    def B(x, y):
        k = (int(x // CELL), int(y // CELL))
        if k not in cells:
            cells[k] = _B()
        return cells[k]
    for f in c.fence:
        _fence(B((f[0] + f[2]) / 2, (f[1] + f[3]) / 2), w, f, army)
    for x, y, h in c.booths:
        _booth(B(x, y), w, x, y, h, army)
    for g in c.gates:
        _gate(B(g[0], g[1]), w, g, army, 4.4 if army else 4.1)
    for x, y, z, h, wd, ht in c.signs[len(c.gates):]:                 # wall signs: a board on the wall
        b = B(x, y)
        board_col = (40, 44, 40) if army else (24, 56, 92) if public else (24, 40, 110)
        b.box(x - math.cos(h) * 0.02, z - 0.08, y - math.sin(h) * 0.02, h + math.pi / 2, wd + 0.16, 0.1, ht + 0.16, board_col)
    out = []
    for (kx, ky), b in cells.items():
        arrays = b.arrays()
        if arrays is not None:
            out.append((kx * CELL - 10, ky * CELL - 10, (kx + 1) * CELL + 10, (ky + 1) * CELL + 10, arrays))
    return out


def _upload(pieces, service_ui=None):
    out = []
    for *bounds, arrays in pieces:
        model = gl3d.object_detail(gl3d.make_model(*arrays), "concrete")
        if model is not None:
            out.append((*bounds, model))
        if service_ui is not None:
            service_ui()
    return out


def build(c, w):
    return _upload(_build_arrays(c, w))


def bunker_models():
    """(shell, roof) of the arch shelter in local space (x along the open axis, 14 m long, 6 m span): the roof (net and arch top)
    is drawn apart so it can be left out while the player is inside."""
    shell, roof = _B(), _B()
    L, R, T, k = 14.0, 3.0, 0.35, 14
    for i in range(k):
        a0, a1 = math.pi * i / k, math.pi * (i + 1) / k
        top = 0.25 < a0 < math.pi - 0.45
        b = roof if top else shell
        for r_, col in ((R + T, (150, 148, 140)), (R, (118, 116, 110))):
            p = [(-L / 2, r_ * math.sin(a0), r_ * math.cos(a0)), (L / 2, r_ * math.sin(a0), r_ * math.cos(a0)),
                 (L / 2, r_ * math.sin(a1), r_ * math.cos(a1)), (-L / 2, r_ * math.sin(a1), r_ * math.cos(a1))]
            b.quad(*p, col)
        for xe in (-L / 2, L / 2):                                     # the arch's front and back edges
            b.quad((xe, R * math.sin(a0), R * math.cos(a0)), (xe, (R + T) * math.sin(a0), (R + T) * math.cos(a0)),
                   (xe, (R + T) * math.sin(a1), (R + T) * math.cos(a1)), (xe, R * math.sin(a1), R * math.cos(a1)), (136, 134, 126))
        if top:                                                        # camouflage net draped over the top
            rn = R + T + 0.08
            for j in range(7):
                x0, x1 = -L / 2 - 0.3 + j * (L + 0.6) / 7, -L / 2 - 0.3 + (j + 1) * (L + 0.6) / 7
                q = ((x0 + x1) / 2, rn * math.sin((a0 + a1) / 2), rn * math.cos((a0 + a1) / 2))
                jj = gl3d._camo_n(q[0] * 1.3, q[1] * 2, q[2] * 1.3)
                col = (70, 84, 46) if jj < 0 else gl3d._CAMO[jj]
                roof.quad((x0, rn * math.sin(a0), rn * math.cos(a0)), (x1, rn * math.sin(a0), rn * math.cos(a0)),
                          (x1, rn * math.sin(a1), rn * math.cos(a1)), (x0, rn * math.sin(a1), rn * math.cos(a1)), col)
    for s in (-1, 1):                                                  # concrete footing and sandbag ends
        shell.box(0, -0.4, s * (R + T / 2), 0, L + 0.4, T + 0.4, 0.5, (140, 138, 130))
        for e in (-1, 1):
            for kk in range(3):
                shell.box(e * (L / 2 + 0.5), kk * 0.32, s * (R + 0.9), 0, 0.6, 1.6, 0.32, (178, 162, 120) if kk % 2 else (164, 150, 110))
    return shell.model(), roof.model()


# ---------------------------------------------------------------------------- sign textures
def _pil_font(size):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


def _sun(d, cx, cy, r, red=(206, 26, 30), gold=(252, 214, 30)):
    """The Macedonian flag's sun: eight widening rays and a disc."""
    for i in range(8):
        a = i * math.pi / 4
        w_ = 0.22
        d.polygon([(cx + math.cos(a - w_) * r * 0.25, cy + math.sin(a - w_) * r * 0.25), (cx + math.cos(a - w_ * 0.6) * r, cy + math.sin(a - w_ * 0.6) * r),
                   (cx + math.cos(a + w_ * 0.6) * r, cy + math.sin(a + w_ * 0.6) * r), (cx + math.cos(a + w_) * r * 0.25, cy + math.sin(a + w_) * r * 0.25)], fill=gold)
    d.ellipse((cx - r * 0.3, cy - r * 0.3, cx + r * 0.3, cy + r * 0.3), fill=gold, outline=red, width=max(1, int(r * 0.05)))


def _emblem(d, cx, cy, r, army):
    """Round badge: МВР (blue, white star) or АРМ (green, gold ring, the sun on red)."""
    if army:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(214, 176, 60))
        d.ellipse((cx - r * 0.9, cy - r * 0.9, cx + r * 0.9, cy + r * 0.9), fill=(52, 66, 36))
        d.ellipse((cx - r * 0.6, cy - r * 0.62, cx + r * 0.6, cy + r * 0.58), fill=(206, 26, 30))
        _sun(d, cx, cy - r * 0.02, r * 0.55)
        f = _pil_font(int(r * 0.34))
        t = "АРМ"
        tw = d.textlength(t, font=f)
        d.text((cx - tw / 2, cy + r * 0.56), t, font=f, fill=(250, 226, 120))
    else:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(236, 236, 240))
        d.ellipse((cx - r * 0.9, cy - r * 0.9, cx + r * 0.9, cy + r * 0.9), fill=(22, 46, 130))
        pts = []                                                       # gold six-pointed star
        for i in range(12):
            a = -math.pi / 2 + i * math.pi / 6
            rr = r * (0.5 if i % 2 == 0 else 0.25)
            pts.append((cx + math.cos(a) * rr, cy - r * 0.12 + math.sin(a) * rr))
        d.polygon(pts, fill=(240, 196, 50))
        f = _pil_font(int(r * 0.36))
        t = "МВР"
        tw = d.textlength(t, font=f)
        d.text((cx - tw / 2, cy + r * 0.4), t, font=f, fill=(255, 255, 255))


def _service_mark(d, cx, cy, r, service):
    """A medical cross or open book on a blue public-service seal."""
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(242, 242, 238), outline=(22, 72, 140), width=max(2, int(r * 0.08)))
    if service in ("hospital", "clinic"):
        d.rounded_rectangle((cx - r * 0.6, cy - r * 0.6, cx + r * 0.6, cy + r * 0.6), radius=int(r * 0.12), fill=(190, 32, 42))
        d.rectangle((cx - r * 0.15, cy - r * 0.46, cx + r * 0.15, cy + r * 0.46), fill=(255, 255, 255))
        d.rectangle((cx - r * 0.46, cy - r * 0.15, cx + r * 0.46, cy + r * 0.15), fill=(255, 255, 255))
    else:
        d.polygon(((cx - r * 0.65, cy - r * 0.42), (cx, cy - r * 0.28), (cx + r * 0.65, cy - r * 0.42),
                   (cx + r * 0.65, cy + r * 0.48), (cx, cy + r * 0.3), (cx - r * 0.65, cy + r * 0.48)), fill=(34, 88, 158))
        d.line((cx, cy - r * 0.28, cx, cy + r * 0.31), fill=(255, 255, 255), width=max(2, int(r * 0.05)))


def sign_image(c):
    """1024 x 256 board: emblem on the left, the words on the right."""
    from PIL import Image, ImageDraw
    army = c.kind == "army"
    public = c.kind == "public"
    W, H = 1024, 256
    im = Image.new("RGB", (W, H), (44, 56, 32) if army else (24, 58, 112) if public else (22, 46, 130))
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, W - 7, H - 7), outline=(214, 176, 60) if army else (240, 240, 244), width=8)
    if public:
        _service_mark(d, 140, 128, 104, c.service)
    else:
        _emblem(d, 140, 128, 104, army)
    if army:
        from ui import mk
        nm = mk((c.name or "").strip())
        low = nm.lower()
        if low.startswith("касарна"):
            nm = nm[len("касарна"):].strip()
        line1, line2 = ("КАСАРНА", nm or "АРМ") if (not c.name or low.startswith("касарна") or not nm) else (nm.upper(), "АРМ")
        if line1 != "КАСАРНА" and "КАСАРНА" not in line1:
            line1, line2 = "КАСАРНА", nm
        col1, col2 = (250, 226, 120), (236, 236, 226)
        sub = "Армија на Република Македонија"
    elif public:
        line1 = {"hospital": "БОЛНИЦА", "clinic": "КЛИНИКА", "school": "УЧИЛИШТЕ", "kindergarten": "ГРАДИНКА"}.get(c.service, "ЈАВНА УСТАНОВА")
        line2 = "ЈАВНО ЗДРАВСТВО" if c.service in ("hospital", "clinic") else "ОБРАЗОВАНИЕ"
        col1, col2 = (255, 255, 255), (236, 236, 240)
        sub = "ЈАВЕН ОБЈЕКТ · ВЛЕЗ СО ДОЗВОЛА"
    else:
        line1, line2 = "ПОЛИЦИЈА", "МВР"
        col1, col2 = (255, 255, 255), (236, 236, 240)
        sub = "Министерство за внатрешни работи"
    x0 = 270
    for size in (110, 96, 84, 72, 60):
        f1 = _pil_font(size)
        if d.textlength(line1, font=f1) < W - x0 - 30:
            break
    d.text((x0, 18), line1, font=f1, fill=col1)
    for size in (64, 56, 48, 40, 34, 28):
        f2 = _pil_font(size)
        if d.textlength(line2, font=f2) < W - x0 - 30:
            break
    d.text((x0, 136), line2, font=f2, fill=col2)
    f3 = _pil_font(26)
    d.text((x0, 208), sub, font=f3, fill=col2)
    return im


def emblem_image(army, service=None):
    """256 x 256 badge with a transparent corner (painted flat on the ground inside the gate)."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if service is None:
        _emblem(d, 128, 128, 124, army)
    else:
        _service_mark(d, 128, 128, 124, service)
    return im


def to_texture(im, mipmaps=True):
    arr = np.asarray(im.convert("RGBA"), np.uint8)
    rgba = np.ascontiguousarray(arr)
    img = rl.Image(rl.ffi.from_buffer(rgba), arr.shape[1], arr.shape[0], 1, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
    t = rl.load_texture_from_image(img)
    if mipmaps:
        rl.gen_texture_mipmaps(t)
        rl.set_texture_filter(t, rl.TEXTURE_FILTER_TRILINEAR)
    else:
        rl.set_texture_filter(t, rl.TEXTURE_FILTER_BILINEAR)
    rl.set_texture_wrap(t, rl.TEXTURE_WRAP_CLAMP)
    return t, rgba


def board(tex, x, y, z, h, wd, ht, off):
    """A vertical textured quad facing heading h (both faces readable)."""
    nx, ny = math.cos(h), math.sin(h)
    ux, uy = ny, -nx                                                   # right along the board, as seen from the front (y is south)
    rl.rl_set_texture(tex.id)
    rl.rl_begin(rl.RL_QUADS)
    rl.rl_color4ub(255, 255, 255, 255)
    for s in (1, -1):                                                  # front, then back (mirrored so it reads right)
        bx, by = x + nx * off * s, y + ny * off * s
        k = 1 if s > 0 else -1
        a = (bx - ux * wd / 2 * k, by - uy * wd / 2 * k)
        b = (bx + ux * wd / 2 * k, by + uy * wd / 2 * k)
        rl.rl_tex_coord2f(0.0, 0.0); rl.rl_vertex3f(a[0], z + ht, a[1])
        rl.rl_tex_coord2f(0.0, 1.0); rl.rl_vertex3f(a[0], z, a[1])
        rl.rl_tex_coord2f(1.0, 1.0); rl.rl_vertex3f(b[0], z, b[1])
        rl.rl_tex_coord2f(1.0, 0.0); rl.rl_vertex3f(b[0], z + ht, b[1])
    rl.rl_end()
    rl.rl_set_texture(0)


def flat(tex, x, y, z, size, h):
    """A textured square lying on the ground, its top towards heading h."""
    ux, uy = math.cos(h), math.sin(h)
    vx, vy = -uy, ux
    s = size / 2
    rl.rl_set_texture(tex.id)
    rl.rl_begin(rl.RL_QUADS)
    rl.rl_color4ub(255, 255, 255, 255)
    for (tu, tv), (a, b) in (((0, 0), (1, -1)), ((0, 1), (-1, -1)), ((1, 1), (-1, 1)), ((1, 0), (1, 1))):
        rl.rl_tex_coord2f(tu, tv)
        rl.rl_vertex3f(x + ux * a * s + vx * b * s, z, y + uy * a * s + vy * b * s)
    rl.rl_end()
    rl.rl_set_texture(0)


class Art:
    """Per-renderer cache of the compound models and textures; draw() is called from Renderer._actors."""

    def __init__(self):
        self.cells = {}
        self.tex = {}
        self.bunker = None
        self.keep = []
        self._sign_jobs = {}
        self._sign_ex = None
        self._sign_frame = -1

    def _sign(self, c):
        cid = id(c)
        t = self.tex.get(cid)
        if t is not None:
            return t
        job = self._sign_jobs.get(cid)
        if job is None:
            if self._sign_ex is None:
                from concurrent.futures import ThreadPoolExecutor
                self._sign_ex = ThreadPoolExecutor(1, "compound-sign")
            self._sign_jobs[cid] = self._sign_ex.submit(lambda c_=c: np.ascontiguousarray(np.asarray(sign_image(c_).convert("RGBA"), np.uint8)))
            return None
        if not job.done():
            return None
        frame = getattr(self, "_draw_frame", 0)
        if self._sign_frame == frame:
            return None
        self._sign_frame = frame
        del self._sign_jobs[cid]
        arr = job.result()
        img = rl.Image(rl.ffi.from_buffer(arr), arr.shape[1], arr.shape[0], 1, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
        t = rl.load_texture_from_image(img)
        rl.set_texture_filter(t, rl.TEXTURE_FILTER_BILINEAR)
        rl.set_texture_wrap(t, rl.TEXTURE_WRAP_CLAMP)
        self.keep.append(arr)
        self.tex[cid] = t
        return t

    def _emb(self, c):
        service = c.service if c.kind == "public" else None
        key = ("emb", c.kind, service)
        t = self.tex.get(key)
        if t is None:
            t, buf = to_texture(emblem_image(c.kind == "army", service), mipmaps=False)
            self.keep.append(buf)
            self.tex[key] = t
        return t

    def prepare(self, cmp, w, progress, loading):
        """Geometry of every compound (saved between starts); the ones nearest the centre go to the GPU now, the others when first seen."""
        ordered = sorted(cmp.list, key=lambda c: (c.bb[0] + c.bb[2]) ** 2 + (c.bb[1] + c.bb[3]) ** 2)
        near = min(20, len(ordered))

        def build():
            code = [v for _, v in sorted(globals().items()) if getattr(v, "__module__", None) == __name__ and v is not Art]
            shape = [(c.kind, c.name, [getattr(c, f, None) for f in compounds._FIELDS]) for c in ordered]
            return startcache.cached(w, "yards", code, lambda: [_build_arrays(c, w) for c in ordered],
                                     hashlib.sha1(repr(shape).encode()).hexdigest())
        self._bg_ready = {}
        for i, (c, pieces) in enumerate(zip(ordered, loading(build)), 1):
            if i <= near:
                self.cells[id(c)] = (c.ver, _upload(pieces))
                progress(i / near)
            else:
                self._bg_ready[id(c)] = (c.ver, pieces)
        # Pre-upload the small static emblem set outside any 3D render pass so _emb never flushes an active FBO.
        seen_emb = set()
        for c in ordered:
            service = c.service if c.kind == "public" else None
            key = ("emb", c.kind, service)
            if key not in seen_emb and key not in self.tex:
                seen_emb.add(key)
                t, buf = to_texture(emblem_image(c.kind == "army", service), mipmaps=True)
                self.keep.append(buf)
                self.tex[key] = t

    def draw(self, cmp, sim, w, inr, fx, fy, rect=None):
        """inr(x, y, pad) -> on screen."""
        self._draw_frame = getattr(self, "_draw_frame", 0) + 1
        rx0 = ry0 = rx1 = ry1 = 0.0
        has_rect = rect is not None
        if has_rect:
            rx0, ry0, rx1, ry1 = rect[0] - 26.0, rect[1] - 26.0, rect[2] + 26.0, rect[3] + 26.0
        for c in cmp.list:
            x0, y0, x1, y1 = c.bb
            if has_rect and (x1 < rx0 or x0 > rx1 or y1 < ry0 or y0 > ry1):
                continue
            if not inr((x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0) / 2 + 20):
                continue
            got = self.cells.get(id(c))
            if got is None or got[0] != c.ver:                         # a rammed fence: rebuild that compound's geometry
                if got is not None:
                    for *_bb, m in got[1]:
                        gl3d.free_model(m)
                bg = getattr(self, "_bg_ready", {}).pop(id(c), None)
                if bg is not None and bg[0] == c.ver:
                    got = self.cells[id(c)] = (c.ver, _upload(bg[1]))
                else:
                    got = self.cells[id(c)] = (c.ver, build(c, w))
            pieces = got[1]
            for a, b, c2, d, m in pieces:
                if inr((a + c2) / 2, (b + d) / 2, (c2 - a) / 2 + 10):
                    rl.draw_model(m, rl.Vector3(0, 0, 0), 1.0, rl.WHITE)
            if c.bunkers:
                if self.bunker is None:
                    self.bunker = bunker_models()
                shell, roof = self.bunker
                for bx, by, h in c.bunkers:
                    if not inr(bx, by, 10):
                        continue
                    g = w.ground_y(bx, by)
                    for m, part in ((shell, 0), (roof, 1)):
                        if m is None:
                            continue
                        if part == 1:                                  # the player under the arch: no roof, so you can see in
                            lx, ly = (fx - bx) * math.cos(h) + (fy - by) * math.sin(h), -(fx - bx) * math.sin(h) + (fy - by) * math.cos(h)
                            if abs(lx) < 8.5 and abs(ly) < 4.0:
                                continue
                        rl.draw_model_ex(m, rl.Vector3(bx, g, by), rl.Vector3(0, 1, 0), -math.degrees(h), rl.Vector3(1, 1, 1), rl.WHITE)
            tex = self._sign(c)
            if tex is not None:
                for i, (x, y, z, h, wd, ht) in enumerate(c.signs):
                    if inr(x, y, 8):
                        if i < len(c.gates):                               # over the gate, on the board between the pillars
                            gx, gy = c.gates[i][0], c.gates[i][1]
                            board(tex, gx, gy, z, h, wd, ht, 0.09)
                        else:
                            board(tex, x, y, z, h, wd, wd / 4.0, 0.08)
            et = self._emb(c)
            for x, y, size, h in c.flat:
                if inr(x, y, size):
                    flat(et, x, y, w.ground_y(x, y) + 0.09, size, h)
