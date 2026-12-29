"""What floats down the Vardar (riverlife.py): 152 things, each built from a few parts around its own waterline (y = 0, x ahead).

THINGS: key -> Thing.  `make(b)` adds the parts to a Build; `size` is half its length on the water, `sit` how readily it tips on the
waves and `crew` the people on board (vehicles.PED_IDS name, x, y, z, heading, pose)."""
import math
from dataclasses import dataclass, field

import numpy as np

WOOD, DARKWOOD, STEEL, WHITE, RUST = (140, 104, 66), (92, 64, 40), (150, 153, 156), (222, 222, 216), (124, 74, 46)
BLACK, RED, BLUE, GREEN, YELLOW, ORANGE = (28, 28, 30), (176, 38, 34), (40, 82, 150), (52, 112, 58), (222, 178, 44), (214, 112, 34)
GREY, CREAM, PINK, STRAW, BROWN, SKY = (118, 120, 122), (222, 208, 172), (222, 128, 150), (198, 166, 90), (106, 74, 48), (120, 176, 206)
CLAY, GOLD, BRONZE = (170, 92, 58), (196, 156, 64), (104, 84, 52)


def _turn(yaw=0., pitch=0., roll=0.):
    """Degrees: about y, then z (nose up), then x."""
    a, b, c = (math.radians(v) for v in (yaw, pitch, roll))
    ry = np.array([(math.cos(a), 0, math.sin(a)), (0, 1, 0), (-math.sin(a), 0, math.cos(a))])
    rz = np.array([(math.cos(b), -math.sin(b), 0), (math.sin(b), math.cos(b), 0), (0, 0, 1)])
    rx = np.array([(1, 0, 0), (0, math.cos(c), -math.sin(c)), (0, math.sin(c), math.cos(c))])
    return ry @ rz @ rx


class Build:
    def __init__(self, seed=0):
        self.pos, self.nor, self.col = [], [], []
        self.rng = np.random.default_rng(seed)
        self.at = np.zeros(3), np.eye(3)

    def move(self, x=0., y=0., z=0., yaw=0., pitch=0., roll=0.):
        """All following parts stand here."""
        self.at = np.array([x, y, z], float), _turn(yaw, pitch, roll)
        return self

    def _add(self, p, n, col):
        o, r = self.at
        p, n = np.asarray(p, float).reshape(-1, 3) @ r.T + o, np.asarray(n, float).reshape(-1, 3) @ r.T
        c = np.broadcast_to(np.asarray(col, float), p.shape)
        self.pos.append(p)
        self.nor.append(n)
        self.col.append(c)

    def box(self, x, y, z, l, h, w, col, yaw=0., pitch=0., roll=0., bevel=None):
        """Centre, length, height, width; the edges are rounded off."""
        half = np.array([l, h, w]) / 2
        b = min(half.min() * .45, .025) if bevel is None else min(bevel, half.min() * .95)
        r = _turn(yaw, pitch, roll)
        tri, nor = [], []

        def quad(q, n):
            q = np.array(q)
            if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), n) < 0:
                q = q[::-1]
            tri.extend(q[[0, 1, 2, 0, 2, 3]])
            nor.extend([n] * 6)
        for a in range(3):
            i, j = (a + 1) % 3, (a + 2) % 3
            for s in (-1, 1):
                q = np.zeros((4, 3))
                q[:, a] = s * half[a]
                q[:, i] = np.array([-1, 1, 1, -1]) * (half[i] - b)
                q[:, j] = np.array([-1, -1, 1, 1]) * (half[j] - b)
                n = np.zeros(3)
                n[a] = s
                quad(q, n)
                for t in (-1, 1):                              # the bevel between this face and its neighbour along axis j
                    q = np.zeros((4, 3))
                    q[:, a] = s * np.array([half[a], half[a], half[a] - b, half[a] - b])
                    q[:, i] = t * np.array([half[i] - b, half[i] - b, half[i], half[i]])
                    q[:, j] = np.array([-1, 1, 1, -1]) * (half[j] - b)
                    n = np.zeros(3)
                    n[a], n[i] = s * .7071, t * .7071
                    quad(q, n)
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    s = np.array([sx, sy, sz])
                    q = np.array([s * (half - b * (1 - e)) for e in np.eye(3)])
                    n = s / math.sqrt(3)
                    if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), n) < 0:
                        q = q[::-1]
                    tri.extend(q)
                    nor.extend([n] * 3)
        self._add(np.array(tri) @ r.T + (x, y, z), np.array(nor) @ r.T, col)
        return self

    def tube(self, points, radii, col, n=10, flat=1., close=True):
        """A round body along points; flat = height of the section over its width."""
        p = np.asarray(points, float)
        rad = np.broadcast_to(np.asarray(radii, float), len(p))
        way = np.gradient(p, axis=0)
        way /= np.maximum(np.linalg.norm(way, axis=1), 1e-9)[:, None]
        ref = np.eye(3)[[2, 1, 0]][abs(way[:, ::-1]).max(0).argmin()]      # the axis that no part of it runs along
        ang = np.arange(n + 1) / n * math.tau
        rings, nors = [], []
        for c, t, r in zip(p, way, rad):
            u = np.cross(t, ref)
            u /= max(np.linalg.norm(u), 1e-9)
            v = np.cross(t, u)
            d = np.outer(np.cos(ang) * flat, u) + np.outer(np.sin(ang), v)
            m = np.outer(np.cos(ang) / max(flat, .05), u) + np.outer(np.sin(ang), v)
            rings.append(c + d * r)
            nors.append(m / np.linalg.norm(m, axis=1)[:, None])
        R, M = np.array(rings), np.array(nors)
        slant = np.gradient(rad) / np.maximum(np.linalg.norm(np.gradient(p, axis=0), axis=1), 1e-6)
        M = M - slant[:, None, None] * way[:, None, :]
        M /= np.linalg.norm(M, axis=2)[..., None]
        i, j = (a.ravel() for a in np.mgrid[0:len(p) - 1, 0:n])
        idx = np.stack([(i, j), (i + 1, j), (i + 1, j + 1), (i, j), (i + 1, j + 1), (i, j + 1)], 0)      # 6, 2, k
        q, m = R[idx[:, 0], idx[:, 1]].transpose(1, 0, 2).reshape(-1, 3), M[idx[:, 0], idx[:, 1]].transpose(1, 0, 2).reshape(-1, 3)
        self._add(*_facing(q, m), col)
        if close:
            for ring, c, t in ((R[0], p[0], -way[0]), (R[-1], p[-1], way[-1])):
                q = np.stack([np.repeat(c[None], n, 0), ring[:-1], ring[1:]], 1).reshape(-1, 3)
                self._add(*_facing(q, np.repeat(t[None], len(q), 0)), col)
        return self

    def ball(self, x, y, z, rx, ry, rz, col, n=12, yaw=0., pitch=0., half=0.):
        """An ellipsoid; half > 0 keeps the part above that share of its height (bowls and domes)."""
        lo = math.asin(max(-1., min(1., half))) if half else -math.pi / 2
        a = np.linspace(lo, math.pi / 2, max(4, n // 2 + 1))
        b = np.arange(n + 1) / n * math.tau
        A, B = np.meshgrid(a, b, indexing="ij")
        unit = np.stack([np.cos(A) * np.cos(B), np.sin(A), np.cos(A) * np.sin(B)], -1)
        i, j = (v.ravel() for v in np.mgrid[0:len(a) - 1, 0:n])
        q = unit[np.stack([i, i + 1, i + 1, i, i + 1, i], 1), np.stack([j, j, j + 1, j, j + 1, j + 1], 1)].reshape(-1, 3)
        m = q / (rx, ry, rz)
        m /= np.linalg.norm(m, axis=1)[:, None]
        r = _turn(yaw, pitch)
        p, m = _facing(q * (rx, ry, rz), m)
        self._add(p @ r.T + (x, y, z), m @ r.T, col)
        return self

    def bowl(self, x, y, z, rx, ry, rz, col, inner=None, thick=.03, n=18):
        """An open basin: its rim is at y, it hangs ry below."""
        a, b = np.meshgrid(np.linspace(-math.pi / 2, 0., 7), np.arange(n + 1) / n * math.tau, indexing="ij")
        for sign, t, c in ((1, 0., col), (-1, thick, inner or col)):
            r = np.array([rx - t, ry - t, rz - t])
            unit = np.stack([np.cos(a) * np.cos(b), np.sin(a), np.cos(a) * np.sin(b)], -1)
            i, j = (v.ravel() for v in np.mgrid[0:6, 0:n])
            q = unit[np.stack([i, i + 1, i + 1, i, i + 1, i], 1), np.stack([j, j, j + 1, j, j + 1, j + 1], 1)].reshape(-1, 3)
            m = q / r
            m /= np.linalg.norm(m, axis=1)[:, None]
            q = q * r + (x, y, z)
            if sign < 0:
                q[:, 1] = np.maximum(q[:, 1], min(.08, y - .02))        # its floor lies over the river
            self._add(*_facing(q, m * sign), c)
        rim = np.column_stack([np.cos(b[0]) * (rx - thick / 2), np.zeros(n + 1), np.sin(b[0]) * (rz - thick / 2)]) + (x, y, z)
        return self.tube(rim, thick * .7, col, 6, close=False)

    def rod(self, a, b, r, col, n=6):
        return self.tube((a, b), (r, r), col, n)

    def can(self, x, y, z, r, h, col, axis="y", n=14, top=None):
        """An upright (or lying) cylinder with its middle at x, y, z."""
        d = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axis]
        e = np.array(d) * h / 2
        c = np.array([x, y, z], float)
        self.tube((c - e, c + e), (r, r), col, n)
        if top is not None:
            self.tube((c + e, c + e * 1.02), (r * .86, r * .86), top, n)
        return self

    def ring(self, x, y, z, r, thick, col, flat=1., n=18, m=8, pitch=0., roll=0.):
        """A torus that lies on the water."""
        a = np.arange(n + 1) / n * math.tau
        pts = np.column_stack([np.cos(a) * r, np.zeros(n + 1), np.sin(a) * r]) @ _turn(0, pitch, roll).T + (x, y, z)
        u = np.column_stack([np.cos(a), np.zeros(n + 1), np.sin(a)]) @ _turn(0, pitch, roll).T
        up = _turn(0, pitch, roll) @ np.array([0, 1., 0])
        b = np.arange(m + 1) / m * math.tau
        R = pts[:, None] + thick * (np.cos(b)[None, :, None] * u[:, None] + flat * np.sin(b)[None, :, None] * up)
        M = np.cos(b)[None, :, None] * u[:, None] + np.sin(b)[None, :, None] * up
        i, j = (v.ravel() for v in np.mgrid[0:n, 0:m])
        I, J = np.stack([i, i + 1, i + 1, i, i + 1, i], 1), np.stack([j, j, j + 1, j, j + 1, j + 1], 1)
        self._add(*_facing(R[I, J].reshape(-1, 3), M[I, J].reshape(-1, 3)), col)
        return self

    def sheet(self, l, w, y, col, wave=.05, stripes=None, n=(18, 8), x=0., z=0., thick=.02):
        """Cloth or a carpet lying on the water; stripes = colours across its length."""
        u, v = np.meshgrid(np.linspace(-.5, .5, n[0] + 1), np.linspace(-.5, .5, n[1] + 1), indexing="ij")
        h = y + wave * (np.sin(u * 9. + 1.) + .6 * np.sin(v * 7. + u * 5.))
        P = np.stack([u * l + x, h, v * w + z], -1)
        d = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))
        d /= np.linalg.norm(d, axis=2)[..., None]
        i, j = (a.ravel() for a in np.mgrid[0:n[0], 0:n[1]])
        I, J = np.stack([i, i + 1, i + 1, i, i + 1, i], 1), np.stack([j, j, j + 1, j, j + 1, j + 1], 1)
        c = np.asarray(col, float) if stripes is None else np.asarray(stripes, float)[
            ((np.minimum(i, n[0] - 1 - i) + 2 * np.minimum(j, n[1] - 1 - j)) % len(stripes))].repeat(6, 0)
        q, m = P[I, J].reshape(-1, 3), d[I, J].reshape(-1, 3)
        q1, m1 = _facing(q, m)
        self._add(q1, m1, c)
        q2, m2 = _facing(q - (0, thick, 0), -m)
        self._add(q2, m2, c)
        return self

    def arrays(self):
        """-> position, normal, colour; uneven wear, and everything near the water is dark and wet."""
        p, n, c = (np.concatenate(a) for a in (self.pos, self.nor, self.col))
        grain = np.sin(p @ (7.1, 3.3, 5.7)) * np.sin(p @ (-3.9, 6.1, 8.3))
        wet = np.clip((.07 - p[:, 1]) / .10, 0., 1.)
        c = c * (1. + .06 * grain)[:, None] * (1. - .42 * wet)[:, None]
        return p.astype(np.float32), n.astype(np.float32), np.column_stack([np.clip(c, 0, 255), np.full(len(c), 255.)]).astype(np.uint8)


def _facing(p, n):
    """Triangles wound so that they face the way of their normals."""
    t, m = p.reshape(-1, 3, 3).copy(), n.reshape(-1, 3, 3).copy()
    back = (np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]) * m.sum(1)).sum(1) < 0
    t[back], m[back] = t[back][:, ::-1], m[back][:, ::-1]
    return t.reshape(-1, 3), m.reshape(-1, 3)


@dataclass
class Thing:
    make: object
    size: float = .5
    kind: str = "junk"                                        # junk, odd (rarer), show (somebody on board)
    sit: float = 1.                                           # how much it rocks
    role: str = "paint"
    crew: tuple = ()
    says: tuple = ()


THINGS = {}


def thing(size=.5, kind="junk", sit=1., role="paint", crew=(), says=()):
    def add(fn):
        THINGS[fn.__name__] = Thing(fn, size, kind, sit, role, crew, says)
        return fn
    return add


# ------------------------------------------------------------------ parts that come back
def raft(b, l=3.4, w=2.2, y=.12):
    """Logs, cross-beams and rope."""
    n = max(4, round(w / .3))
    for i in range(n):
        z = (i + .5) / n * w - w / 2
        c = np.array(WOOD) * b.rng.uniform(.8, 1.1)
        e = b.rng.uniform(-.1, .1, 2)
        b.tube([(-l / 2 + e[0], y - .10, z), (0, y - .08, z), (l / 2 + e[1], y - .10, z)], (.14, .15, .13), c, 8)
    for x in (-l * .36, 0., l * .36):
        b.box(x, y + .09, 0, .16, .06, w * .98, DARKWOOD)
    for x in (-l * .36, l * .36):
        for z in (-w * .38, w * .38):
            b.ring(x, y + .06, z, .12, .022, STRAW, n=8, m=5)


def pallet(b, y=.05, l=1.2, w=1.):
    for z in np.linspace(-w / 2 + .06, w / 2 - .06, 6):
        b.box(0, y + .05, z, l, .022, .10, np.array(WOOD) * b.rng.uniform(.85, 1.1))
    for x in (-l / 2 + .06, 0, l / 2 - .06):
        b.box(x, y - .01, 0, .10, .09, w, DARKWOOD)


def legs4(b, l, w, top, y0, r, col, body=1.):
    for x in (-l, l):
        for z in (-w, w):
            b.tube([(x, top, z), (x + .03, (top + y0) / 2, z), (x, y0, z)], (r * 1.5, r * .9, r), col, 7)


def beast(b, col, h=1.45, l=1.5, girth=.34, neck=.75, mane=None, head=.5, y=.2, spots=None, tail=None, ears=.09, snout=None, legs=None):
    """A four-legged animal that stands on y: shoulder height, length of the trunk, half its width."""
    back = y + h - girth
    half = l / 2
    b.tube([(-half - .10, back + .02, 0), (-half + .08, back + .05, 0), (-half * .4, back - .02, 0), (half * .3, back - .03, 0), (half * .85, back + .06, 0), (half + .10, back + .10, 0)],
           (girth * .45, girth * .95, girth * 1.06, girth * 1.0, girth * .92, girth * .5), col, 12, 1.12)
    leg = legs or col
    for x in (-half * .82, half * .74):
        for z in (-girth * .55, girth * .55):
            b.tube([(x, back - girth * .4, z), (x + (.05 if x < 0 else 0), y + h * .32, z), (x - (.05 if x < 0 else 0), y + .10, z), (x + .02, y + .02, z)],
                   (girth * .46, girth * .23, girth * .17, girth * .24), leg, 8)
    nx, ny = half + neck * .55, back + neck * .72
    b.tube([(half * .8, back + .08, 0), (half + neck * .25, back + neck * .38, 0), (nx, ny, 0)], (girth * .72, girth * .50, girth * .40), col, 10, 1.25)
    b.tube([(nx - .04, ny + .05, 0), (nx + head * .35, ny - head * .06, 0), (nx + head * .85, ny - head * .34, 0), (nx + head, ny - head * .42, 0)],
           (girth * .40, girth * .42, girth * .26, girth * .22), snout or col, 10)
    for z in (-1, 1):
        b.tube([(nx, ny + girth * .34, z * girth * .22), (nx - .03, ny + girth * .34 + ears, z * girth * .34)], (.035, .008), col, 6)
        b.ball(nx + head * .30, ny + girth * .10, z * girth * .36, .022, .022, .016, (20, 16, 14), 6)
    if mane:
        for i in range(7):
            f = i / 6
            b.ball(half * .8 + (nx - half * .8) * f - .07, back + .2 + (ny - back) * f + .02, 0, .09, .13, .035, mane, 6)
    b.tube([(-half - .08, back + .08, 0), (-half - .22, back - .10, 0), (-half - .20, back - h * .42, 0)], (.045, .06, .03) if tail != "thin" else (.025, .015, .03), mane or col, 6)
    for i in range(spots[1] if spots else 0):
        a = b.rng.uniform(-half, half * .8), b.rng.uniform(-1, 1)
        b.ball(a[0], back + girth * .35 * math.cos(a[1]), girth * .86 * (1 if i % 2 else -1), .17, .13, girth * .26, spots[0], 8)


def bird(b, x, y, z, col, s=1., head=None, beak=ORANGE, comb=None, neck=.10, yaw=0.):
    o = b.at
    r = _turn(yaw)
    b.at = o[0] + o[1] @ np.array([x, y, z]), o[1] @ r
    b.tube([(-.20 * s, .15 * s, 0), (-.08 * s, .12 * s, 0), (.05 * s, .11 * s, 0), (.13 * s, .14 * s, 0)], (.02 * s, .085 * s, .10 * s, .05 * s), col, 9)
    b.tube([(.09 * s, .14 * s, 0), (.13 * s, (.18 + neck) * s, 0)], (.05 * s, .035 * s), head or col, 8)
    b.ball(.15 * s, (.20 + neck) * s, 0, .048 * s, .042 * s, .038 * s, head or col, 8)
    b.tube([(.185 * s, (.195 + neck) * s, 0), (.25 * s, (.185 + neck) * s, 0)], (.018 * s, .007 * s), beak, 6)
    if comb:
        b.box(.15 * s, (.255 + neck) * s, 0, .07 * s, .05 * s, .012 * s, comb)
        b.tube([(-.16 * s, .16 * s, 0), (-.25 * s, .30 * s, 0), (-.31 * s, .24 * s, 0)], (.03 * s, .045 * s, .012 * s), (30, 60, 50), 6)
    for e in (-.03, .03):
        b.rod((0, .04 * s, e * s), (0, -.02 * s, e * s), .007 * s, beak, 5)
    b.at = o


def cat(b, x, y, z, col, yaw=0.):
    o = b.at
    b.at = o[0] + o[1] @ np.array([x, y, z]), o[1] @ _turn(yaw)
    b.tube([(-.13, .06, 0), (-.05, .12, 0), (.05, .20, 0), (.08, .27, 0)], (.05, .085, .07, .045), col, 9)
    b.ball(.11, .32, 0, .055, .05, .05, col, 9)
    for s in (-1, 1):
        b.tube([(.10, .35, s * .03), (.10, .40, s * .035)], (.018, .003), col, 5)
        b.rod((.09, .18, s * .03), (.11, .01, s * .03), .018, col, 6)
    b.tube([(-.15, .05, 0), (-.22, .04, .08), (-.16, .04, .17)], (.022, .02, .014), col, 6)
    b.at = o


def dog(b, x, y, z, col, yaw=0., s=1.):
    o = b.at
    b.at = o[0] + o[1] @ np.array([x, y, z]), o[1] @ _turn(yaw)
    beast(b, col, .55 * s, .55 * s, .12 * s, .20 * s, None, .22 * s, 0., ears=.06)
    b.at = o


def screen(b, x, y, z, l, h, col=(24, 30, 34)):
    b.box(x, y, z, .02, h, l, col, bevel=.004)


# ------------------------------------------------------------------ out of the flat
@thing(.45, "odd", .8, says=("Машина за перење! Уште врти центрифуга.", "Некој си ја пере совеста во Вардар."))
def washing_machine(b):
    b.move(0, .18, 0, 0, 14, 8)
    b.box(0, .12, 0, .6, .84, .6, WHITE, bevel=.03)
    b.ring(.30, .12, 0, .19, .03, STEEL, pitch=90, n=20)
    b.can(.30, .12, 0, .17, .02, (50, 62, 72), "x", 18)
    b.box(.305, .46, 0, .02, .12, .54, (198, 200, 200))
    b.can(.32, .46, .17, .035, .03, GREY, "x")
    for z in (-.18, -.10, -.02):
        b.box(.318, .46, z, .012, .03, .05, BLACK)


@thing(.75, "odd", .7, says=("Фрижидер! Барем пивото ќе е ладно.",))
def fridge(b):
    b.move(0, .08, 0, 0, 0, 6)
    b.box(0, .02, 0, 1.6, .5, .58, (214, 216, 212), bevel=.04)
    b.box(.46, .285, 0, .62, .03, .56, WHITE)
    b.box(-.34, .285, 0, .92, .03, .56, WHITE)
    for x in (.20, .06):
        b.box(x, .315, .2, .10, .03, .03, STEEL)


@thing(.7, "odd", .8)
def freezer_chest(b):
    b.box(0, .12, 0, 1.2, .62, .62, WHITE, bevel=.04)
    b.box(0, .50, -.26, 1.18, .55, .05, WHITE, roll=-14)
    b.box(0, .425, 0, 1.08, .02, .5, (92, 108, 118))


@thing(.4, "junk", .8)
def stove(b):
    b.move(0, .06, 0, 0, 8, -10)
    b.box(0, .10, 0, .58, .74, .58, (206, 200, 184), bevel=.02)
    for x in (-.14, .14):
        for z in (-.14, .14):
            b.can(x, .48, z, .09, .02, BLACK)
    b.box(.295, .02, 0, .015, .38, .44, (40, 40, 42))
    b.rod((.33, .25, -.2), (.33, .25, .2), .012, STEEL)
    for z in (-.18, -.06, .06, .18):
        b.can(.30, .36, z, .022, .03, BLACK, "x", 8)


@thing(.55, "junk", 1.3, says=("Бојлер! Топла вода за сите.",))
def boiler(b):
    b.tube([(-.52, .06, 0), (-.46, .06, 0), (.46, .06, 0), (.52, .06, 0)], (.12, .22, .22, .12), WHITE, 16)
    b.can(.53, .06, 0, .05, .06, STEEL, "x")
    for z in (-.08, .08):
        b.rod((-.5, .08, z), (-.66, .10, z), .014, (184, 100, 60))


@thing(.35, "junk", 1., says=("Телевизор! Конечно нешто живо на програма.",))
def old_tv(b):
    b.move(0, .06, 0, 0, 10)
    b.box(0, .14, 0, .44, .46, .62, DARKWOOD, bevel=.03)
    b.ball(.20, .16, -.06, .06, .17, .20, (52, 62, 60), 14)
    for y in (.06, .14, .22):
        b.can(.23, y + .04, .24, .02, .02, STEEL, "x", 8)
    b.rod((-.05, .37, 0), (-.05, .74, -.22), .006, STEEL)
    b.rod((-.05, .37, 0), (-.05, .74, .22), .006, STEEL)


@thing(.3)
def microwave(b):
    b.box(0, .07, 0, .36, .30, .52, (196, 198, 198), roll=9)
    b.box(.185, .08, -.06, .01, .2, .34, BLACK, roll=9)


@thing(.45, "junk")
def air_conditioner(b):
    b.move(0, .06, 0, 0, 6, 12)
    b.box(0, .10, 0, .32, .56, .82, (208, 206, 196))
    b.ring(.165, .10, -.12, .20, .015, GREY, pitch=90)
    b.can(.16, .10, -.12, .19, .02, (54, 56, 58), "x", 18)
    b.can(.18, .10, -.12, .05, .03, GREY, "x")


@thing(.4, "junk", 1.2)
def satellite_dish(b):
    b.bowl(0, .22, 0, .50, .26, .50, (198, 198, 192), (172, 174, 172))
    b.rod((.2, .3, 0), (0, .72, 0), .012, STEEL)
    b.can(0, .74, 0, .035, .10, WHITE)


@thing(.3)
def vacuum_cleaner(b):
    b.tube([(-.2, .08, 0), (0, .1, 0), (.2, .06, 0)], (.10, .15, .09), RED, 12)
    b.tube([(.2, .1, 0), (.42, .22, .12), (.60, .08, .30), (.86, .03, .28)], .022, BLACK, 7)


@thing(.95, "odd", .9, "wood", says=("Врата! Чукни пред да влезеш.", "Кој ја заборави вратата отворена?"))
def door(b):
    b.box(0, .035, 0, 2.02, .045, .82, (150, 108, 70))
    for x in (-.52, .42):
        b.box(x, .062, 0, .72 if x < 0 else .82, .02, .56, (128, 90, 56))
    b.can(.02, .09, .34, .028, .06, GOLD)
    b.box(.02, .10, .29, .025, .02, .12, GOLD)


@thing(.95, "odd", .9, "wood")
def blue_door(b):
    b.box(0, .035, 0, 1.96, .045, .84, (64, 110, 140))
    for x in (-.6, 0., .6):
        b.box(x, .062, 0, .09, .025, .80, (52, 92, 120))
    b.box(.3, .07, 0, .32, .015, .32, (150, 176, 184))
    b.box(0, .085, .36, .16, .03, .03, BLACK)


@thing(1., "odd", .7, "wood", says=("Плакар на два крила. Внимавај на Нарнија.",))
def wardrobe(b):
    b.box(0, .10, 0, 1.9, .5, 1.1, (126, 86, 54), bevel=.02)
    for z in (-.27, .27):
        b.box(0, .36, z, 1.8, .03, .5, (142, 100, 64))
        b.can(0, .39, z * .15, .02, .04, GOLD)
    b.box(.98, .10, 0, .08, .56, 1.18, DARKWOOD)


@thing(1., "odd", .7, "cloth", says=("Тросед! Дневната соба замина на море.",))
def sofa(b):
    b.box(0, .06, 0, .86, .30, 1.95, (120, 62, 58), bevel=.05)
    b.box(-.36, .40, 0, .22, .58, 1.95, (120, 62, 58), bevel=.07, pitch=8)
    for z in (-.92, .92):
        b.box(.02, .30, z, .84, .36, .2, (108, 54, 52), bevel=.07)
    for z in (-.42, .42):
        b.box(.08, .25, z, .66, .15, .80, (136, 74, 68), bevel=.05)
    b.box(-.16, .46, -.5, .14, .36, .38, YELLOW, pitch=16, bevel=.06)


@thing(.5, "odd", .9, "cloth")
def armchair(b):
    b.box(0, .06, 0, .78, .3, .82, GREEN, bevel=.05)
    b.box(-.32, .42, 0, .2, .66, .8, GREEN, bevel=.07, pitch=10)
    for z in (-.38, .38):
        b.box(.03, .30, z, .72, .34, .16, (44, 96, 50), bevel=.06)


@thing(1., "odd", 1., "cloth", says=("Мадрац со поглед на Кале.",))
def mattress(b):
    b.box(0, .07, 0, 1.92, .2, .92, (206, 200, 184), bevel=.07)
    for z in np.linspace(-.36, .36, 5):
        b.box(0, .175, z, 1.86, .012, .05, (148, 164, 186))


@thing(.35, "junk", 1.2, "wood")
def chair(b):
    b.move(0, .06, 0, 0, 74, 6)
    b.box(0, .0, 0, .42, .04, .42, WOOD)
    b.box(-.2, .26, 0, .03, .44, .40, WOOD)
    for x in (-.18, .18):
        for z in (-.18, .18):
            b.rod((x, 0, z), (x, -.44, z), .018, WOOD)


@thing(.75, "junk", .9, "wood")
def table(b):
    b.box(0, .03, 0, 1.4, .04, .85, WOOD)
    for x in (-.6, .6):
        for z in (-.34, .34):
            b.tube([(x, .05, z), (x, .72, z)], (.035, .022), DARKWOOD, 8)


@thing(.8, "odd", .9)
def bed_frame(b):
    b.box(0, .06, 0, 1.9, .10, .95, DARKWOOD)
    for x, h in ((-.95, .8), (.95, .45)):
        for z in (-.45, 0, .45):
            b.rod((x, .05, z), (x, h, z), .022, GOLD, 8)
        b.tube([(x, h, -.45), (x, h + .10, 0), (x, h, .45)], .024, GOLD, 8)
    b.box(.1, .16, 0, 1.6, .12, .88, (188, 196, 208), bevel=.05)


@thing(.6, "junk", 1.1, "carpet", says=("Ќилим! Летечкиот останал без гориво.",))
def rolled_carpet(b):
    b.tube([(-1.1, .06, 0), (-.4, .08, .05), (.4, .06, 0), (1.1, .07, -.04)], .16, (142, 44, 40), 14)
    for x in (-1.09, 1.09):
        for r, c in ((.13, CREAM), (.09, (142, 44, 40)), (.05, CREAM)):
            b.can(x * (1 + (.14 - r) * .03), .07, 0 if x < 0 else -.04, r, .02, c, "x", 14)
    for x in (-.6, .6):
        b.ring(x, .07, 0, .165, .012, STRAW, pitch=90, n=12, m=5)


@thing(1.2, "odd", .5, "carpet", says=("Персиски тепих, директно од Персија преку Матка.",))
def flying_carpet(b):
    b.sheet(2.4, 1.5, .05, RED, .035, (CREAM, (140, 34, 34), (34, 46, 88), (140, 34, 34), GOLD, (140, 34, 34)), (24, 14))
    for x in (-1.24, 1.24):
        for z in np.linspace(-.7, .7, 13):
            b.rod((x * .98, .05, z), (x * 1.05, .02, z), .008, CREAM, 4)


@thing(.4, "junk", 1.6)
def floor_lamp(b):
    b.rod((-.7, .02, 0), (.5, .10, 0), .015, GOLD)
    b.tube([(.46, .10, 0), (.86, .13, 0)], (.12, .24), CREAM, 14)
    b.can(-.72, .02, 0, .15, .03, GOLD, "x")


@thing(.45, "odd", .8)
def mirror(b):
    b.box(0, .03, 0, 1.2, .05, .7, GOLD)
    b.box(0, .058, 0, 1.06, .012, .56, (176, 196, 206))


@thing(.4, "odd", .9, "ceramic", says=("Тронот на градоначалникот исчезнал!", "WC шолја. Барем знаеме од каде доаѓа."))
def toilet(b):
    b.move(0, .02, 0, 0, 6)
    b.tube([(.05, -.1, 0), (.05, .12, 0), (.08, .32, 0)], (.13, .13, .22), WHITE, 14)
    b.ring(.10, .34, 0, .17, .035, (236, 236, 232), .5)
    b.can(.10, .31, 0, .14, .02, (96, 128, 140))
    b.box(-.24, .46, 0, .18, .36, .40, WHITE, bevel=.03)
    b.ball(-.10, .54, 0, .03, .22, .18, (236, 236, 232), 12)


def tub(b):
    b.bowl(0, .42, 0, .84, .50, .40, (228, 228, 222), (206, 212, 212), .04, 24)
    b.can(0, .10, 0, .3, .01, (120, 150, 156))
    b.pos[-1][:, 0] *= 1.8
    for x in (-.45, .45):
        for z in (-.25, .25):
            b.ball(x, .02, z, .05, .08, .05, GOLD, 8)
    b.rod((-.84, .40, 0), (-.84, .62, 0), .02, GOLD)
    b.rod((-.84, .62, 0), (-.68, .60, 0), .018, GOLD)


@thing(.85, "odd", 1., "ceramic", says=("Када со клучалка-ноџиња. Бања без сметка за вода.",))
def bathtub(b):
    tub(b)


@thing(.3, "junk", 1., "ceramic")
def sink(b):
    b.bowl(0, .20, 0, .30, .26, .26, WHITE, (200, 206, 208))
    b.tube([(-.24, .24, 0), (-.24, .40, 0), (-.10, .38, 0)], .016, STEEL, 7)


@thing(.8, "junk", .9)
def ironing_board(b):
    b.tube([(-.7, .05, 0), (.4, .05, 0), (.72, .05, 0)], (.18, .18, .04), (120, 150, 180), 12, .15)
    b.rod((-.4, .05, .1), (.3, .28, .1), .012, STEEL)


@thing(.5, "odd", .9, "wood", says=("Часовникот стои точно двапати на ден. И плива.",))
def grandfather_clock(b):
    b.box(-.2, .08, 0, 1.5, .26, .40, DARKWOOD)
    b.box(.72, .12, 0, .46, .34, .50, DARKWOOD)
    b.box(.98, .12, 0, .12, .30, .56, BROWN)
    b.can(.72, .30, 0, .17, .03, CREAM, n=20)
    b.box(.77, .32, 0, .12, .006, .014, BLACK)
    b.box(.72, .32, .04, .014, .006, .09, BLACK)
    b.box(-.2, .215, 0, 1., .012, .24, (110, 122, 124))
    b.can(-.4, .23, 0, .07, .015, GOLD)


@thing(.9, "odd", .7, "wood", says=("Пијано! Концерт на Вардар во де-мол.",))
def piano(b):
    b.box(0, .28, 0, .62, 1.05, 1.45, (46, 30, 24), bevel=.02)
    b.box(.42, .28, 0, .28, .10, 1.42, (46, 30, 24))
    b.box(.45, .34, 0, .16, .025, 1.24, (238, 234, 222))
    for i, z in enumerate(np.linspace(-.56, .56, 21)):
        if i % 7 not in (2, 6):
            b.box(.41, .36, z, .09, .022, .022, BLACK)
    b.box(.33, .62, 0, .03, .26, .6, CREAM, pitch=12)


@thing(.5, "junk", 1., "wood")
def bookshelf(b):
    b.box(0, .02, 0, 1.6, .05, .8, WOOD)
    for x in (-.78, -.26, .26, .78):
        b.box(x, .15, 0, .04, .24, .8, WOOD)
    for z in (-.38, .38):
        b.box(0, .15, z, 1.6, .24, .03, WOOD)
    for i in range(12):
        b.box(-.7 + (i % 4) * .06 + (i // 4) * .52, .16, -.05 + .02 * (i % 3), .045, .2, .5, (RED, BLUE, GREEN, CREAM, YELLOW)[i % 5])


@thing(.45, "junk", 1.1)
def laundry_rack(b):
    for z in np.linspace(-.3, .3, 6):
        b.rod((-.55, .22, z), (.55, .22, z), .008, STEEL)
    for x in (-.55, .55):
        b.rod((x, .22, -.32), (x, .22, .32), .012, STEEL)
        b.rod((x * .6, -.05, -.3), (x, .22, .3), .012, STEEL)
    for i, (x, c) in enumerate(((-.3, RED), (0., WHITE), (.28, BLUE))):
        b.sheet(.24, .62, .245, c, .015, n=(4, 6), x=x)


# ------------------------------------------------------------------ out of the garage
@thing(.34, "junk", 1.2, "rubber")
def tyre(b):
    b.ring(0, .05, 0, .24, .095, BLACK, 1.05, 24, 10)
    b.ring(0, .05, 0, .17, .02, GREY, 2.2, 20, 6)


@thing(.45, "junk", 1., "rubber")
def tyre_stack(b):
    b.ring(0, .04, 0, .25, .10, BLACK, 1., 22, 9)
    b.ring(.04, .24, .03, .25, .10, (36, 36, 38), 1., 22, 9)
    b.ring(-.02, .43, -.02, .24, .095, BLACK, 1., 22, 9)


@thing(.8, "junk", 1.)
def car_bumper(b):
    b.tube([(-.12, .06, -.86), (.10, .08, -.66), (.16, .08, 0), (.10, .08, .66), (-.12, .06, .86)], .10, (178, 180, 182), 9, 1.3)
    b.box(.20, .10, 0, .02, .10, .5, CREAM)


@thing(1.9, "odd", .4, says=("Кола без возач. Како и секој ден на Партизанска.", "Паркинг место најде само во Вардар."))
def sunken_car(b):
    c = (176, 160, 60)
    b.move(0, -.12, 0, 0, -7, 5)
    b.box(0, .20, 0, 3.7, .5, 1.5, c, bevel=.12)
    b.tube([(-1.0, .42, 0), (-.7, .86, 0), (.35, .88, 0), (.95, .44, 0)], (.70, .62, .62, .70), (44, 54, 60), 12, .14)
    b.box(-.18, .93, 0, 1.25, .07, 1.22, c, bevel=.03)
    for x, z in ((-.75, 0), (.42, 0), (-.18, 0)):
        for s in (-1, 1):
            b.rod((x, .90, s * .58), (x * 1.32, .44, s * .70), .03, c)
    for z in (-.55, .55):
        b.can(1.86, .28, z, .10, .03, CREAM, "x")
    b.rod((-1.5, .44, .5), (-1.62, .98, .55), .006, BLACK)
    b.box(-.18, .99, 0, .9, .04, .9, DARKWOOD)
    for i in range(3):
        b.box(-.35 + i * .2, 1.10 + .05 * (i % 2), -.2 + i * .16, .5, .26, .34, (BROWN, RED, BLUE)[i], yaw=i * 9)


@thing(.45, "junk", 1.1, "leather")
def car_seat(b):
    b.box(.05, .08, 0, .5, .18, .5, GREY, bevel=.06)
    b.box(-.24, .40, 0, .16, .62, .48, GREY, pitch=14, bevel=.06)
    b.box(-.34, .78, 0, .10, .16, .26, GREY, pitch=14, bevel=.04)


@thing(.6, "odd", .9, says=("Количка од маркет. Паричката е сè уште внатре.",))
def shopping_trolley(b):
    pallet(b)
    b.move(0, .55, 0)
    for y in (-.10, .10, .28):
        q = .44 + .06 * y
        for z in (-.24, .24):
            b.rod((-q, y, z), (q, y, z), .007, STEEL, 5)
        for x in (-q, q):
            b.rod((x, y, -.24), (x, y, .24), .007, STEEL, 5)
    for x in np.linspace(-.42, .42, 9):
        for z in (-.24, .24):
            b.rod((x, -.12, z), (x, .28, z), .004, STEEL, 4)
    b.rod((-.52, .34, -.26), (-.52, .34, .26), .018, RED)
    for x in (-.35, .35):
        for z in (-.2, .2):
            b.rod((x, -.12, z), (x, -.40, z), .012, STEEL)
            b.can(x, -.42, z, .05, .03, BLACK, "z", 10)
    b.box(.1, .0, 0, .3, .22, .3, YELLOW)


@thing(.85, "junk", 1.1)
def bicycle(b):
    b.move(0, .06, 0, 0, 0, 82)
    for x in (-.52, .52):
        b.ring(x, 0, 0, .33, .02, BLACK, roll=90, n=22, m=6)
        for a in range(6):
            t = a / 6 * math.pi
            b.rod((x - .32 * math.cos(t), -.32 * math.sin(t), 0), (x + .32 * math.cos(t), .32 * math.sin(t), 0), .003, STEEL, 4)
    for p, q in (((-.52, 0), (-.08, -.02)), ((-.08, -.02), (.36, .42)), ((-.22, .42), (.36, .42)), ((-.08, -.02), (-.24, .5)), ((-.52, 0), (-.22, .40)), ((.52, 0), (.34, .56))):
        b.rod((*p, 0), (*q, 0), .016, GREEN)
    b.box(-.25, .53, 0, .24, .05, .13, BLACK)
    b.rod((.34, .58, -.26), (.34, .58, .26), .013, STEEL)


@thing(.3, "junk", 1.3, "rubber")
def traffic_cone(b):
    b.move(0, .06, 0, 0, 78)
    b.box(0, -.22, 0, .36, .03, .36, BLACK)
    for a, e, c in ((-.2, 0, ORANGE), (0., .13, WHITE), (.13, .34, ORANGE)):
        b.tube([(0, a, 0), (0, e, 0)], (.14 - .22 * (a + .2), .14 - .22 * (e + .2)), c, 14)


@thing(.7, "junk", 1.)
def road_barrier(b):
    b.box(0, .06, 0, 1.6, .10, .22, WHITE)
    for x in (-.6, -.2, .2, .6):
        b.box(x, .115, 0, .18, .012, .22, RED)
    for x in (-.55, .55):
        b.rod((x, .05, -.1), (x, .06, -.72), .02, STEEL)


@thing(.45, "odd", 1.1, says=("Знакот „Стоп“ не застана.",))
def stop_sign(b):
    b.can(.3, .05, 0, .34, .02, RED, n=8)
    b.can(.3, .064, 0, .30, .012, WHITE, n=8)
    b.can(.3, .074, 0, .27, .012, RED, n=8)
    b.box(.3, .085, 0, .08, .008, .34, WHITE)
    b.rod((.1, .03, 0), (-1.5, .01, .1), .028, STEEL)


@thing(.65, "junk", 1.)
def oil_drum(b):
    b.can(0, .06, 0, .29, .88, (52, 92, 128), "x", 18)
    for x in (-.43, -.15, .15, .43):
        b.ring(x, .06, 0, .295, .014, RUST, pitch=90, n=18, m=5)
    b.can(.45, .16, .1, .035, .02, STEEL, "x")


@thing(.3, "junk", 1.3, "plastic")
def jerrycan(b):
    b.box(0, .07, 0, .42, .18, .32, RED, bevel=.05)
    b.can(.24, .09, .08, .03, .08, BLACK, "x", 8)
    b.tube([(-.1, .16, 0), (-.05, .23, 0), (.08, .23, 0), (.12, .16, 0)], .016, RED, 6)


@thing(.55, "odd", .9, "plastic", says=("Контејнерот замина сам. Комунална го чека во Велес.",))
def wheelie_bin(b):
    b.move(0, .10, 0, 0, 80, 4)
    b.tube([(0, -.5, 0), (0, .45, 0)], (.30, .38), (56, 92, 62), 4)
    b.box(0, .50, 0, .62, .06, .62, (44, 76, 50), pitch=14)
    for z in (-.2, .2):
        b.can(-.26, -.46, z, .10, .05, BLACK, "z")


@thing(.55, "junk", 1.2, "plastic")
def fallen_awning(b):
    b.sheet(1.6, 1.1, .05, RED, .05, (WHITE, RED), (16, 6))
    b.rod((-.8, .03, -.5), (.8, .06, -.55), .02, STEEL)


# ------------------------------------------------------------------ pleasure craft
def hull(b, l, w, h, col, inner, y=.02):
    x = np.linspace(-1, 1, 13)
    half = w / 2 * np.sqrt(np.clip(1 - np.abs(x) ** 2.6, 0, 1)) + .02
    up = h * (.82 + .28 * x ** 2)
    prof = [(np.zeros(13), np.full(13, -.10)), (half * .62, np.full(13, -.06)), (half, up)]
    for s in (-1, 1):
        for (a, ya), (c, yc) in zip(prof, prof[1:]):
            A, C = np.column_stack([x * l / 2, ya + y, s * a]), np.column_stack([x * l / 2 * (1.04 if yc is up else 1), yc + y, s * c])
            q = np.stack([A[:-1], C[:-1], C[1:], A[:-1], C[1:], A[1:]], 1).reshape(-1, 3)
            t = q.reshape(-1, 3, 3)
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
            n *= np.where(n[:, 2] * s < 0, -1, 1)[:, None]
            m = n.repeat(3, 0)
            b._add(*_facing(q, m), col)
            b._add(*_facing(q * (1, 1, .96) + (0, .015, 0), -m), inner)
    floor, side = np.column_stack([x * l / 2, np.full(13, .085), half * .73]), (1, 1, -1)      # boards over the river, or it would stand in the boat
    q = np.stack([floor[:-1], floor[1:], floor[1:] * side, floor[:-1], floor[1:] * side, floor[:-1] * side], 1).reshape(-1, 3)
    b._add(*_facing(q, np.tile((0., 1., 0.), (len(q), 1))), inner)
    rim = np.column_stack([x * l / 2 * 1.04, up + y, half])
    for s in (1, -1):
        b.tube(rim * (1, 1, s), .025, np.array(col) * .7, 6)


@thing(1.7, "odd", .9, "wood")
def rowing_boat(b):
    hull(b, 3.4, 1.3, .42, (58, 104, 130), WOOD)
    for x in (-.8, .3):
        b.box(x, .28, 0, .24, .035, 1.1, WOOD)
    b.rod((-.5, .46, .55), (1.2, .36, .2), .022, WOOD)


@thing(1.7, "show", .9, "wood", (("Ribar", -.75, .31, 0., 0., "sit"),), says=("Нема риба, ама има машини за перење.", "Тивко! Ќе ми ја избркаш рибата."))
def fishing_boat(b):
    hull(b, 3.6, 1.35, .42, GREEN, WOOD)
    for x in (-.8, .7):
        b.box(x, .28, 0, .26, .035, 1.12, WOOD)
    b.tube([(-.4, .55, .15), (.7, 1.3, .5), (1.9, 1.75, .9)], (.014, .009, .003), DARKWOOD, 5)
    b.can(.75, .40, .2, .13, .22, (190, 194, 196))
    b.rod((1.9, 1.75, .9), (2.0, .0, 1.0), .002, WHITE, 4)


@thing(2., "odd", 1.1, "plastic")
def kayak(b):
    b.tube([(-1.9, .10, 0), (-1.2, .08, 0), (0, .08, 0), (1.2, .08, 0), (1.9, .12, 0)], (.03, .24, .32, .24, .03), YELLOW, 14, .55)
    b.ball(0, .20, 0, .42, .06, .21, BLACK, 14)
    b.rod((-.6, .28, -.5), (.6, .28, .6), .014, BLACK)


@thing(1.2, "show", .8, "plastic", (("Devojka", -.05, .30, -.32, 0., "sit"), ("Hipster", -.05, .30, .32, 0., "sit")),
       says=("Рече ќе ме носиш на Охрид!", "Педалирај, љубов, доаѓа брана!"))
def swan_pedalo(b):
    b.ball(0, .12, 0, 1.25, .32, .78, WHITE, 20)
    b.box(-.05, .36, 0, .9, .10, 1.1, (196, 62, 60), bevel=.04)
    b.box(-.44, .62, 0, .12, .5, 1.1, WHITE, bevel=.05)
    b.tube([(.95, .30, 0), (1.22, .75, 0), (1.05, 1.25, 0), (1.10, 1.62, 0), (1.30, 1.66, 0)], (.20, .14, .11, .12, .10), WHITE, 12)
    b.tube([(1.36, 1.64, 0), (1.62, 1.54, 0)], (.065, .02), ORANGE, 8)
    b.ball(1.33, 1.72, 0, .05, .035, .115, BLACK, 8)
    b.tube([(-1.1, .25, 0), (-1.45, .62, 0)], (.26, .03), WHITE, 10)


@thing(.8, "odd", 1.4, "plastic", says=("Фламинго! Лето на Вардар, без ол инклузив.",))
def inflatable_flamingo(b):
    b.ring(0, .12, 0, .52, .20, PINK, 1., 26, 12)
    b.tube([(.55, .2, 0), (.82, .62, 0), (.62, 1.02, 0), (.82, 1.24, 0), (1.02, 1.10, 0)], (.13, .10, .09, .11, .08), PINK, 12)
    b.tube([(1.02, 1.10, 0), (1.10, .94, 0)], (.06, .015), BLACK, 8)
    b.tube([(-.55, .2, 0), (-.82, .5, 0)], (.16, .03), (236, 156, 172), 10)


@thing(.8, "show", 1., "plastic", (("Influenserka", 0., .12, 0., 0., "sit"),),
       says=("Сториии! Вардар е новиот Дубаи!", "Не прскај, ми се влажни филтерот!", "Лајк и следи, пловам до Солун!"))
def influencer_flamingo(b):
    inflatable_flamingo(b)
    b.can(0, .04, 0, .4, .04, (236, 156, 172), n=18)


@thing(.95, "odd", 1.2, "plastic")
def air_mattress(b):
    for i, z in enumerate(np.linspace(-.36, .36, 6)):
        b.tube([(-.92, .06, z), (-.85, .07, z), (.85, .07, z), (.92, .06, z)], (.03, .08, .08, .03), (SKY, WHITE)[i % 2], 9)
    b.box(-.75, .16, 0, .3, .12, .82, SKY, bevel=.05)


@thing(.95, "odd", 1.1, "plastic", says=("Крокодил во Вардар! А, на пумпање е.",))
def inflatable_crocodile(b):
    b.tube([(-1.3, .08, 0), (-.7, .10, 0), (0, .12, 0), (.55, .12, 0), (.9, .12, 0), (1.35, .08, 0)], (.03, .18, .30, .22, .20, .10), (70, 142, 62), 12, .7)
    for x in np.linspace(-.8, .4, 8):
        b.tube([(x, .26, 0), (x - .05, .38, 0)], (.05, .005), (52, 116, 48), 6)
    for z in (-.10, .10):
        b.ball(.82, .29, z, .06, .06, .05, WHITE, 8)
        b.ball(.865, .30, z, .025, .03, .025, BLACK, 6)


@thing(.14, "junk", 1.8, "plastic")
def rubber_duck(b):
    b.ball(0, .05, 0, .11, .07, .08, YELLOW, 12)
    b.ball(.07, .15, 0, .05, .05, .05, YELLOW, 10)
    b.tube([(.11, .145, 0), (.155, .14, 0)], (.022, .008), ORANGE, 6)


@thing(1.4, "odd", .9, "plastic", says=("Патка! ГОЛЕМА патка!", "Кој ја остави водата отворена?"))
def giant_duck(b):
    b.ball(0, .45, 0, 1.35, .78, 1.0, YELLOW, 24)
    b.tube([(-1.0, .7, 0), (-1.55, 1.2, 0)], (.42, .04), YELLOW, 12)
    b.ball(.72, 1.55, 0, .62, .60, .60, YELLOW, 22)
    b.tube([(1.2, 1.5, 0), (1.72, 1.42, 0)], (.24, .10), ORANGE, 12, .45)
    for z in (-.27, .27):
        b.ball(1.18, 1.75, z, .08, .11, .08, BLACK, 10)
        b.ball(-.1, .62, z * 3.3, .62, .34, .16, (232, 190, 40), 14)


@thing(1., "odd", 1., "plastic", says=("Базен во река. Архитект беше мојот братучед.",))
def paddling_pool(b):
    for i, c in enumerate((BLUE, YELLOW, RED)):
        b.ring(0, .08 + i * .15, 0, .85, .085, c, n=28, m=9)
    b.can(0, .05, 0, .8, .03, SKY, n=24)
    b.ball(.3, .16, .2, .13, .13, .13, RED, 12)


@thing(1., "odd", .9)
def surfboard(b):
    b.tube([(-1.0, .05, 0), (-.7, .06, 0), (.2, .06, 0), (.8, .07, 0), (1.1, .12, 0)], (.12, .24, .27, .17, .02), WHITE, 14, .13)
    b.box(0, .097, 0, 1.6, .006, .05, RED)
    b.tube([(-.85, .0, 0), (-.95, -.2, 0)], (.08, .02), BLACK, 6, .2)


@thing(.45, "junk", 1.4, "plastic")
def swim_ring(b):
    b.ring(0, .07, 0, .32, .12, WHITE, 1., 24, 10)
    for a in range(4):
        t = a * math.pi / 2 + .4
        b.tube([(.32 * math.cos(t + d), .07, .32 * math.sin(t + d)) for d in (-.2, 0, .2)], .124, RED, 10, close=False)


# ------------------------------------------------------------------ from the market
@thing(.2, "junk", 1.5, "leaf", says=("Лубеница! Ладна, директно од Вардар.",))
def watermelon(b):
    b.ball(0, .04, 0, .20, .15, .15, (54, 104, 44), 16)
    for a in np.linspace(0, math.pi, 7)[:-1]:
        p = [(.202 * math.cos(t), .04 + .152 * math.sin(t) * math.sin(a), .152 * math.sin(t) * math.cos(a)) for t in np.linspace(.15, math.tau - .15, 16)]
        b.tube(p, .006, (24, 60, 26), 4)


@thing(.6, "odd", 1.1, "leaf", says=("Чии се лубениве? Река ги даде, река ќе ги земе.",))
def watermelon_flotilla(b):
    for x, z, s in ((0, 0, 1.), (.42, .20, .9), (-.36, .24, 1.1), (.10, -.40, .95), (-.48, -.22, .8), (.62, -.26, .85)):
        b.ball(x, .04, z, .19 * s, .15 * s, .15 * s, (54, 104, 44), 14, yaw=x * 200)
        b.ring(x, .04, z, .151 * s, .008, (24, 60, 26), n=14, m=4, pitch=90)
        b.ring(x, .04, z, .151 * s, .008, (24, 60, 26), n=14, m=4, roll=90)


def crate(b, l=.6, h=.28, w=.4, y=.0):
    for i in range(3):
        for z in (-w / 2, w / 2):
            b.box(0, y + .04 + i * h / 3, z, l, h / 3.6, .014, np.array(WOOD) * (1.05 - .06 * i))
        for x in (-l / 2, l / 2):
            b.box(x, y + .04 + i * h / 3, 0, .014, h / 3.6, w, np.array(WOOD) * (1. - .05 * i))
    b.box(0, y, 0, l, .02, w, WOOD)


@thing(.45, "junk", 1.1, "wood", says=("Пиперки за ајвар! Некому зимницата му замина.",))
def pepper_crate(b):
    crate(b)
    for i in range(26):
        x, z = b.rng.uniform(-.24, .24), b.rng.uniform(-.15, .15)
        a = b.rng.uniform(0, math.tau)
        b.tube([(x, .26, z), (x + .05 * math.cos(a), .29, z + .05 * math.sin(a)), (x + .12 * math.cos(a), .27, z + .12 * math.sin(a))], (.034, .036, .008), (186, 30, 24), 7)


@thing(.4, "junk", 1.1, "wood")
def tomato_crate(b):
    crate(b)
    for i in range(18):
        b.ball(-.22 + (i % 6) * .088, .27 + .03 * (i % 2), -.12 + (i // 6) * .12, .046, .04, .046, (200, 48, 34), 8)


@thing(.4, "junk", 1.3, "leaf")
def cabbages(b):
    for x, z in ((0, 0), (.30, .12), (-.22, .24), (.08, -.28)):
        b.ball(x, .05, z, .15, .12, .15, (150, 182, 112), 12)
        b.ball(x + .02, .08, z, .12, .11, .13, (176, 202, 140), 10)


@thing(.4, "junk", 1.2, "leaf")
def pumpkins(b):
    for x, z, s in ((0, 0, 1.), (.42, .1, .7), (-.1, .42, .8)):
        for a in range(9):
            t = a / 9 * math.tau
            b.ball(x + .10 * s * math.cos(t), .08 * s, z + .10 * s * math.sin(t), .10 * s, .14 * s, .10 * s, ORANGE, 8)
        b.tube([(x, .2 * s, z), (x + .03, .30 * s, z)], (.025, .015), GREEN, 6)


@thing(.55, "odd", 1., "plastic", says=("Тегла ајвар колку човек. Домашен, лут!",))
def giant_ajvar_jar(b):
    b.move(0, .08, 0, 0, 82)
    b.tube([(0, -.6, 0), (0, -.52, 0), (0, .34, 0), (0, .46, 0), (0, .56, 0)], (.30, .37, .37, .28, .28), (178, 50, 28), 18)
    b.can(0, .62, 0, .31, .12, GOLD, n=20)
    b.tube([(0, -.25, 0), (0, .15, 0)], (.375, .375), CREAM, 18, close=False)


@thing(.45, "odd", 1., says=("Бурек со сирење ли е? Јогуртот каде е?",))
def burek_tray(b):
    b.can(0, .05, 0, .42, .06, GREY, n=26)
    b.tube([(r * math.cos(t), .10, r * math.sin(t)) for t in np.linspace(0, math.tau * 3.6, 70) for r in (.38 - t * .0165,)], .055, (206, 146, 66), 7)


@thing(.45, "junk", 1.2, "paint")
def beer_keg(b):
    b.tube([(-.30, .06, 0), (-.27, .06, 0), (0, .06, 0), (.27, .06, 0), (.30, .06, 0)], (.16, .19, .205, .19, .16), STEEL, 16)
    for x in (-.14, .14):
        b.ring(x, .06, 0, .20, .014, GREY, pitch=90, n=16, m=5)


@thing(.5, "odd", 1., "wood", says=("Каца со расолница! Лек за мамурлак, 200 литри.",))
def cabbage_barrel(b):
    b.tube([(0, -.16, 0), (0, .14, 0), (0, .44, 0), (0, .62, 0)], (.30, .37, .36, .30), WOOD, 18)
    for y in (-.02, .40):
        b.ring(0, y, 0, .372, .016, BLACK, 1.6, 20, 5)
    b.can(0, .60, 0, .27, .03, (170, 190, 130))
    b.ball(.05, .64, .04, .13, .10, .13, (186, 202, 140), 10)
    b.ball(.10, .76, .02, .07, .05, .06, GREY, 8)


@thing(.45, "junk", 1.1, "plastic")
def bottle_crate(b):
    b.box(0, .08, 0, .42, .24, .32, (180, 44, 40), bevel=.01)
    for i in range(12):
        x, z = -.15 + (i % 4) * .10, -.10 + (i // 4) * .10
        b.tube([(x, .20, z), (x, .26, z), (x, .33, z)], (.03, .028, .012), (70, 48, 22), 7)


@thing(.4, "junk", 1.4, "paper")
def pizza_box(b):
    b.box(0, .03, 0, .42, .05, .42, (196, 164, 118), bevel=.005)
    b.box(-.3, .15, 0, .36, .02, .42, (196, 164, 118), pitch=-52, bevel=.004)
    b.can(0, .06, 0, .17, .015, (214, 150, 70), n=18)


@thing(.45, "show", .8, "wood", (("Kafana Chicko", -.55, .16, 0., 0., "sit"),),
       says=("Уште две кебапчиња и во Гевгелија сум!", "Не газирај ја реката, скарата е на тивок оган!", "Кебапи на вода, нов рецепт!"))
def barbecue_raft(b):
    raft(b, 3., 2.)
    b.box(-.55, .24, 0, .42, .08, .42, WOOD)
    b.box(.55, .78, 0, .5, .16, .9, BLACK)
    for x in (.35, .75):
        for z in (-.38, .38):
            b.rod((x, .2, z), (x, .72, z), .016, STEEL)
    b.box(.55, .86, 0, .44, .015, .84, (190, 70, 24))
    for i in range(9):
        b.tube([(.42, .885, -.36 + i * .09), (.66, .885, -.36 + i * .09)], .02, (92, 46, 28), 6)
    b.can(-.2, .30, .7, .10, .24, GREEN)


# ------------------------------------------------------------------ litter
def bottle(b, x, z, col, yaw, y=.02, s=1.):
    c, q = math.cos(yaw), math.sin(yaw)
    b.tube([(x + c * a * s, y, z + q * a * s) for a in (-.13, -.11, .05, .10, .14)], np.array((.028, .036, .036, .014, .014)) * s, col, 9)
    b.tube([(x + c * a * s, y, z + q * a * s) for a in (.135, .158)], .017 * s, (WHITE, BLUE, RED, GREEN)[int(abs(x * 97)) % 4], 8)


@thing(.5, "junk", 1.6, "plastic")
def plastic_bottles(b):
    for i in range(7):
        a = i * 2.4
        bottle(b, .13 * math.sqrt(i) * 1.3 * math.cos(a), .13 * math.sqrt(i) * 1.3 * math.sin(a), ((190, 208, 210), (120, 160, 128), (176, 196, 206), (132, 96, 52))[i % 4], a * 1.7)


@thing(.16, "junk", 1.8, "plastic")
def one_bottle(b):
    bottle(b, 0, 0, (180, 204, 208), .3, .025, 1.2)


@thing(.3, "junk", 1.2, "plastic")
def bin_bag(b):
    b.ball(0, .06, 0, .28, .20, .24, (30, 30, 34), 12)
    b.ball(.10, .12, .06, .17, .15, .16, (36, 36, 40), 10)
    b.tube([(0, .24, 0), (.02, .30, 0), (.05, .38, .02)], (.05, .03, .08), (30, 30, 34), 8)


@thing(.25, "junk", 1.5, "plastic")
def carrier_bag(b):
    b.ball(0, .03, 0, .20, .07, .15, (206, 210, 206), 12)
    b.ball(.05, .08, 0, .12, .09, .10, (222, 226, 222), 10)


@thing(.35, "junk", 1.4, "paper")
def polystyrene(b):
    b.box(0, .06, 0, .5, .16, .34, (232, 232, 226), yaw=12, bevel=.02)
    b.box(.34, .03, .25, .2, .1, .16, (226, 226, 220), yaw=50)


@thing(.6, "junk", 1., "wood")
def pallet_alone(b):
    pallet(b, .03)


@thing(.9, "junk", 1., "wood")
def planks(b):
    for i in range(5):
        b.box(b.rng.uniform(-.2, .2), .03 + .03 * (i % 2), -.3 + i * .15, 1.7, .03, .12, np.array(WOOD) * b.rng.uniform(.7, 1.1), yaw=b.rng.uniform(-9, 9))


@thing(.2, "junk", 1.4, "plastic")
def bucket(b):
    b.move(0, .05, 0, 0, 70)
    b.tube([(0, -.14, 0), (0, .14, 0)], (.10, .14), (60, 110, 170), 14)
    b.can(0, .135, 0, .125, .02, (30, 50, 80))


@thing(.35, "junk", 1.3, "cloth")
def umbrella(b):
    b.ball(0, .02, 0, .52, .24, .52, (96, 40, 60), 16, half=.05)
    b.rod((0, .1, 0), (0, .46, 0), .01, STEEL)


@thing(.16, "junk", 1.4, "leather")
def boot(b):
    b.tube([(-.06, .30, 0), (-.06, .12, 0), (-.05, .05, 0), (.06, .04, 0), (.15, .035, 0)], (.065, .06, .062, .055, .04), BROWN, 10)
    b.box(.03, -.01, 0, .26, .03, .10, BLACK)


@thing(.17, "junk", 1.5, "cloth")
def straw_hat(b):
    b.can(0, .03, 0, .20, .012, STRAW, n=20)
    b.ball(0, .035, 0, .10, .10, .10, STRAW, 14, half=.02)
    b.ring(0, .05, 0, .10, .012, RED, n=16, m=5)


@thing(.14, "junk", 2., "leather", says=("Топка! Кој ја шутна од Градски парк?",))
def football(b):
    b.ball(0, .05, 0, .11, .11, .11, WHITE, 16)
    for d in ((0, 1, 0), (.9, .3, 0), (-.5, .4, .75), (-.5, .4, -.75), (.3, .2, .92), (.3, .2, -.92)):
        d = np.array(d) / np.linalg.norm(d)
        b.ball(*(d * .078 + (0, .05, 0)), .038, .038, .038, BLACK, 8)


@thing(.25, "junk", 2., "plastic")
def beach_ball(b):
    b.ball(0, .16, 0, .21, .21, .21, WHITE, 18)
    for i in range(3):
        a = i * math.pi / 3 * 2
        p = [(.212 * math.sin(t) * math.cos(a), .16 + .212 * math.cos(t), .212 * math.sin(t) * math.sin(a)) for t in np.linspace(.1, 3., 9)]
        b.tube(p, (.02, .04, .06, .07, .075, .07, .06, .04, .02), (RED, YELLOW, BLUE)[i], 6, .2)


@thing(.25, "junk", 1.3, "fur", says=("Мечето сака дома.",))
def teddy_bear(b):
    c = (150, 104, 62)
    b.ball(0, .06, 0, .17, .10, .13, c, 12)
    b.ball(.22, .10, 0, .10, .09, .10, c, 12)
    b.ball(.30, .09, 0, .045, .04, .045, CREAM, 8)
    for z in (-1, 1):
        b.ball(.20, .18, z * .08, .035, .035, .025, c, 8)
        b.tube([(.08, .10, z * .1), (.12, .15, z * .25)], (.05, .04), c, 8)
        b.tube([(-.12, .07, z * .06), (-.28, .12, z * .13)], (.055, .05), c, 8)


@thing(.45, "odd", 1.2, "wood", says=("Гитара без жици, песна без зборови.",))
def guitar(b):
    b.ball(-.22, .05, 0, .24, .055, .20, (178, 108, 48), 16)
    b.ball(.08, .05, 0, .18, .055, .15, (178, 108, 48), 16)
    b.can(-.02, .10, 0, .055, .012, BLACK)
    b.box(.55, .08, 0, .75, .03, .06, DARKWOOD)
    b.box(.98, .08, 0, .14, .03, .09, BLACK)


@thing(.3, "odd", 1.2, "leather", says=("Хармоника! Свадбата продолжува во Велес.",))
def accordion(b):
    b.box(-.18, .14, 0, .12, .36, .30, RED, bevel=.02)
    for i in range(7):
        b.box(-.09 + i * .035, .14, 0, .018, .34 - .02 * (i % 2), .28, (BLACK, CREAM)[i % 2])
    b.box(.21, .14, 0, .14, .36, .30, RED, bevel=.02)
    b.box(.29, .14, .08, .02, .32, .10, WHITE)


@thing(.35, "odd", 1.2, "leather", says=("Тапан! Реката го бие ритамот.",))
def tapan_drum(b):
    b.can(0, .16, 0, .32, .30, (150, 60, 40), "x", 22)
    for x in (-.155, .155):
        b.can(x, .16, 0, .325, .015, CREAM, "x", 22)
    for i in range(8):
        a = i / 8 * math.tau
        b.rod((-.15, .16 + .325 * math.cos(a), .325 * math.sin(a)), (.15, .16 + .325 * math.cos(a + .39), .325 * math.sin(a + .39)), .007, WHITE, 4)


@thing(.4, "odd", 1.1)
def tuba(b):
    b.tube([(-.3, .05, 0), (.1, .06, .02), (.32, .10, 0), (.45, .20, 0), (.52, .34, 0)], (.04, .06, .09, .16, .27), GOLD, 16, close=False)
    b.tube([(.44, .19, 0), (.52, .335, 0)], (.10, .255), BLACK, 16)
    b.ring(-.12, .10, 0, .18, .035, GOLD, n=18, m=7)
    for z in (-.05, 0, .05):
        b.can(-.1, .16, z, .018, .16, STEEL)


@thing(.35, "junk", 1., "leather", says=("Куфер! Летот за Малме полета без него.",))
def suitcase(b):
    b.box(0, .08, 0, .66, .24, .44, (120, 72, 42), bevel=.03)
    for x in (-.2, .2):
        b.box(x, .08, 0, .05, .25, .45, (70, 42, 26))
    b.tube([(-.08, .10, .23), (-.06, .11, .28), (.06, .11, .28), (.08, .10, .23)], .012, BLACK, 6)


@thing(.45, "odd", 1.1, "paper", says=("ПАРИ! …Старите денари. Од пред деноминација.",))
def money_case(b):
    b.box(0, .05, 0, .5, .12, .36, BLACK, bevel=.02)
    b.box(-.0, .24, -.24, .5, .32, .05, BLACK, roll=-18)
    for i in range(12):
        b.box(-.18 + (i % 4) * .12, .12, -.10 + (i // 4) * .10, .10, .03, .075, (112, 150, 110), yaw=b.rng.uniform(-9, 9))
    for i in range(7):
        b.box(b.rng.uniform(-.9, .9), .012, b.rng.uniform(-.9, .9), .14, .004, .065, (126, 164, 122), yaw=b.rng.uniform(0, 180), bevel=.001)


@thing(.35, "junk", 1.2, "wood", says=("Шах-мат. Реката одигра прва.",))
def chessboard(b):
    b.box(0, .04, 0, .56, .05, .56, DARKWOOD)
    for i in range(64):
        b.box(-.21 + (i % 8) * .06, .067, -.21 + (i // 8) * .06, .06, .01, .06, CREAM if (i + i // 8) % 2 else (70, 44, 30), bevel=.001)
    for x, z, c in ((-.15, .03, WHITE), (.09, .09, BLACK), (.03, -.15, WHITE), (.15, -.09, BLACK), (-.03, .15, BLACK)):
        b.tube([(x, .07, z), (x, .12, z), (x, .17, z)], (.022, .011, .016), c, 8)


@thing(.3, "odd", 1.2)
def trophy(b):
    b.tube([(-.24, .05, 0), (-.16, .05, 0), (-.06, .06, 0), (.10, .08, 0), (.24, .10, 0)], (.09, .035, .03, .11, .14), GOLD, 16)
    for z in (-1, 1):
        b.tube([(.06, .08, z * .09), (.12, .10, z * .2), (.2, .11, z * .13)], .013, GOLD, 6)
    b.box(-.30, .05, 0, .10, .18, .18, BLACK)


@thing(.12, "odd", 1.8, "plastic", says=("Порака во шише: „Донесете леб и млеко. Мама.“", "Порака во шише: „Помош! Заглавен сум на општина, шалтер 4.“",
                                         "Порака во шише: „Ако го читаш ова, реката стигна до тебе. Врати ја.“"))
def message_in_bottle(b):
    b.tube([(-.16, .03, 0), (-.13, .03, 0), (.04, .03, 0), (.10, .035, 0), (.17, .04, 0)], (.03, .045, .045, .016, .016), (96, 150, 110), 12)
    b.can(.185, .04, 0, .014, .04, WOOD, "x", 8)
    b.can(-.03, .045, 0, .025, .13, CREAM, "x", 8)


@thing(.5, "odd", 1., "wood", says=("Богатство! Пиратите од Матка пак ограбиле некого.",))
def treasure_chest(b):
    b.box(0, .10, 0, .8, .36, .5, (104, 66, 36), bevel=.02)
    b.tube([(-.40, .36, -.2), (.40, .36, -.2)], .25, (104, 66, 36), 14)
    for x in (-.3, 0, .3):
        b.box(x, .12, 0, .06, .38, .52, GOLD)
    for i in range(16):
        b.can(b.rng.uniform(-.3, .3), .30 + b.rng.uniform(0, .05), b.rng.uniform(.0, .2), .035, .012, GOLD, n=10)


@thing(.55, "odd", 1.2)
def phone_receiver_box(b):
    b.box(0, .10, 0, 1.0, .40, .46, YELLOW, bevel=.03)
    b.box(.05, .31, 0, .62, .03, .34, (60, 70, 74))
    b.tube([(-.32, .36, -.12), (-.32, .40, 0), (-.32, .36, .12)], .035, BLACK, 8)


@thing(.35, "junk", 1.2)
def fire_extinguisher(b):
    b.tube([(-.28, .04, 0), (-.24, .04, 0), (.18, .04, 0), (.25, .04, 0), (.30, .04, 0)], (.05, .085, .085, .04, .03), RED, 14)
    b.tube([(.30, .06, 0), (.30, .12, .07), (.05, .10, .13)], .012, BLACK, 6)


@thing(.6, "junk", 1., "cloth")
def deck_chair(b):
    b.box(-.2, .22, 0, .85, .02, .5, (60, 140, 160), pitch=-24)
    b.box(.35, .06, 0, .5, .02, .5, (60, 140, 160), pitch=6)
    for z in (-.27, .27):
        b.rod((-.6, .40, z), (.6, .02, z), .018, WOOD)
        b.rod((-.5, .0, z), (.2, .24, z), .018, WOOD)


@thing(.35, "junk", 1.2, "paper")
def newspapers(b):
    for i in range(6):
        b.box(b.rng.uniform(-.3, .3), .015 + i * .006, b.rng.uniform(-.3, .3), .42, .006, .30, (204, 200, 186), yaw=b.rng.uniform(0, 180), bevel=.001)


@thing(.4, "odd", 1.1, says=("Семафор! И на вода црвено.",))
def traffic_light(b):
    b.box(0, .06, 0, .95, .20, .30, (40, 48, 42), bevel=.03)
    for x, c in ((-.3, (60, 170, 80)), (0, (190, 150, 40)), (.3, (210, 40, 34))):
        b.can(x, .165, 0, .105, .03, c, n=16)
        b.tube([(x + .10, .17, 0), (x + .10, .27, 0)], .02, BLACK, 6)


# ------------------------------------------------------------------ Skopje's own
@thing(1.1, "odd", .7, "ceramic", says=("Барокен столб! Фасадата почна да се враќа.", "Стиропор од фасада. Плива, значи оригинал."))
def baroque_column(b):
    b.tube([(-1.0, .08, 0), (0, .09, 0), (1.0, .08, 0)], (.24, .23, .21), CREAM, 18)
    for a in range(12):
        t = a / 12 * math.tau
        b.rod((-.98, .08 + .235 * math.cos(t), .235 * math.sin(t)), (.98, .08 + .21 * math.cos(t), .21 * math.sin(t)), .014, (238, 226, 194), 5)
    b.box(1.10, .08, 0, .14, .60, .60, CREAM)
    b.box(-1.10, .08, 0, .18, .58, .58, CREAM)
    for z in (-1, 1):
        b.ring(1.0, .20, z * .22, .08, .035, CREAM, roll=90, n=14, m=6)


@thing(.9, "odd", .7, says=("Лав! Побегнал од мостот.", "Гранит што плива? Само во Скопје."))
def stray_lion(b):
    pallet(b, .04, 1.9, 1.1)
    beast(b, (176, 168, 150), .95, 1.05, .24, .34, (150, 142, 124), .34, .12, tail="thin")
    b.ball(.62, 1.14, 0, .22, .25, .22, (150, 142, 124), 12)


@thing(.5, "odd", .9, says=("Биста на непознат херој. Проверете дали е вашиот дедо.",))
def bronze_bust(b):
    pallet(b, .04)
    b.box(0, .24, 0, .36, .30, .36, (150, 146, 138))
    b.ball(0, .52, 0, .20, .18, .30, BRONZE, 14)
    b.tube([(0, .60, 0), (.01, .72, 0)], (.09, .08), BRONZE, 10)
    b.ball(.02, .86, 0, .13, .16, .115, BRONZE, 14)
    b.ball(.135, .85, 0, .03, .045, .02, BRONZE, 8)
    b.tube([(.11, .79, -.08), (.15, .80, 0), (.11, .79, .08)], (.012, .03, .012), BRONZE, 7)
    b.ball(-.025, .91, 0, .125, .115, .12, (84, 66, 42), 12)


@thing(1.2, "show", .7, "wood", (("Preprodavachka", -.5, .16, .1, 0., None),),
       says=("Повелете, свежо од Вардар!", "Чорапи, батерии, чадори, три за сто!", "На кеј ме бркаат, на вода нема инспекција!"))
def floating_stall(b):
    raft(b, 3.2, 2.2)
    b.box(.45, .70, 0, .8, .05, 1.7, WOOD)
    for x in (.1, .8):
        for z in (-.8, .8):
            b.rod((x, .2, z), (x, 1.95, z), .022, STEEL)
    b.sheet(1.3, 2.0, 2.0, RED, .03, (WHITE, RED), (6, 10), .45)
    for i in range(14):
        b.box(.22 + (i % 3) * .22, .77, -.68 + (i // 3) * .32, .16, .10, .22, (RED, GREEN, YELLOW, BLUE, PINK)[i % 5], yaw=i * 13)


@thing(.45, "odd", 1.2, "plastic", says=("Сандаче со гласачки ливчиња?! Не гледав ништо.",))
def ballot_box(b):
    b.box(0, .10, 0, .42, .40, .42, (176, 196, 204), bevel=.015)
    b.box(0, .31, 0, .44, .03, .44, BLUE)
    b.box(0, .33, 0, .22, .008, .03, BLACK)
    for i in range(6):
        b.box(b.rng.uniform(-.7, .7), .012, b.rng.uniform(-.7, .7), .2, .004, .14, (226, 224, 214), yaw=b.rng.uniform(0, 180), bevel=.001)


@thing(.5, "junk", 1., "wood", says=("„Зграда со поглед на река“. Лифтот замина прв.",))
def for_sale_board(b):
    b.box(0, .05, 0, 1.2, .04, .8, WHITE)
    b.box(0, .072, -.18, 1.0, .008, .2, RED)
    b.box(0, .072, .15, .8, .008, .10, BLACK)
    b.rod((-.7, .03, .2), (-1.4, .02, .3), .03, WOOD)


@thing(.6, "odd", 1.1, says=("Двокатен кукуригу-автобус? Само моделот, за жал.",))
def toy_bus(b):
    b.box(0, .22, 0, 1.1, .56, .34, (190, 34, 32), bevel=.04)
    for y in (.16, .38):
        for z in (-.172, .172):
            b.box(.02, y, z, .95, .12, .01, (60, 72, 80))
    for x in (-.35, .35):
        for z in (-.15, .15):
            b.can(x, -.04, z, .09, .05, BLACK, "z", 12)


@thing(.5, "junk", 1.2)
def garden_gnome(b):
    b.move(0, .05, 0, 0, 66)
    b.tube([(0, -.25, 0), (0, 0, 0), (0, .14, 0)], (.15, .15, .08), BLUE, 12)
    b.ball(0, .22, 0, .09, .09, .09, (214, 164, 132), 10)
    b.ball(.05, .15, 0, .07, .12, .08, WHITE, 10)
    b.tube([(0, .27, 0), (-.03, .54, 0)], (.10, .005), RED, 12)


# ------------------------------------------------------------------ what grows and dies on the banks
@thing(1.7, "junk", .8, "bark")
def driftwood_log(b):
    b.tube([(-1.6, .02, .1), (-.6, .05, 0), (.6, .04, -.06), (1.6, .03, .05)], (.13, .17, .16, .11), (96, 78, 58), 11)
    b.tube([(.3, .12, 0), (.6, .44, .16), (.7, .62, .34)], (.06, .035, .012), (96, 78, 58), 7)
    b.tube([(-.5, .1, 0), (-.8, .30, -.22)], (.05, .02), (96, 78, 58), 7)
    b.can(1.61, .03, .05, .10, .02, (160, 130, 92), "x")


@thing(2.4, "odd", .6, "leaf")
def uprooted_tree(b):
    c = (88, 70, 52)
    b.tube([(-2.2, .10, 0), (-1., .08, .1), (.6, .10, 0), (2., .20, -.2)], (.26, .20, .15, .06), c, 11)
    for i in range(9):
        a = i / 9 * math.tau
        b.tube([(-2.2, .1, 0), (-2.5, .1 + .35 * math.cos(a), .35 * math.sin(a)), (-2.6, .1 + .7 * math.cos(a), .7 * math.sin(a))], (.09, .04, .01), c, 6)
    for i in range(16):
        x = b.rng.uniform(.6, 2.3)
        p = np.array([x, .15 + b.rng.uniform(.0, .75), b.rng.uniform(-.9, .9)])
        b.tube([(x - .3, .13, 0), p], (.03, .008), c, 5)
        b.ball(*p, .32, .20, .30, np.array((78, 102, 44)) * b.rng.uniform(.75, 1.15), 8)


@thing(.7, "junk", 1., "bark")
def branch(b):
    c = (92, 76, 56)
    b.tube([(-.8, .02, 0), (0, .06, .05), (.8, .03, -.1)], (.045, .035, .012), c, 7)
    for x, z in ((-.3, .4), (.1, -.45), (.4, .35)):
        b.tube([(x, .05, 0), (x + .25, .12, z)], (.02, .006), c, 5)
        b.ball(x + .27, .12, z, .13, .04, .10, (104, 112, 50), 7)


@thing(.9, "junk", .6, "leaf")
def reed_island(b):
    b.ball(0, -.02, 0, .85, .12, .6, (74, 66, 40), 14)
    for i in range(60):
        a, r = b.rng.uniform(0, math.tau), b.rng.uniform(0, .7)
        x, z, h = r * math.cos(a), r * .7 * math.sin(a), b.rng.uniform(.5, 1.3)
        b.tube([(x, .03, z), (x + b.rng.uniform(-.1, .1), h * .6, z), (x + b.rng.uniform(-.3, .3), h, z + b.rng.uniform(-.2, .2))], (.012, .009, .002), np.array((112, 128, 58)) * b.rng.uniform(.7, 1.2), 4)
        if i % 7 == 0:
            b.can(x, h * .92, z, .024, .16, BROWN, n=7)


@thing(.5, "junk", .5, "leaf")
def leaf_raft(b):
    for i in range(46):
        a, r = b.rng.uniform(0, math.tau), .6 * math.sqrt(b.rng.uniform())
        b.box(r * math.cos(a), .012 + .004 * (i % 4), r * .7 * math.sin(a), .10, .004, .06, ((150, 104, 40), (112, 78, 34), (120, 124, 50), (168, 128, 50))[i % 4], yaw=b.rng.uniform(0, 180), bevel=.0015)


@thing(.35, "junk", 1., "wood", says=("Кошница со пчели. Не ја буди.",))
def beehive(b):
    b.box(0, .16, 0, .44, .40, .40, (212, 186, 90), bevel=.01)
    b.box(0, .39, 0, .52, .05, .48, STEEL)
    b.box(.225, .06, 0, .01, .03, .22, BLACK)


@thing(.9, "odd", 1., "leaf", says=("Елка со украси! Нова година дојде порано… или доцна.",))
def christmas_tree(b):
    for i in range(6):
        x = -.7 + i * .27
        b.tube([(x, .14, 0), (x + .42, .14, 0)], (.46 - .068 * i, .02), (38, 88, 48), 12, .7)
    b.rod((-.95, .10, 0), (-.7, .12, 0), .05, BROWN)
    for i in range(22):
        f, a = b.rng.uniform(0, 1), b.rng.uniform(-1.4, 1.4)
        r = .44 * (1 - f) + .03
        b.ball(-.66 + f * 1.45, .14 + .72 * r * math.cos(a), r * math.sin(a), .038, .038, .038, (RED, GOLD, BLUE, WHITE)[i % 4], 8)
    b.ball(1.10, .15, 0, .07, .07, .02, GOLD, 8)


# ------------------------------------------------------------------ with animals on board
@thing(1.7, "show", .5, "fur", says=("КОЊ. НА СПЛАВ.", "Воинот го бара коњот по цел плоштад!", "Коњ на сплав! Јавно, а бесплатно."))
def horse_on_raft(b):
    raft(b, 3.4, 2.1)
    beast(b, (112, 66, 38), 1.5, 1.45, .32, .85, (38, 26, 22), .56, .22, legs=(84, 50, 32))
    b.move()
    b.ball(1.02, .26, .5, .3, .1, .22, STRAW, 10)


@thing(1.7, "show", .5, "fur", says=("Бел коњ без принц. Принцот испадна кај Зелен Пазар.",))
def white_horse_on_raft(b):
    raft(b, 3.4, 2.1)
    beast(b, (214, 210, 200), 1.5, 1.45, .32, .85, (176, 170, 158), .56, .22, legs=(190, 184, 172))
    b.box(-.05, 1.62, 0, .5, .05, .62, (120, 30, 44), bevel=.02)


@thing(1.7, "show", .5, "fur", says=("Крава! Млекото пристигнува само.", "Муууу. Тоа беше сè што рече."))
def cow_on_raft(b):
    raft(b, 3.4, 2.1)
    beast(b, (214, 208, 196), 1.32, 1.5, .37, .5, None, .46, .22, ((52, 38, 32), 9), "thin", .08, (206, 170, 150))
    for z in (-1, 1):
        b.tube([(1.10, 1.66, z * .10), (1.10, 1.76, z * .22), (1.16, 1.86, z * .24)], (.03, .022, .006), CREAM, 6)
    b.ball(-.35, .72, 0, .16, .12, .14, PINK, 10)


@thing(1., "show", .8, "fur", says=("Коза на врата. Влезе без да чука.",))
def goat_on_door(b):
    door(b)
    beast(b, (196, 186, 166), .72, .72, .15, .30, None, .26, .07, ears=.05)
    for z in (-1, 1):
        b.tube([(.52, .98, z * .035), (.44, 1.12, z * .06), (.34, 1.14, z * .08)], (.018, .014, .004), BROWN, 6)
    b.tube([(.70, .80, 0), (.71, .68, 0)], (.03, .005), CREAM, 6)


@thing(1.2, "show", .7, "fur", says=("Три овци и ниеден овчар. Како пратеничка група.",))
def sheep_on_raft(b):
    raft(b, 2.6, 2.)
    for x, z, a, c in ((-.3, -.5, 10, CREAM), (.2, .1, -30, CREAM), (-.4, .6, 40, (70, 62, 56))):
        b.move(x, .2, z, a)
        for i in range(12):
            b.ball(b.rng.uniform(-.26, .26), .46 + b.rng.uniform(-.08, .10), b.rng.uniform(-.13, .13), .16, .15, .15, c, 8)
        b.tube([(.34, .60, 0), (.50, .54, 0)], (.085, .05), (60, 52, 48), 9)
        legs4(b, .2, .10, .36, 0., .026, (60, 52, 48))
    b.move()


@thing(1., "show", .8, "fur", says=("Магаре. Единствениот што не брза.",))
def donkey_on_raft(b):
    raft(b, 2.8, 1.9)
    beast(b, (126, 118, 110), 1.10, 1.1, .24, .58, (58, 50, 46), .44, .2, ears=.22, snout=(150, 142, 134))
    for z in (-.34, .34):
        b.box(-.05, .95, z, .5, .36, .2, STRAW, bevel=.05)


@thing(.85, "show", 1., "skin", says=("Свиња во када. Подобар живот од мојот.",))
def pig_in_bathtub(b):
    tub(b)
    b.tube([(-.36, .44, 0), (-.1, .50, 0), (.2, .50, 0), (.38, .52, 0)], (.12, .22, .21, .14), (222, 152, 142), 12)
    b.ball(.46, .60, 0, .16, .14, .14, (222, 152, 142), 12)
    b.can(.62, .57, 0, .055, .05, (206, 126, 120), "x", 10)
    for z in (-1, 1):
        b.tube([(.42, .70, z * .08), (.48, .78, z * .11)], (.05, .01), (206, 130, 122), 6)
        b.ball(.56, .64, z * .07, .014, .014, .012, BLACK, 6)
    for i in range(16):
        b.ball(b.rng.uniform(-.65, .1), .44, b.rng.uniform(-.25, .25), .07, .05, .07, (236, 240, 242), 7)


@thing(.75, "show", .8, "feather", says=("Кокошка на фрижидер. Свежи јајца, ладен старт.",))
def chicken_on_fridge(b):
    fridge(b)
    b.move()
    bird(b, .1, .39, 0, (178, 96, 48), 1.5, comb=RED)
    b.ball(-.35, .40, .05, .045, .035, .035, CREAM, 8)


@thing(.4, "show", .9, "feather", says=("Петел на телевизор: утринска програма.",))
def rooster_on_tv(b):
    old_tv(b)
    b.move()
    bird(b, 0, .44, 0, (150, 52, 30), 1.7, (206, 140, 50), YELLOW, RED, yaw=20)


@thing(.3, "show", 1.3, "fur", says=("Маче во леѓен! Капетан без команда.",))
def cat_in_basin(b):
    b.bowl(0, .18, 0, .32, .24, .32, (70, 128, 170), (54, 100, 136))
    cat(b, 0, .05, 0, (190, 112, 48))


@thing(1., "show", 1., "fur", says=("Куче на мадрац. Лежи, плови, лае.",))
def dog_on_mattress(b):
    mattress(b)
    dog(b, .1, .17, 0, (142, 96, 56), 15, 1.15)


@thing(.6, "show", 1., "fur", says=("Куќичка со куче. Сè вклучено, без кирија.",))
def dog_house(b):
    pallet(b, .04, 1.4, 1.1)
    b.box(-.15, .42, 0, .8, .60, .74, (168, 60, 44), bevel=.01)
    for s in (-1, 1):
        b.box(-.15, .84, s * .22, .96, .04, .56, DARKWOOD, roll=s * 38)
    b.box(.26, .36, 0, .02, .42, .36, BLACK)
    dog(b, .42, .1, 0, (196, 176, 146), 0, .8)


@thing(.5, "odd", 1.4, "feather")
def duck_family(b):
    bird(b, .25, -.07, 0, (112, 84, 58), 1.3, neck=.06)
    for i in range(5):
        bird(b, -.12 - i * .2, -.035, .07 * (-1) ** i, (214, 186, 84), .55, neck=.03, yaw=b.rng.uniform(-20, 20))


@thing(.3, "odd", 1.4, "feather")
def mallards(b):
    bird(b, .2, -.08, .15, (150, 146, 138), 1.35, (30, 92, 62), YELLOW, neck=.07)
    bird(b, -.2, -.08, -.2, (116, 88, 60), 1.3, neck=.06, yaw=15)


@thing(.6, "odd", 1.2, "feather", says=("Лебед! Или гуска со самодоверба.",))
def swan(b):
    b.tube([(-.62, .30, 0), (-.35, .18, 0), (0, .12, 0), (.32, .14, 0), (.46, .18, 0)], (.03, .20, .26, .20, .08), WHITE, 14)
    b.tube([(.42, .20, 0), (.56, .42, 0), (.46, .66, 0), (.52, .82, 0), (.62, .82, 0)], (.075, .05, .042, .05, .042), WHITE, 10)
    b.tube([(.64, .82, 0), (.76, .77, 0)], (.03, .012), ORANGE, 7)
    for z in (-1, 1):
        b.ball(-.12, .24, z * .17, .40, .16, .08, (236, 236, 232), 12, pitch=-8)
        b.ball(.635, .845, z * .03, .01, .01, .008, BLACK, 6)


@thing(1.6, "odd", .8, "bark", says=("Желка на трупец. Побрза од автобусот 57.",))
def turtle_on_log(b):
    driftwood_log(b)
    for x, s in ((-.35, 1.), (-.85, .75)):
        b.ball(x, .22, 0, .17 * s, .10 * s, .13 * s, (74, 82, 46), 12)
        b.tube([(x + .14 * s, .22, 0), (x + .27 * s, .28, 0)], (.035 * s, .03 * s), (98, 104, 60), 7)


@thing(1.6, "odd", .8, "feather", says=("Чапја на трупец. Лови, ама со стил.",))
def heron_on_log(b):
    driftwood_log(b)
    b.move(-.2, .16, 0)
    for z in (-.04, .04):
        b.rod((0, 0, z), (.02, .46, z * .6), .009, (120, 110, 70), 5)
    b.tube([(-.32, .46, 0), (-.1, .54, 0), (.1, .60, 0), (.16, .66, 0)], (.02, .10, .09, .05), (138, 146, 156), 10)
    b.tube([(.14, .64, 0), (.22, .82, 0), (.12, .98, 0), (.18, 1.10, 0)], (.045, .03, .025, .035), (206, 208, 208), 8)
    b.tube([(.20, 1.10, 0), (.42, 1.06, 0)], (.018, .004), YELLOW, 6)
    b.move()


@thing(.2, "odd", 1.4, "leaf", says=("Жаба на лубеница. Принцот си најде јахта.",))
def frog_on_watermelon(b):
    watermelon(b)
    b.ball(0, .21, 0, .06, .04, .045, (88, 142, 52), 10)
    for z in (-1, 1):
        b.ball(.035, .25, z * .024, .016, .018, .014, (150, 180, 80), 7)
        b.tube([(-.03, .20, z * .04), (-.01, .22, z * .075), (.03, .19, z * .07)], .013, (88, 142, 52), 5)


@thing(.35, "odd", 1.2, "feather", says=("Гулаб на гума. Плоштадот му здосади.",))
def pigeon_on_tyre(b):
    tyre(b)
    bird(b, .24, .15, 0, (120, 124, 136), 1.1, (72, 90, 104), (60, 56, 56), yaw=70)


@thing(.5, "show", .8, "feather", says=("Штрк со гнездо! Јавете на породилиште.",))
def stork_nest(b):
    for i in range(70):
        a = b.rng.uniform(0, math.tau)
        r = b.rng.uniform(.30, .55)
        b.rod((r * math.cos(a), b.rng.uniform(0, .3), r * math.sin(a)), (r * math.cos(a + 1.), b.rng.uniform(0, .3), r * math.sin(a + 1.)), .012, np.array(BROWN) * b.rng.uniform(.8, 1.3), 4)
    b.can(0, .10, 0, .45, .2, (110, 86, 56), n=16)
    b.move(0, .22, 0)
    for z in (-.05, .05):
        b.rod((0, 0, z), (.0, .46, z * .7), .012, RED, 6)
    b.tube([(-.42, .48, 0), (-.18, .54, 0), (.12, .60, 0), (.22, .68, 0)], (.03, .13, .13, .07), WHITE, 11)
    b.ball(-.32, .52, 0, .20, .08, .10, BLACK, 10)
    b.tube([(.20, .66, 0), (.30, .88, 0), (.28, 1.02, 0)], (.06, .04, .05), WHITE, 9)
    b.tube([(.32, 1.02, 0), (.62, .92, 0)], (.028, .006), RED, 7)
    b.move()


# ------------------------------------------------------------------ with people on board
@thing(1.1, "show", .8, "cloth", (("Penzioner", -.05, .20, 0., 0., "sit_cross"),),
       says=("Јас одам на море. Вие чекајте автобус.", "Кој ќе ми го донесе весникот?", "Седам, пловам, пензија!"))
def grandpa_armchair(b):
    raft(b, 2.4, 1.8)
    b.move(0, .18, 0)
    armchair(b)
    b.move()
    b.rod((.7, .2, .6), (.7, .75, .6), .02, DARKWOOD)
    b.can(.7, .76, .6, .24, .03, DARKWOOD)
    b.can(.7, .82, .6, .04, .08, WHITE)


@thing(1.8, "show", .6, "wood", (("Kafana Chicko", .2, .19, -.6, 90., None), ("Student", -.9, .19, .35, 20., None), ("Nevesta", .95, .19, .2, 180., None)),
       says=("Опааа! Свадба на вода!", "Музика до Солун, нека плаќа кумот!", "Невестата кажа: или Вардар или ништо!"))
def wedding_raft(b):
    raft(b, 4., 2.8)
    b.move(-1.3, .32, -.8, 40)
    tapan_drum(b)
    b.move(1.2, .2, -.9)
    b.can(0, .36, 0, .34, .04, WHITE, n=20)
    b.rod((0, 0, 0), (0, .36, 0), .03, WHITE)
    for i, r in enumerate((.2, .14, .08)):
        b.can(0, .45 + i * .13, 0, r, .13, (240, 232, 226), n=18)
    b.move()
    for x, z in ((-1.8, -1.2), (1.8, -1.2), (1.8, 1.2), (-1.8, 1.2)):
        b.rod((x, .2, z), (x, 1.9, z), .025, WHITE)
    for a, c in (((-1.8, -1.2), (1.8, -1.2)), ((1.8, -1.2), (1.8, 1.2)), ((1.8, 1.2), (-1.8, 1.2)), ((-1.8, 1.2), (-1.8, -1.2))):
        for f in np.linspace(.08, .92, 9):
            y = 1.88 - .28 * math.sin(f * math.pi)
            b.ball(a[0] + (c[0] - a[0]) * f, y, a[1] + (c[1] - a[1]) * f, .05, .05, .05, (RED, YELLOW, GREEN, BLUE)[int(f * 9) % 4], 7)


@thing(1.2, "show", .7, "wood", (("Penzioner", -.62, .32, 0., 0., "sit"), ("Chichko", .62, .32, 0., 180., "sit")),
       says=("Дама за Б7 и во Велес сум маж.", "Партијата трае од Матка.", "Не нишај, ќе ми ја мрднеш кралицата!"))
def chess_raft(b):
    raft(b, 2.8, 2.)
    for x in (-.62, .62):
        b.box(x, .26, 0, .42, .12, .5, WOOD)
    b.box(0, .42, 0, .5, .5, .5, DARKWOOD, bevel=.01)
    b.move(0, .64, 0)
    chessboard(b)


@thing(.95, "show", 1., "plastic", (("Turist", -.1, .15, 0., 0., "sit"),),
       says=("Is this the way to Ohrid?", "Very authentic! Five stars!", "The map says: continue straight 400 kilometres."))
def tourist_lilo(b):
    air_mattress(b)


@thing(.9, "show", .9, "ceramic", (("Gastarbajter", -.1, .10, 0., 0., "sit"),),
       says=("Од Малме до Скопје, цело време низводно!", "Во Шведска ова го викаат спа!", "Кој е викендашот со бран?!"))
def man_in_bathtub(b):
    tub(b)
    b.rod((-.2, .55, .3), (.6, .30, .95), .018, WOOD)
    b.box(.68, .24, 1.0, .28, .02, .16, WOOD, yaw=-40)
    for i in range(22):
        b.ball(b.rng.uniform(-.1, .7), .43, b.rng.uniform(-.28, .28), .07, .05, .07, (238, 241, 242), 7)


@thing(1.3, "show", .7, "wood", (("Navivach", -.4, .19, -.3, 0., None), ("Navivachka", .3, .19, .35, 30., None)),
       says=("Кој не скока, ќе се удави!", "Ајде Вардар! Буквално!", "Гостување во Велес, превоз обезбеден!"))
def fan_raft(b):
    raft(b, 2.9, 2.2)
    b.rod((-1.1, .2, .8), (-1.1, 2.6, .8), .025, WOOD)
    b.move(-.55, 2.2, .8, 0, 0, 90)
    b.sheet(1.1, .7, 0, RED, .04, (RED, BLACK), (8, 6))
    b.move()


@thing(1.2, "show", .7, "wood", (("Programerka", -.2, .32, 0., 0., "sit"),),
       says=("Работа од дома. Домот отплови.", "Интернетот ми е на брана.", "Сум на состанок! Мјутирајте ја реката!"))
def remote_office(b):
    raft(b, 2.6, 2.)
    b.box(-.25, .27, 0, .44, .14, .5, BLACK, bevel=.04)
    b.box(.5, .74, 0, .6, .04, 1.2, WOOD)
    for x in (.25, .75):
        for z in (-.54, .54):
            b.rod((x, .2, z), (x, .72, z), .018, STEEL)
    b.box(.42, .775, 0, .24, .015, .34, GREY)
    b.box(.56, .89, 0, .015, .22, .34, BLACK, pitch=-12)
    b.box(.55, .89, 0, .012, .19, .31, (150, 190, 220), pitch=-12)
    b.can(.4, .81, .4, .035, .09, WHITE)


@thing(1.1, "show", .8, "wood", (("Biznismen", -.1, .19, 0., 0., None),),
       says=("Купив стан со поглед на Вардар. Прецизно.", "Инвестиција! Кејот ќе расте!", "Имате ли пет минути за недвижност?"))
def businessman_door(b):
    raft(b, 2.4, 1.6)
    b.move(.75, .30, .4, 20)
    suitcase(b)
    b.move()


@thing(1.4, "show", .7, "wood", (("Pop", -.3, .19, 0., 0., None),), says=("Мир на реката и на сите што пловат.", "Чедо, врати се на брегот."))
def priest_raft(b):
    raft(b, 2.8, 1.9)
    b.can(.7, .34, 0, .26, .3, GOLD, n=18)
    b.can(.7, .49, 0, .22, .02, (120, 150, 160), n=16)


# ------------------------------------------------------------------ cheeky
@thing(1.1, "odd", .8, "wood", says=("Ковчег! …се слуша грчење одвнатре.",))
def vampire_coffin(b):
    b.tube([(-1.0, .10, 0), (.45, .10, 0), (1.0, .10, 0)], (.34, .50, .32), (52, 32, 26), 4, .55)
    b.box(.1, .30, 0, 1.0, .02, .05, GOLD)
    b.box(.35, .30, 0, .05, .02, .42, GOLD)


@thing(.45, "odd", .9, says=("Снешко! Се топи од срам.",))
def snowman(b):
    b.can(0, .02, 0, .6, .12, (206, 222, 230), n=18)
    b.ball(0, .32, 0, .34, .30, .34, (232, 238, 242), 16)
    b.ball(0, .74, 0, .23, .22, .23, (236, 241, 244), 14)
    b.tube([(.21, .75, 0), (.40, .74, 0)], (.03, .005), ORANGE, 7)
    for z in (-.08, .08):
        b.ball(.20, .82, z, .022, .022, .022, BLACK, 6)
    b.can(0, .98, 0, .15, .18, BLACK)
    b.can(0, .90, 0, .24, .02, BLACK, n=16)
    for z in (-1, 1):
        b.rod((0, .42, z * .3), (.1, .62, z * .75), .013, BROWN, 5)


@thing(.8, "odd", .8, says=("Летечка чинија! Паднала пред да плати паркинг.",))
def flying_saucer(b):
    b.ball(0, .14, 0, .85, .20, .85, (168, 174, 178), 24)
    b.ball(0, .24, 0, .36, .34, .36, (124, 176, 168), 16, half=.05)
    for i in range(10):
        a = i / 10 * math.tau
        b.ball(.70 * math.cos(a), .20, .70 * math.sin(a), .05, .04, .05, (RED, YELLOW, GREEN)[i % 3], 7)


@thing(1.5, "odd", .7, "skin", says=("АЈКУЛА! …од картон. Ама се исплашив.",))
def cardboard_shark(b):
    b.tube([(-.15, -.05, 0), (.0, .25, 0), (-.22, .62, 0)], (.42, .26, .02), (96, 106, 114), 10, .14)
    b.tube([(-1.25, .0, 0), (-1.35, .22, 0)], (.18, .02), (96, 106, 114), 8, .2)


@thing(.4, "odd", 1., "rubber")
def lost_scuba(b):
    b.ball(0, .06, 0, .15, .13, .13, BLACK, 12)
    b.box(.12, .09, 0, .05, .11, .2, (90, 150, 170), bevel=.02)
    b.tube([(0, .05, .13), (.02, .25, .15), (.04, .42, .15)], .017, YELLOW, 7)


@thing(.75, "odd", 1., "plastic", says=("Тобоган за на вода. Дете, каде си?",))
def playground_slide(b):
    b.tube([(-.7, .62, 0), (-.3, .40, 0), (.2, .16, 0), (.7, .06, 0)], .26, YELLOW, 10, .25)
    for z in (-.2, .2):
        b.rod((-.7, .6, z), (-.85, -.05, z), .025, RED)
    for y in (.15, .35):
        b.rod((-.82 + .1 * y, y, -.2), (-.82 + .1 * y, y, .2), .018, RED)


@thing(.55, "odd", 1., "plastic")
def toy_castle(b):
    b.box(0, .16, 0, .7, .36, .7, (170, 164, 150), bevel=.01)
    for x in (-.35, .35):
        for z in (-.35, .35):
            b.can(x, .28, z, .12, .62, (184, 178, 162), n=12)
            b.tube([(x, .59, z), (x, .84, z)], (.15, .005), RED, 12)


@thing(.35, "odd", 1.1, "paper", says=("Хартиено бротче од фактура за струја. Тешко, ама плива.",))
def paper_boat(b):
    c = (228, 226, 216)
    hull(b, .7, .34, .20, c, c)
    b.tube([(0, .05, 0), (0, .40, 0)], (.17, .005), c, 4, .35)


JUNK = [k for k, t in THINGS.items() if t.kind == "junk"]
ODD = [k for k, t in THINGS.items() if t.kind == "odd"]
SHOW = [k for k, t in THINGS.items() if t.kind == "show"]
SMALL = [k for k in JUNK if THINGS[k].size < .5]


def fish(b):
    """A chub in the air (riverlife.py)."""
    b.tube([(-.165, 0, 0), (-.11, 0, 0), (-.03, .002, 0), (.05, .004, 0), (.11, .001, 0), (.15, -.004, 0)], [.007, .017, .031, .034, .025, .006], (150, 152, 132), n=10, flat=1.5)
    for up in (-1, 1):
        b.box(-.185, .022 * up, 0, .075, .022, .006, (112, 92, 62), pitch=-38 * up)
    b.box(.0, .052, 0, .06, .03, .005, (112, 92, 62))
    b.box(-.02, -.050, 0, .04, .025, .005, (160, 84, 50))


def arrays(key):
    """-> position, normal, colour of a thing."""
    b = Build(sum(map(ord, key)))
    (THINGS[key].make if key in THINGS else fish)(b)
    return b.arrays()
