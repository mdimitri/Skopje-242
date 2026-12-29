"""Procedural street furniture: traffic lights, signs, crosswalks, bridge parapets, bus stops, benches, bins.

Called by build_world.py once the routing graph exists. Everything is derived from the road graph, so it also
works on the synthetic demo city. Geometry is plain numpy triangles (material 'solid', vertex colours).
"""
import bisect
import math
import random

import numpy as np

import par
import segindex
import roads3d
from roadwidth import has_sidewalk, lane_bounds, lane_count as lanes_n
from progress import frac, span

SUN = np.array([-0.45, 0.80, -0.40])
SUN = SUN / np.linalg.norm(SUN)
RANK = {"motorway": 6, "trunk": 5, "primary": 4, "secondary": 3, "tertiary": 2, "unclassified": 1, "residential": 1,
        "living_street": 0, "service": 0}


_SX, _SY, _SZ = (float(v) for v in SUN)


def _sh(n):
    return 0.52 + 0.55 * max(0.0, n[0] * _SX + n[1] * _SY + n[2] * _SZ)


class G:
    """Triangle soup builder for one prop. x east, y up, z south."""

    def __init__(self):
        self.p, self.c = [], []

    def tri(self, a, b, c, col, n):
        s = _sh(n)
        self.p += [a, b, c]
        r, g, b = col
        self.c += [(min(255, r * s), min(255, g * s), min(255, b * s), 255)] * 3

    def quad(self, a, b, c, d, col, n):
        self.tri(a, b, c, col, n)
        self.tri(a, c, d, col, n)

    def box(self, cx, y0, cz, sx, sy, sz, col, yaw=0.0):
        ca, sa = math.cos(yaw), math.sin(yaw)
        hx, hz = sx / 2, sz / 2
        w = [(cx + ca * x - sa * z, cz + sa * x + ca * z) for x, z in ((-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz))]
        for i in range(4):
            a, b = w[i], w[(i + 1) % 4]
            nx, nz = b[1] - a[1], -(b[0] - a[0])
            l = math.hypot(nx, nz) or 1.0
            self.quad((a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y0 + sy, b[1]), (a[0], y0 + sy, a[1]), col, (nx / l, 0, nz / l))
        self.quad((w[0][0], y0 + sy, w[0][1]), (w[1][0], y0 + sy, w[1][1]), (w[2][0], y0 + sy, w[2][1]),
                  (w[3][0], y0 + sy, w[3][1]), col, (0, 1, 0))

    def vpoly(self, cx, cy, cz, fx, fz, pts, col, off=0.0):
        """Vertical polygon (fan) in the plane facing (fx, fz); pts are (u, v) with u along the plate's right."""
        tx, tz = -fz, fx
        n = (fx, 0, fz)
        P = [(cx + fx * off + tx * u, cy + v, cz + fz * off + tz * u) for u, v in pts]
        for i in range(1, len(P) - 1):
            self.tri(P[0], P[i], P[i + 1], col, n)

    def out(self):
        pos = np.array(self.p, np.float32)
        return pos, np.zeros((len(pos), 2), np.float32), np.array(self.c, np.uint8)


def _ngon(r, n, rot=0.0, cy=0.0):
    return [(r * math.cos(rot + 2 * math.pi * i / n), cy + r * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]


def signal_pole(x, z, fx, fz, rx, rz, lit, arm=0.75, mast=False, extra=()):
    """Kerb pole with a European signal head hanging over the road (black housing, white-edged backplate, a visor over each lamp, bracket
    arm); mast=True: a tall pole whose arm reaches `arm` m over the lanes and carries the head. The head faces (fx, fz) and is turned to it."""
    g = G()
    col = (62, 64, 70)
    hb = 4.75 if mast else 2.95                                 # underside of the housing
    yaw = math.atan2(fx, -fz)                                   # local x of a box = the plate's right (-fz, fx)
    g.box(x, 0, z, 0.2 if mast else 0.14, 6.1 if mast else 3.9, 0.2 if mast else 0.14, col)
    g.box(x, 0, z, 0.3 if mast else 0.22, 0.3, 0.3 if mast else 0.22, col)           # base plate
    ay = 5.75 if mast else 3.55                                 # arm height; the heads are hung from it
    reach = max((arm,) + tuple(extra))
    ex, ez = -rx * reach, -rz * reach
    g.box(x + ex / 2, ay, z + ez / 2, math.hypot(ex, ez), 0.12 if mast else 0.07, 0.14 if mast else 0.08, col, math.atan2(ez, ex))
    t = (-fz, fx)
    cols = ((230, 40, 40), (240, 190, 30), (50, 220, 90))
    for off in (arm,) + tuple(extra):                           # one head over each group of lanes
        hx, hz = x - rx * off, z - rz * off                     # housing hangs over the road
        g.box(hx - fx * 0.14, hb - 0.16, hz - fz * 0.14, 0.7, 1.4, 0.03, (236, 236, 228), yaw)     # backplate: white edge ...
        g.box(hx - fx * 0.125, hb - 0.12, hz - fz * 0.125, 0.6, 1.32, 0.03, (22, 22, 26), yaw)     # ... black centre
        g.box(hx, hb, hz, 0.3, 1.05, 0.26, (28, 28, 32), yaw)
        for k, c in enumerate(cols):
            on = (k == lit)                                     # lit = -1: all dark, the game draws the live lamp
            cc = c if on else tuple(int(v * 0.22) for v in c)
            ly = hb + 0.05 + 0.30 * (2 - k) + 0.12
            g.vpoly(hx, ly, hz, fx, fz, _ngon(0.105, 10, 0.3), cc, 0.14)
            vx, vz = hx + fx * 0.22, hz + fz * 0.22             # visor: roof and two cheeks projecting from above the lamp
            g.box(vx, ly + 0.11, vz, 0.27, 0.03, 0.2, (24, 24, 28), yaw)
            for sd in (-1, 1):
                g.box(vx + t[0] * 0.13 * sd, ly - 0.02, vz + t[1] * 0.13 * sd, 0.03, 0.15, 0.2, (24, 24, 28), yaw)
        if lit >= 0:
            g.box(hx, hb + 1.05, hz, 0.24, 0.05, 0.22, tuple(cols[lit]), yaw)    # lit lamp is also visible from above
    return g


_BUS_GLYPHS = {"B": ("110", "101", "110", "101", "110"), "U": ("101", "101", "101", "101", "111"),
               "S": ("111", "100", "111", "001", "111")}


_AD_PALETTES = (((200, 30, 40), (245, 245, 240), (250, 200, 30)), ((30, 90, 190), (245, 245, 240), (240, 130, 30)),
                ((20, 150, 80), (245, 245, 240), (30, 30, 34)), ((240, 190, 30), (30, 30, 34), (200, 30, 40)),
                ((120, 40, 150), (245, 245, 240), (250, 200, 30)), ((30, 30, 34), (240, 240, 235), (230, 60, 60)))


def billboard(x, z, fx, fz, style):
    """Roadside advertising board on one thick pole: 4 x 2 m panel, frame, two lamps on top; (fx, fz) faces the traffic. The art is flat
    colour blocks (a band, a big word-like bar, a product circle) painted on both faces."""
    g = G()
    col = (62, 64, 70)
    bg, fg, ac = _AD_PALETTES[style % len(_AD_PALETTES)]
    yaw = math.atan2(fx, -fz)
    g.box(x, 0, z, 0.35, 4.6, 0.35, col)
    g.box(x, 4.6, z, 4.3, 2.3, 0.22, col, yaw)                      # frame
    for sd in (1, -1):
        ffx, ffz = fx * sd, fz * sd
        g.vpoly(x, 4.75, z, ffx, ffz, [(-2.0, 0.0), (2.0, 0.0), (2.0, 2.0), (-2.0, 2.0)], bg, 0.12)
        g.vpoly(x, 4.75, z, ffx, ffz, [(-2.0, 0.0), (2.0, 0.0), (2.0, 0.45), (-2.0, 0.45)], ac, 0.125)
        g.vpoly(x, 4.75, z, ffx, ffz, [(-1.8, 1.0), (0.4, 1.0), (0.4, 1.55), (-1.8, 1.55)], fg, 0.125)
        g.vpoly(x, 4.75, z, ffx, ffz, [(-1.8, 0.65), (-0.5, 0.65), (-0.5, 0.85), (-1.8, 0.85)], fg, 0.125)
        g.vpoly(x, 4.75, z, ffx, ffz, [(1.25 + u, 1.35 + v) for u, v in _ngon(0.55, 14)], fg, 0.125)
        g.vpoly(x, 4.75, z, ffx, ffz, [(1.25 + u, 1.35 + v) for u, v in _ngon(0.33, 14)], ac, 0.13)
    for k in (-1.4, 0.0, 1.4):                                       # lamp hoods on top
        g.box(x - fz * k, 6.9, z + fx * k, 0.3, 0.12, 0.3, (40, 40, 44), yaw)
    return g


def bus_text(x, z, tx, tz, hs=None):
    """White BUS painted on the road at (x, z) for traffic driving along (tx, tz): the first letter nearest the driver, tops pointing ahead; hs(x, z) = terrain height, so the letters follow a sloping road."""
    g = G()
    h0 = hs(x, z) if hs else 0.0
    rx, rz = -tz, tx                                           # across the lane
    cw, ch, gap = 0.3, 0.42, 0.7
    for li, ch_ in enumerate("SUB"):                            # read top to bottom, so the word's first letter is the farthest one
        base = (li - 1) * (5 * ch + gap)
        for row, bits in enumerate(_BUS_GLYPHS[ch_]):
            along = base + (2 - row) * ch
            for col in range(3):
                if bits[col] == "1":
                    across = (col - 1) * cw
                    bx, bz = x + tx * along + rx * across, z + tz * along + rz * across
                    y_ = 0.15 + (hs(bx, bz) - h0 if hs else 0.0)             # a flat quad facing up (a box's own top faces down seen from above)
                    c_ = [(bx + tx * du + rx * dv, y_, bz + tz * du + rz * dv) for du, dv in ((-ch / 2, -cw / 2), (ch / 2, -cw / 2), (ch / 2, cw / 2), (-ch / 2, cw / 2))]
                    g.quad(c_[0], c_[3], c_[2], c_[1], (236, 234, 224), (0, 1, 0))
    return g


def sign(x, z, fx, fz, kind):
    g = G()
    g.box(x, 0, z, 0.08, 2.5, 0.08, (150, 152, 158))
    cy = 2.75
    if kind == "stop":
        g.vpoly(x, cy, z, fx, fz, _ngon(0.42, 8, math.pi / 8), (200, 28, 30), 0.06)
        g.vpoly(x, cy, z, fx, fz, [(-0.30, -0.06), (0.30, -0.06), (0.30, 0.06), (-0.30, 0.06)], (240, 240, 240), 0.07)
    elif kind == "yield":
        g.vpoly(x, cy, z, fx, fz, [(-0.5, 0.42), (0.5, 0.42), (0.0, -0.4)], (200, 28, 30), 0.06)
        g.vpoly(x, cy, z, fx, fz, [(-0.3, 0.32), (0.3, 0.32), (0.0, -0.12)], (245, 245, 245), 0.07)
    elif kind == "priority":
        g.vpoly(x, cy, z, fx, fz, [(0, 0.5), (0.5, 0), (0, -0.5), (-0.5, 0)], (245, 245, 245), 0.06)
        g.vpoly(x, cy, z, fx, fz, [(0, 0.4), (0.4, 0), (0, -0.4), (-0.4, 0)], (240, 190, 20), 0.07)
    elif kind.startswith("speed"):
        g.vpoly(x, cy, z, fx, fz, _ngon(0.4, 12), (200, 28, 30), 0.06)
        g.vpoly(x, cy, z, fx, fz, _ngon(0.30, 12), (245, 245, 245), 0.07)
        g.vpoly(x, cy, z, fx, fz, [(-0.16, -0.08), (0.16, -0.08), (0.16, 0.08), (-0.16, 0.08)], (30, 30, 34), 0.08)
    elif kind == "cross":
        g.vpoly(x, cy, z, fx, fz, [(-0.4, -0.4), (0.4, -0.4), (0.4, 0.4), (-0.4, 0.4)], (30, 90, 190), 0.06)
        g.vpoly(x, cy, z, fx, fz, [(0, 0.28), (0.28, -0.26), (-0.28, -0.26)], (245, 245, 245), 0.07)
    elif kind == "oneway":
        g.vpoly(x, cy, z, fx, fz, [(-0.4, -0.4), (0.4, -0.4), (0.4, 0.4), (-0.4, 0.4)], (30, 90, 190), 0.06)
        g.vpoly(x, cy, z, fx, fz, [(-0.07, -0.3), (0.07, -0.3), (0.07, 0.05), (-0.07, 0.05)], (245, 245, 245), 0.07)
        g.vpoly(x, cy, z, fx, fz, [(-0.24, 0.05), (0.24, 0.05), (0.0, 0.32)], (245, 245, 245), 0.07)
    elif kind == "noentry":
        g.vpoly(x, cy, z, fx, fz, _ngon(0.4, 12), (200, 28, 30), 0.06)
        g.vpoly(x, cy, z, fx, fz, [(-0.3, -0.07), (0.3, -0.07), (0.3, 0.07), (-0.3, 0.07)], (245, 245, 245), 0.07)
    elif kind == "rail":
        g.vpoly(x, cy, z, fx, fz, [(-0.5, 0.42), (0.5, 0.42), (0.0, -0.4)], (200, 28, 30), 0.06)
        g.vpoly(x, cy, z, fx, fz, [(-0.3, 0.32), (0.3, 0.32), (0.0, -0.12)], (245, 245, 245), 0.07)
        for sg in (1, -1):
            g.vpoly(x, cy, z, fx, fz, [(-0.2, 0.2 * sg + 0.04), (0.2, -0.2 * sg + 0.04), (0.2, -0.2 * sg + 0.1), (-0.2, 0.2 * sg + 0.1)], (30, 30, 34), 0.08)
    elif kind == "bus":
        g.vpoly(x, cy, z, fx, fz, _ngon(0.4, 12), (30, 90, 190), 0.06)
        g.vpoly(x, cy, z, fx, fz, [(-0.24, -0.16), (0.24, -0.16), (0.24, 0.16), (-0.24, 0.16)], (245, 245, 245), 0.07)
    return g


def bus_shelter(x, z, yaw):
    g = G()
    ca, sa = math.cos(yaw), math.sin(yaw)          # along the road
    nx, nz = -sa, ca                                # towards the road side is +n or -n; we put the back wall on -n
    g.box(x, 2.45, z, 4.8, 0.1, 2.0, (50, 110, 130), yaw)                                    # bigger shelter (round 31): 4.8 m long
    for s in (-1, 0, 1):
        g.box(x + ca * 2.3 * s, 0, z + sa * 2.3 * s, 0.1, 2.5, 0.1, (60, 62, 68))
    g.box(x - nx * 0.8, 0.4, z - nz * 0.8, 4.6, 1.9, 0.05, (150, 200, 215), yaw)             # glass back wall
    for s in (-1, 1):
        g.box(x + ca * 1.15 * s - nx * 0.4, 0.0, z + sa * 1.15 * s - nz * 0.4, 1.8, 0.45, 0.45, (120, 84, 56), yaw)   # two benches
    return g


def bench(x, z, yaw):
    g = G()
    g.box(x, 0.4, z, 1.6, 0.07, 0.45, (130, 90, 56), yaw)
    ca, sa = math.cos(yaw), math.sin(yaw)
    g.box(x - sa * 0.22, 0.6, z + ca * 0.22, 1.6, 0.3, 0.06, (120, 82, 50), yaw)
    for s in (-0.7, 0.7):
        g.box(x + ca * s, 0.0, z + sa * s, 0.08, 0.4, 0.4, (60, 62, 66), yaw)
    return g


def bin_geo(x, z):
    g = G()
    g.box(x, 0, z, 0.42, 0.9, 0.42, (44, 100, 64))
    g.box(x, 0.9, z, 0.46, 0.06, 0.46, (30, 34, 34))
    return g


def parapet(x, z, yaw, length):
    g = G()
    g.box(x, 0, z, length, 0.95, 0.5, (192, 184, 166), yaw)
    g.box(x, 0.95, z, length, 0.08, 0.62, (146, 142, 130), yaw)
    return g


def _walk_rail_ends(roads):
    """Signed extension to the meeting point of two rails around a stair landing."""
    ends = {}
    for i, rd in enumerate(roads):
        if not rd["bridge"] or rd["drive"] or not rd["walk"] or rd.get("on_pavement"):
            continue
        pts = rd["pts"]
        if len(pts) < 2:
            continue
        for p, q in ((pts[0], pts[1]), (pts[-1], pts[-2])):
            length = math.dist(p, q)
            if length > .1:
                ends.setdefault(tuple(p), []).append((i, (q[0]-p[0])/length, (q[1]-p[1])/length, rd["w"]/2))
    result = {}
    for p, arms in ends.items():
        if len(arms) != 2:
            continue
        for (i, ax, ay, width), (_, bx, by, other) in (arms, arms[::-1]):
            cross = ax*by - ay*bx
            if abs(cross) > .25:
                inset = (other + width*(ax*bx + ay*by)) / cross
                result[i, p] = max(-2., min(2., inset))
    return result


STOPS = []          # shelters placed by build(): (x, y, road dir x, road dir y, kerb x, kerb y, name)
def plan_lights(edges, inc):
    """Which junctions get traffic lights, from the road network alone: nodes joined by short links (the two halves of a boulevard
    crossing, slip roads) form one junction; it is signalised when enough significant roads / lanes meet in it for the crossing flows
    to conflict (two real roads crossing, a boulevard meeting anything, three or more mid-size arms), never for a lone side street
    onto a through road or a ramp merge.  Returns (set of lit nodes, node -> junction id)."""
    nodes = [n for n, lst in inc.items() if len(lst) >= 3]
    par = {n: n for n in nodes}

    def find(n):
        while par[n] != n:
            par[n] = par[par[n]]
            n = par[n]
        return n

    for n in nodes:
        for ei, end in inc[n]:
            e = edges[ei]
            o = e["b"] if end == 0 else e["a"]
            if o in par and e["len"] < 45.0:
                par[find(n)] = find(o)
    groups = {}
    for n in nodes:
        groups.setdefault(find(n), []).append(n)
    cand = []
    for gid, mem in groups.items():
        ms = set(mem)
        arms = []
        for n in mem:
            for ei, end in inc[n]:
                e = edges[ei]
                if (e["b"] if end == 0 else e["a"]) in ms and e["len"] < 45.0:
                    continue                                           # internal link
                p0, p1 = (e["pts"][0], e["pts"][1]) if end == 0 else (e["pts"][-1], e["pts"][-2])
                dl = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) or 1.0
                arms.append((RANK[e["cls"]], lanes_n(e), e["w"], e["cls"].endswith("_link"), e["len"],
                             e["ow"], (not e["ow"]) or end == 1, (not e["ow"]) or end == 0, (p1[0] - p0[0]) / dl, (p1[1] - p0[1]) / dl))
        arms = [a for a in arms if a[0] >= 1]                          # service roads and yards (car parks, petrol stations) never get lights
        if len(arms) < 3:
            continue
        top = max(a[0] for a in arms)
        big = [a for a in arms if a[0] == top]
        if len(big) == 2 and all(a[5] for a in big) and sum(a[6] for a in big) == 1 and sum(a[7] for a in big) == 1:
            ain, aout = (big[0], big[1]) if big[0][6] else (big[1], big[0])
            tx, ty = aout[8] - ain[8], aout[9] - ain[9]                # one carriageway of a boulevard flows straight through:
            sides = {1 if tx * a[9] - ty * a[8] > 0 else -1 for a in arms if a not in big}
            if len(sides) <= 1:
                continue                                               # side streets only on one side, nobody crosses it: right in, right out
        n2 = sum(1 for a in arms if a[0] >= 2)
        n3 = sum(1 for a in arms if a[0] >= 3)
        maxw = max(a[2] for a in arms)
        multi = sum(1 for a in arms if a[1] >= 2)
        links = sum(1 for a in arms if a[3])
        if links and len(arms) <= 3:
            continue                                                   # a ramp joining a road: a merge, not a crossing
        if min(a[4] for a in arms) < 6.0:
            pass
        bigs = [a for a in arms if a[0] >= 2]
        smalls = [a for a in arms if a[0] < 2]
        if smalls and bigs:                                            # which side(s) of the big road the small streets join from
            ux, uy = bigs[0][8], bigs[0][9]
            sides = {1 if ux * a[9] - uy * a[8] > 0 else -1 for a in smalls}
        else:
            sides = set()
        if len(bigs) == 4 and all(a[5] for a in bigs) and smalls and len(sides) <= 1:
            lit = False                                                # small streets joining one divided boulevard from one side: signs
        elif len(bigs) >= 3:
            lit = True                                                 # two real roads meet
        elif len(bigs) == 2:
            lit = top >= 3 and len(sides) == 2                         # a small street crossing a big road right through it
        else:
            lit = False                                                # small roads merging: signed priority, no lights
        if not lit:
            continue
        score = sum(a[0] + a[1] for a in arms)
        pts = [edges[inc[n][0][0]]["pts"][0] if inc[n][0][1] == 0 else edges[inc[n][0][0]]["pts"][-1] for n in mem]
        cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        cand.append((score, gid, mem, cx, cy))
    cand.sort(key=lambda c: -c[0])
    kept, grid = [], {}
    for score, gid, mem, cx, cy in cand:                               # two junctions within 40 m: the bigger one keeps its lights
        k = (int(cx // 40), int(cy // 40))
        if any((cx - qx) ** 2 + (cy - qy) ** 2 < 40.0 ** 2 for a in (-1, 0, 1) for b in (-1, 0, 1) for qx, qy in grid.get((k[0] + a, k[1] + b), ())):
            continue
        grid.setdefault(k, []).append((cx, cy))
        kept.append((gid, mem))
    lit_nodes, cluster_of = set(), {}
    for gid, mem in kept:
        for n in mem:
            lit_nodes.add(n)
            cluster_of[n] = gid
    for gid, mem in groups.items():
        for n in mem:
            cluster_of.setdefault(n, gid)
    return lit_nodes, cluster_of


SIGNALS = []        # (node, edge, end 0=a/1=b, group 0/1, lamp x, lamp z, junction x, junction z, housing height) - filled by build()
JUNCTION_CORES = []


def major_crossings(edges, inc, groups, at, roundabouts=()):
    """Return one zebra per outer carriageway and slip road, and the asphalt core of divided junctions."""
    from roads3d import _hull

    members = {}
    for node in sorted(groups):
        members.setdefault(groups[node], set()).add(node)
    forced, slips, cores, centers = {}, [], [], []
    for nodes in members.values():
        if any(edges[i].get("road") in roundabouts for node in nodes for i, _ in inc[node]):
            continue
        points = [edges[i]["pts"][-1 if end else 0] for n in sorted(nodes) for i, end in inc[n][:1]]
        if max(math.dist(points[0], p) for p in points) > 55:
            continue
        arms = [(i, end) for node in sorted(nodes) for i, end in inc[node]
                if edges[i]["len"] >= 45 or edges[i]["a" if end else "b"] not in nodes]
        if len(arms) < 3 or max(edges[i]["w"] for i, _ in arms) < 10:
            continue
        refs = {}
        for i, end in arms:
            e = edges[i]
            x, y, dx, dy = at(e, e["len"] - 0.01 if end else 0.01)
            refs[i, end] = (x, y, -dx if end else dx, -dy if end else dy)
        if not any(abs(dx * ux + dy * uy) < 0.72 for _, _, dx, dy in refs.values()
                   for _, _, ux, uy in refs.values()):
            continue
        coords = [refs[key][:2] for key in arms]
        centers.append(tuple(sum(p[k] for p in coords) / len(coords) for k in (0, 1)))
        if len(nodes) > 1:
            cores.append(_hull([(x + dx, y + dy) for x, y in points
                                for dx, dy in ((-2.5, -2.5), (-2.5, 2.5), (2.5, -2.5), (2.5, 2.5))]))
        for key, (x, y, dx, dy) in refs.items():
            i, end = key
            e = edges[i]
            if RANK[e["cls"]] < 2 or e["w"] < 5:
                continue
            stagger = max((qx - x) * dx + (qy - y) * dy for qx, qy, ux, uy in refs.values() if ux * dx + uy * dy > 0.93)
            distance = max(9.0, max(edges[j]["w"] for j, _ in arms) / 2 + 3.7) + stagger
            # Follow the actual ribbon when an approach is split into several short edges.
            seen = {i}
            j, side, remain = i, end, distance
            while remain > edges[j]["len"] - 0.7:
                road = edges[j]
                near = road["a" if side else "b"]
                choices = []
                for k, exit_end in inc.get(near, ()):
                    other = edges[k]
                    if k in seen or other["cls"] != e["cls"]:
                        continue
                    _, _, ux, uy = at(other, other["len"] - 0.01 if exit_end else 0.01)
                    alignment = (ux * dx + uy * dy) * (-1 if exit_end else 1)
                    if alignment > 0.83:
                        choices.append((alignment, k, exit_end))
                if not choices:
                    break
                _, j, side = max(choices)
                seen.add(j)
                remain -= road["len"]
            road = edges[j]
            s = min(road["len"] - 0.2, max(0.2, remain))
            x, y, ux, uy = at(road, road["len"] - s if side else s)
            forced[key] = (distance - remain + s, x, y, -ux if side else ux, -uy if side else uy, road["w"])

    links = {}
    for i, e in enumerate(edges):
        if e["drive"] and e["ow"] and not e["bridge"] and e["cls"] in ("primary_link", "secondary_link", "tertiary_link"):
            links.setdefault(e["a"], []).append(i)
    for node, starts in links.items():
        if node not in inc:
            continue
        for i in starts:
            path, length = [i], edges[i]["len"]
            end = edges[i]["b"]
            while end not in inc and len(links.get(end, ())) == 1 and length < 95 and len(path) < 6:
                j = links[end][0]
                path.append(j)
                length += edges[j]["len"]
                end = edges[j]["b"]
            if end not in inc or node == end or not 14 <= length <= 100:
                continue
            first, last = edges[i], edges[path[-1]]
            a, b = first["pts"][0], last["pts"][-1]
            if not any(5 < (da := math.dist(center, a)) < 85 and 5 < (db := math.dist(center, b)) < 85
                       and -0.48 < ((a[0] - center[0]) * (b[0] - center[0])
                                     + (a[1] - center[1]) * (b[1] - center[1])) / (da * db) < 0.87
                       for center in centers):
                continue
            s = length * 0.5
            for j in path:
                road = edges[j]
                if s <= road["len"]:
                    x, y, dx, dy = at(road, s)
                    slips.append((x, y, -dx, -dy, road["w"], 1, 0, 0.0))
                    break
                s -= road["len"]
    return forced, slips, cores


def slip_like(edges, inc, ei):
    """A one-lane one-way road that splits off a wider road within a few links (a slip lane / channelised turn): it gives way, it has no signal.
    inc: node -> [(edge, end)] of the drive edges."""
    cur = ei
    for _ in range(4):
        e = edges[cur]
        if not (e["ow"] and e["w"] <= 4.2):
            return False
        lst = inc.get(e["a"], ())
        if len(lst) >= 3:
            return any(edges[j]["w"] >= 6.0 for j, _end in lst if j != cur)
        if len(lst) != 2:
            return False
        cur = next(j for j, _end in lst if j != cur)
    return False


def build(edges, roads, is_water, not_building, add, chunk_of, half, to_cell=None, log=print, decks=None, add_abs=None, terrain_h=None,
          bus_stops=None, signals=None, candidate_controls=False, in_underpass=None):
    """Returns (xwalks, posts, lamps). add(chunk, mat, pos, uv, col) puts geometry in the mesh accumulator."""
    rr = random.Random(2024)
    SIGNALS.clear()
    STOPS.clear()
    MAT = 3
    xw, posts, lamps = [], [], []
    counts = {"masts": 0, "lights": 0, "signs": 0, "cross": 0, "bridges": 0, "stops": 0, "benches": 0, "bins": 0, "junk": 0, "boards": 0}

    # every ground-level drive road as segments: props never stand on a carriageway
    road_segs = []
    for e in span(edges, 0.0, 0.04, "road grid"):
        if e["drive"] and not e["bridge"]:
            hw = e["w"] / 2
            road_segs.extend((ax, ay, bx, by, hw) for (ax, ay), (bx, by) in zip(e["pts"], e["pts"][1:]))

    near_roads = segindex.SegIndex(road_segs)

    def on_road(x, z, clear=0.35, index=near_roads):
        for ax, ay, bx, by, hw in index.near(x, z, clear):
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy or 1e-9
            t = max(0.0, min(1.0, ((x - ax) * dx + (z - ay) * dy) / l2))
            if (x - ax - dx * t) ** 2 + (z - ay - dy * t) ** 2 < (hw + clear) ** 2:
                return True
        return False

    skipped = [0]

    def put(g, x, z, check=True):
        if check and on_road(x, z):
            skipped[0] += 1
            return False
        pos, uv, col = g.out()
        if len(pos):
            add(chunk_of(x, z), MAT, pos, uv, col)
        return True

    def tz(x, z):
        return float(terrain_h(x, z)) if terrain_h else 0.0

    def sp(x, z, r, top, hide=None):
        """Collision post for a sign / signal / billboard with its real height; `hide` = (radius, from, to) metres above ground of the
        part that must vanish with it (a signal arm, a billboard panel)."""
        t = tz(x, z)
        return (x, z, r, t - 1.0, t + top) + ((hide,) if hide else ())

    def put_abs(g, x, z, y):
        """Prop at an absolute height (bridge parapets follow the deck)."""
        pos, uv, col = g.out()
        if len(pos):
            pos = pos.copy()
            pos[:, 1] += y
            (add_abs or add)(chunk_of(x, z), MAT, pos, uv, col)

    def dry(x, z):
        if is_water(x, z) or is_water(x + 1.0, z) or is_water(x - 1.0, z) or is_water(x, z + 1.0) or is_water(x, z - 1.0):
            return False
        if in_underpass is not None and in_underpass(x, z):
            return False
        return True

    def ok(x, z, margin=8):
        hx_, hy_ = half if isinstance(half, tuple) else (half, half)
        return abs(x) < hx_ - margin and abs(z) < hy_ - margin

    def at(e, s):
        pts, cum = e["pts"], e["cum"]
        s = min(max(s, 0.0), e["len"])
        i = min(max(bisect.bisect_right(cum, s) - 1, 0), len(pts) - 2)
        seg = cum[i + 1] - cum[i] or 1.0
        t = (s - cum[i]) / seg
        dx, dy = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
        d = math.hypot(dx, dy) or 1.0
        return pts[i][0] + dx * t, pts[i][1] + dy * t, dx / d, dy / d

    # ---------------------------------------------------------------- junctions
    inc = {}
    for ei, e in enumerate(span(edges, 0.04, 0.06, "junctions")):
        if e["drive"] and not e["bridge"] and e["cls"] in RANK:
            inc.setdefault(e["a"], []).append((ei, 0))
            inc.setdefault(e["b"], []).append((ei, 1))
    lit_nodes, cluster_of = plan_lights(edges, inc)
    roundabouts = {i for i, road in enumerate(roads) if road.get("junction") == "roundabout"}
    forced, slip_zebras, cores = major_crossings(edges, inc, cluster_of, at, roundabouts)
    JUNCTION_CORES[:] = cores

    def in_core(x, z):
        """Inside the asphalt core of a divided junction (a sign or its collision post must never stand there)."""
        for poly in cores:
            inside = False
            for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
                if (y0 > z) != (y1 > z) and x < x0 + (z - y0) * (x1 - x0) / (y1 - y0):
                    inside = not inside
            if inside:
                return True
        return False
    xw.extend(zebra for zebra in slip_zebras if ok(*zebra[:2]))
    counts["cross"] += len(xw)
    frac(0.1, "traffic lights plan")           # signals come from the road network itself (lane flow), not from OSM
    lit_pts = [edges[inc[n_][0][0]]["pts"][0] if inc[n_][0][1] == 0 else edges[inc[n_][0][0]]["pts"][-1] for n_ in lit_nodes]

    def inner(ei, end):
        """A short link between two nodes of one signalised junction: no lights inside the junction itself."""
        e = edges[ei]
        o = e["b"] if end == 0 else e["a"]
        return e["len"] < 45.0 and o in lit_nodes and cluster_of.get(o) == cluster_of.get(e["a"] if end == 0 else e["b"])

    xgrid = {}
    for x, y in [z[1:3] for z in forced.values()] + [z[:2] for z in slip_zebras]:
        xgrid.setdefault((int(x // 5), int(y // 5)), []).append((x, y))
    cl_ref = {}                                               # cluster -> (rank, width, ux, uy) of its biggest road: signal group 0 runs along it for every node of the junction
    for node, lst in inc.items():
        if len(lst) < 3:
            continue
        ea, enda = max(lst, key=lambda q: (RANK[edges[q[0]]["cls"]], edges[q[0]]["w"]))
        _px, _py, ux_, uy_ = at(edges[ea], 0.0 if enda == 0 else edges[ea]["len"])
        sc = (RANK[edges[ea]["cls"]], edges[ea]["w"])
        g_ = cluster_of.get(node, node)
        if g_ not in cl_ref or sc > cl_ref[g_][0]:
            cl_ref[g_] = (sc, ux_, uy_)
    for node, lst in span(list(inc.items()), 0.1, 0.35, "traffic lights, signs, crossings"):
        if len(lst) < 3:
            continue
        e0, end0 = lst[0]
        nx_, ny_ = edges[e0]["pts"][0] if end0 == 0 else edges[e0]["pts"][-1]
        if not ok(nx_, ny_, 20):
            continue
        ranks = [RANK[edges[ei]["cls"]] for ei, _ in lst]
        top = max(ranks)
        maxw = max(edges[ei]["w"] for ei, _ in lst)
        want_light = node in lit_nodes
        phase = rr.randint(0, 1)
        e_a, end_a = max(lst, key=lambda q: RANK[edges[q[0]]["cls"]])           # the biggest road sets signal group 0
        _x, _y, ux0, uy0 = at(edges[e_a], 0.0 if end_a == 0 else edges[e_a]["len"])
        _sc, ux0, uy0 = cl_ref.get(cluster_of.get(node, node), (None, ux0, uy0))

        def head_only(ei, end, stop_distance=None):
            """A signal without a pole of its own (short approach, no room at the kerb): the lights still apply."""
            if inner(ei, end):
                return
            e = edges[ei]
            _p, _q, dx, dy = at(e, 0.0 if end == 0 else e["len"])
            grp = 0 if abs(dx * ux0 + dy * uy0) > 0.7 else 1
            head = (node, ei, end, grp, float("nan"), float("nan"), round(nx_, 1), round(ny_, 1), 2.95)
            SIGNALS.append(head if stop_distance is None else (*head, stop_distance))

        lit_node = want_light
        for (ei, end), rk in zip(lst, ranks):
            e = edges[ei]
            zebra = forced.get((ei, end))
            want_light = lit_node and not (e["ow"] and end == 0) and not (end == 1 and slip_like(edges, inc, ei))     # a one-way road leaving the junction has no approach to light; a slip lane gives way
            far_ = e["b"] if end == 0 else e["a"]
            cont = len(inc.get(far_, ())) <= 2 or e["len"] < 20.0                    # the road simply carries on past this short link: the pole may stand beyond it
            if e["len"] < 16 and not cont and zebra is None:
                if want_light and not candidate_controls:
                    head_only(ei, end)
                continue
            s0 = 0.0 if end == 0 else e["len"]
            sgn = 1 if end == 0 else -1
            d = maxw / 2 + 3.2
            px, py, dx, dy = at(e, s0 + sgn * d)
            if cont and d > e["len"] - 1.0:                       # short link (a divided junction's halves): walk straight on from the junction
                _qx, _qy, dx, dy = at(e, s0 + sgn * min(2.0, e["len"] * 0.5))
                px, py = nx_ + dx * sgn * d, ny_ + dy * sgn * d
            ax, ay = dx * sgn, dy * sgn                   # unit vector pointing away from the junction
            rx, ry = ay, -ax                              # right-hand side for traffic approaching the junction
            w = e["w"]
            if zebra is not None:
                d, px, py, ax, ay, w = zebra
                rx, ry = ay, -ax
            if not ok(px, py):
                if want_light and not candidate_controls:
                    head_only(ei, end)
                continue
            has_x = (lit_node and w >= 5.0 and e["len"] >= 10.0) or (w >= 6.0 and e["len"] >= 30 and rr.random() < (0.9 if (want_light and rk >= 2) else 0.5 if rk >= 2 else 0.3))     # every signalled street has its zebra
            if has_x and e["len"] < 45.0 and len(inc.get(far_, ())) >= 3 and cluster_of.get(far_) is not None and cluster_of.get(far_) == cluster_of.get(node):
                has_x = False                              # a link inside one junction (between a boulevard's carriageways, island to island): nobody walks it
            if has_x and all(any(on_road(px + rx * sd * (w / 2 + k), py + ry * sd * (w / 2 + k), 0.0) for k in (1.5, 3.0, 4.5, 6.0, 7.5))
                             for sd in (1, -1)):
                has_x = False                              # both ends land on traffic islands (another carriageway or slip road right behind): no zebra joins islands
            if has_x and any((px - qx) ** 2 + (py - qy) ** 2 < 42.0 for gx_ in (-1, 0, 1) for gy_ in (-1, 0, 1)
                             for qx, qy in xgrid.get((int(px // 5) + gx_, int(py // 5) + gy_), ())):
                has_x = False                              # another crossing within 6.5 m (a roundabout's arms, a divided junction's halves)
            has_x = has_x or zebra is not None
            if has_x:
                xgrid.setdefault((int(px // 5), int(py // 5)), []).append((px, py))
                divider = lane_bounds(e, 1 if end == 1 else -1)[0]
                stop = 0 if not want_light else 2 if e["ow"] else 1
                xw.append((px, py, ax, ay, w, 1, stop, divider))
                counts["cross"] += 1
            fx, fy = ax, ay                               # signs face the approaching traffic
            lx, ly = px + ax * 3.8 + rx * (w / 2 + 1.0), py + ay * 3.8 + ry * (w / 2 + 1.0)
            if want_light and (candidate_controls or inner(ei, end)):
                pass
            elif want_light:                              # right kerb, further back, else the left kerb; lamps lit live
                direction = 1 if end == 1 else -1
                nl = lanes_n(e, direction)
                mast = nl >= 2 or (w >= 9.0 and rk >= 2)           # several lanes: the heads hang from an arm over them
                lo, hi = lane_bounds(e, direction)
                own = hi - lo
                nh = min(3, nl) if mast else 1
                offs = [1.0 + own * (k + 0.5) / nh for k in range(nh)] if mast else [0.75]    # one head over each group of lanes
                for back, side in ((3.8, 1), (9.0, 1), (3.8, -1), (9.0, -1)):
                    qx, qy = px + ax * back + rx * (w / 2 + 1.0) * side, py + ay * back + ry * (w / 2 + 1.0) * side
                    if (back < e["len"] - d or (cont and back < 12.0)) and not_building(qx, qy) and ok(qx, qy) and put(
                            signal_pole(qx, qy, fx, fy, rx * side, ry * side, -1, offs[0], mast, offs[1:]), qx, qy):
                        posts.append(sp(qx, qy, 0.22, 6.3 if mast else 4.4, (0.9, 4.0, 6.6, -rx * side * max(offs), -ry * side * max(offs)) if mast else (1.5, 2.5, 4.4)))
                        counts["lights"] += 1
                        counts["masts"] += mast
                        grp = 0 if abs(ax * ux0 + ay * uy0) > 0.7 else 1
                        for off in offs:
                            SIGNALS.append((node, ei, end, grp, round(qx - rx * side * off, 2), round(qy - ry * side * off, 2),
                                            round(nx_, 1), round(ny_, 1), 4.75 if mast else 2.95,
                                            d + 2.6 if has_x else d + back - 0.6))
                        break
                else:
                    head_only(ei, end, d + 2.6 if has_x else None)
            if not_building(lx, ly) and ok(lx, ly) and not want_light and not in_core(lx, ly):
                if rk < top:
                    if put(sign(lx, ly, fx, fy, "stop" if rr.random() < 0.55 else "yield"), lx, ly):
                        posts.append(sp(lx, ly, 0.16, 3.4))
                        counts["signs"] += 1
                elif rk == top and len(lst) >= 4 and rr.random() < 0.5:
                    if put(sign(lx, ly, fx, fy, "priority"), lx, ly):
                        posts.append(sp(lx, ly, 0.16, 3.4))
                        counts["signs"] += 1
            if has_x:
                cx2, cy2 = px + ax * 1.6 + rx * (w / 2 + 1.0), py + ay * 1.6 + ry * (w / 2 + 1.0)
                if not_building(cx2, cy2) and ok(cx2, cy2) and not in_core(cx2, cy2) and rr.random() < 0.7:
                    if put(sign(cx2, cy2, fx, fy, "cross"), cx2, cy2):
                        posts.append(sp(cx2, cy2, 0.16, 3.4))
                        counts["signs"] += 1

    # ---------------------------------------------------------------- along roads
    for ei, e in enumerate(span(edges, 0.35, 0.75, "benches, bins, signs along streets")):
        cls, L, w = e["cls"], e["len"], e["w"]
        r = random.Random(e["a"] * 7919 + e["b"] * 31)
        if e["drive"] and not e["bridge"] and cls in ("primary", "secondary", "tertiary", "trunk") and L > 70:
            s = r.uniform(25, 70)                          # speed limit signs
            while s < L - 30:
                x, y, dx, dy = at(e, s)
                rx, ry = dy, -dx
                px, py = x + rx * (w / 2 + 1.1), y + ry * (w / 2 + 1.1)
                if ok(px, py) and not_building(px, py) and r.random() < 0.5:
                    if put(sign(px, py, -dx, -dy, "speed"), px, py):
                        posts.append(sp(px, py, 0.16, 3.4))
                    counts["signs"] += 1
                s += r.uniform(140, 260)
            s = r.uniform(40, 150)                          # advertising billboards on a single pole, facing the traffic
            while s < L - 40:
                x, y, dx, dy = at(e, s)
                side = r.choice((1, -1))
                rx, ry = dy * side, -dx * side
                px, py = x + rx * (w / 2 + 4.0), y + ry * (w / 2 + 4.0)
                if (ok(px, py) and all(not_building(px + a * 2.2, py + b * 2.2) for a, b in ((dx, dy), (-dx, -dy), (rx, ry), (-rx, -ry)))
                        and put(billboard(px, py, -rx, -ry, r.randrange(6)), px, py)):
                    posts.append(sp(px, py, 0.35, 6.5, (2.6, 3.4, 6.7)))
                    counts["boards"] += 1
                s += r.uniform(220, 420)
            s = r.uniform(60, 140) if not bus_stops else 1e18  # bus stops (random only when the map has none)
            while s < L - 40:
                if r.random() < 0.7:
                    x, y, dx, dy = at(e, s)
                    side = r.choice((1, -1))
                    rx, ry = dy * side, -dx * side
                    off = w / 2 + 2.3
                    px, py = x + rx * off, y + ry * off
                    if (ok(px, py) and not_building(px, py) and not_building(px + rx * 1.2, py + ry * 1.2)
                            and put(bus_shelter(px, py, math.atan2(dy, dx) + (math.pi if side < 0 else 0.0)), px, py)):
                        if put(sign(px + dx * 2.2, py + dy * 2.2, rx, ry, "bus"), px + dx * 2.2, py + dy * 2.2):
                            posts.append(sp(px + dx * 2.2, py + dy * 2.2, 0.16, 3.4))
                        posts += [(px + dx * 2.3, py + dy * 2.3, 0.25), (px - dx * 2.3, py - dy * 2.3, 0.25)]
                        STOPS.append((round(px, 1), round(py, 1), round(dx, 3), round(dy, 3),
                                      round(x + rx * (w / 2 - 1.2), 1), round(y + ry * (w / 2 - 1.2), 1), ""))
                        counts["stops"] += 1
                s += r.uniform(110, 200)
        if e["drive"] and not e["bridge"] and L > 30 and cls in RANK:      # one-way streets: the sign where they start, no entry where they end
            for end_, kind_ in ((0, "oneway"), (1, "noentry")):
                if e["ow"] and len(inc.get(e["a"] if end_ == 0 else e["b"], ())) >= 3:
                    s_ = 6.0 if end_ == 0 else L - 6.0
                    x, y, dx, dy = at(e, s_)
                    sd = 1 if end_ == 0 else -1                # entrance: right kerb, facing back to the approach; exit: left kerb, facing the wrong-way driver
                    px, py = x + dy * sd * (w / 2 + 1.1), y - dx * sd * (w / 2 + 1.1)
                    if ok(px, py) and not_building(px, py):
                        if put(sign(px, py, -dx * sd, -dy * sd, kind_), px, py):
                            posts.append(sp(px, py, 0.16, 3.4))
                        counts["signs"] += 1
        if e["drive"] and not e["bridge"] and not e.get("tunnel") and cls in ("primary", "secondary", "tertiary", "residential", "living_street") and L > 40:
            sides = [side for side in (1, -1) if has_sidewalk(e, -side)]
            if not sides:
                continue
            s = r.uniform(15, 40)                          # round 8: benches / bins on the pavement of city streets
            while s < L - 15:
                x, y, dx, dy = at(e, s)
                side = r.choice(sides)
                off = w / 2 + 1.9
                px, py = x + dy * side * off, y - dx * side * off
                if ok(px, py) and dry(px, py) and not_building(px, py):
                    if r.random() < 0.55:
                        put(bench(px, py, math.atan2(dy, dx) + (math.pi if side > 0 else 0.0)), px, py)
                        posts.append((px, py, 0.45))
                        counts["benches"] += 1
                    else:
                        put(bin_geo(px, py), px, py)
                        posts.append((px, py, 0.25))
                        counts["bins"] += 1
                s += r.uniform(30, 60)
        if not e["drive"] and e["walk"] and not e["bridge"] and not e.get("tunnel") and cls in ("footway", "pedestrian", "path", "cycleway") and L > 30 and not e.get("worn"):
            s = r.uniform(12, 30)
            while s < L - 10:
                x, y, dx, dy = at(e, s)
                side = r.choice((1, -1))
                px, py = x + dy * side * (w / 2 + 0.8), y - dx * side * (w / 2 + 0.8)
                if ok(px, py) and dry(px, py) and not_building(px, py):
                    if r.random() < 0.7:
                        put(bench(px, py, math.atan2(dy, dx)), px, py)
                        posts.append((px, py, 0.45))
                        counts["benches"] += 1
                    else:
                        put(bin_geo(px, py), px, py)
                        posts.append((px, py, 0.25))
                        counts["bins"] += 1
                s += r.uniform(9, 18)                       # round 8: 4x benches and bins

    # ---------------------------------------------------------------- bridges: parapets along the deck
    twin = roads3d.Twin(edges, decks)                       # the median side of a twin bridge has a barrier, not a parapet
    walk_ends = _walk_rail_ends(roads)
    e_of = {}
    for i_, e_ in enumerate(edges):
        if e_["bridge"] and e_["drive"]:
            e_of.setdefault(e_["road"], i_)
    for ri, rd in enumerate(span(roads, 0.75, 0.8, "bridge parapets")):
        if not rd["bridge"] or rd.get("on_pavement") or not (rd["drive"] or rd["walk"]):
            continue
        deck = (decks or {}).get(ri)
        pts, w = rd["pts"], rd["w"]
        hw = w / 2 + (roads3d.BRIDGE_SW - 0.25 if rd["drive"] else 0.0)
        carried = False
        walked = 0.0
        for k in range(len(pts) - 1):
            (x1, y1), (x2, y2) = pts[k], pts[k + 1]
            L = math.hypot(x2 - x1, y2 - y1)
            if L < 0.5:
                continue
            dx, dy = (x2 - x1) / L, (y2 - y1) / L
            n = max(1, int(L // 2.0))
            step = L / n
            for i in range(n):
                t = (i + 0.5) * step
                cx, cy = x1 + dx * t, y1 + dy * t
                walked += step
                for side in (-1, 1):
                    entry = edges[e_of[ri]].get("side_entry") if ri in e_of else None
                    if entry and side == entry[0] and math.dist((cx, cy), pts[entry[1]]) < 9 + step / 2:
                        continue
                    if ri in e_of and twin.gap(e_of[ri], cx, cy, -dy, dx, side, w / 2) is not None:
                        continue
                    ox, oy = cx - dy * side * (w / 2 + 3.0), cy + dx * side * (w / 2 + 3.0)
                    px, py = cx - dy * side * hw, cy + dx * side * hw
                    if deck is not None:
                        dh = deck.at(px, py)[0]
                        high = dh - tz(px, py) > 0.6
                    else:
                        dh, high = 0.0, False
                    if not (is_water(ox, oy) or high) or not ok(cx, cy, 4):
                        continue
                    if deck is not None and any(twin.on_deck(px + dx * a, py + dy * a, dh, ri) for a in (-step / 2, 0.0, step / 2)):
                        continue                            # a merging / splitting ramp: never a parapet on its asphalt
                    # port_decks emits the driven deck's actual fascia and
                    # collision together. Only standalone footbridges need
                    # another rail. Follow its full length, including stairs.
                    if not rd["drive"]:
                        # The inside rails stop short and the outside rails
                        # extend to meet, leaving the full centreline open.
                        start = side * walk_ends.get((ri, tuple(pts[0])), 0.) if k == 0 else 0.
                        end = L + side * walk_ends.get((ri, tuple(pts[-1])), 0.) if k == len(pts)-2 else L
                        a = max(i*step, start) if i else start
                        b = min((i+1)*step, end) if i+1 < n else end
                        if b - a < .02:
                            continue
                        px, py = x1 + dx*(a+b)/2 - dy*side*hw, y1 + dy*(a+b)/2 + dx*side*hw
                        g = parapet(px, py, math.atan2(dy, dx), b-a)
                        if deck is not None:
                            ha, hb = (deck.at(x1 + dx*s, y1 + dy*s)[0] for s in (a, b))
                            dh = (ha + hb) / 2
                            grade = (hb - ha) / (b - a)
                            g.p = [(x, y + grade*((x-px)*dx + (z-py)*dy), z) for x, y, z in g.p]
                            put_abs(g, px, py, dh)
                            count = math.ceil((b-a) / .45)
                            for j in range(count):
                                along = (b-a) * ((j+.5)/count - .5)
                                h = dh + grade*along
                                posts.append((px+dx*along, py+dy*along, .3, h-.1, h+1.03, "solid"))
                        else:
                            put(g, px, py, False)
                            posts.append((px, py, 0.3))
                    carried = True
                    if rd["walk"] and int(walked / step) % 14 == 0:
                        lamps.append((px, py, dh) if deck is not None else (px, py))
        if carried:
            counts["bridges"] += 1
    log(f"[build] furniture: {counts}")
    # ---------------------------------------------------------------- junk and garbage (round 10)
    import junk
    # A pile under the descending flight can block the last few treads
    # even when its centre is outside the ground road.
    walk_decks = segindex.SegIndex([
        (ax, ay, bx, by, e["w"] / 2)
        for e in edges if e["bridge"] and e["walk"] and not e["drive"]
        for (ax, ay), (bx, by) in zip(e["pts"], e["pts"][1:])
    ])
    nj = 0
    pieces = []
    for e in span(edges, 0.8, 0.87, "junk and garbage"):
        cls, L, w = e["cls"], e["len"], e["w"]
        if e["bridge"] or e.get("tunnel") or L < 20 or cls in ("motorway", "trunk"):
            continue
        dens = {"residential": 0.5, "service": 0.6, "living_street": 0.6, "unclassified": 0.45, "footway": 0.35,
                "path": 0.4, "track": 0.5, "tertiary": 0.3, "secondary": 0.22, "primary": 0.15}.get(cls, 0.2)
        r = random.Random(e["a"] * 7919 + e["b"] * 31 + 5)
        s = r.uniform(4, 20)
        while s < L - 4:
            if r.random() < dens:
                x, y, dx, dy = at(e, s)
                side = r.choice((1, -1))
                off = w / 2 + r.uniform(1.4, 4.5)
                px, py = x + dy * side * off, y - dx * side * off
                i = r.choice(junk.STREET)
                if ok(px, py) and dry(px, py) and not_building(px, py) and not on_road(px, py, junk.footprint(i) + 0.3):
                    yaw = r.uniform(0, 6.283)
                    if not on_road(px, py, junk.footprint(i) + 0.3, walk_decks):
                        pieces.append((i, px, py, yaw, nj))      # built in parallel below
                        nj += 1
                        if junk.footprint(i) > 0.55 and junk.CATALOG[i][1] != "flat":      # a pallet has no 2.4 m wall of air
                            posts.append((px, py, min(1.2, junk.footprint(i) * 0.8)))
            s += r.uniform(1.4, 2.6)
    counts["junk"] = nj
    for (i, px, py, _y, _s), (pos, uv, col) in zip(pieces, par.pmap(junk.make_out, pieces, chunk=256, on=lambda d, t: frac(0.87 + 0.08 * d / t, "junk and garbage"))):
        if len(pos):
            add(chunk_of(px, py), MAT, pos, uv, col)

    n0 = len(posts)
    posts = [p for p in span(posts, 0.95, 0.965, "kept off the roadway") if len(p) > 3 or p[2] >= 0.5 or not on_road(p[0], p[1])]
    log(f"[build] junk and garbage: {nj} pieces; furniture kept off the roadway: {skipped[0]} props, {n0 - len(posts)} posts")
    if bus_stops:                                          # real bus stops from the map, on the kerb of the nearest road
        grid = {}
        for e in span(edges, 0.965, 0.97, "bus stops"):
            if e["drive"] and not e["bridge"] and e["cls"] not in ("service", "track"):
                for (ax, ay), (bx, by) in zip(e["pts"], e["pts"][1:]):
                    for gx in range(int(min(ax, bx) // 40) - 1, int(max(ax, bx) // 40) + 2):
                        for gy in range(int(min(ay, by) // 40) - 1, int(max(ay, by) // 40) + 2):
                            grid.setdefault((gx, gy), []).append((e, ax, ay, bx, by))
        for sx_, sy_, nm in span(bus_stops, 0.97, 1.0, "bus stops"):
            best = None
            for e, ax, ay, bx, by in grid.get((int(sx_ // 40), int(sy_ // 40)), ()):
                dx, dy = bx - ax, by - ay
                l2 = dx * dx + dy * dy or 1.0
                t = max(0.0, min(1.0, ((sx_ - ax) * dx + (sy_ - ay) * dy) / l2))
                qx, qy = ax + dx * t, ay + dy * t
                d = math.hypot(sx_ - qx, sy_ - qy)
                if d < 30 and (best is None or d < best[0]):
                    best = (d, e, qx, qy, dx, dy)
            if best is None or not ok(sx_, sy_):
                continue
            d, e, qx, qy, dx, dy = best
            ln = math.hypot(dx, dy) or 1.0
            dx, dy = dx / ln, dy / ln
            rx, ry = dy, -dx
            side = 1 if (sx_ - qx) * rx + (sy_ - qy) * ry >= 0 else -1
            if e["ow"]:
                side = -1                                  # one-way (a boulevard half): always the outer, right-hand kerb
            off = e["w"] / 2 + 2.3
            if on_road(qx + rx * side * off, qy + ry * side * off, 0.5):
                side = -side                               # that side is another carriageway (a median): use the other kerb
            rx, ry = rx * side, ry * side
            px, py = qx + rx * off, qy + ry * off
            if on_road(px, py, 0.5):
                continue
            if not_building(px, py) and not is_water(px, py):
                put(bus_shelter(px, py, math.atan2(dy, dx) + (math.pi if side < 0 else 0.0)), px, py, False)
                if put(sign(px + dx * 3.2, py + dy * 3.2, rx, ry, "bus"), px + dx * 3.2, py + dy * 3.2, False):
                    posts.append(sp(px + dx * 3.2, py + dy * 3.2, 0.16, 3.4))
                posts += [(px + dx * 2.3, py + dy * 2.3, 0.25), (px - dx * 2.3, py - dy * 2.3, 0.25)]
                bx_, by_ = qx + rx * (e["w"] / 2 - 1.2), qy + ry * (e["w"] / 2 - 1.2)
                far = min(math.hypot(bx_ - e["pts"][0][0], by_ - e["pts"][0][1]), math.hypot(bx_ - e["pts"][-1][0], by_ - e["pts"][-1][1]))
                if e["w"] >= 5.5 and far > 12.0:
                    put(bus_text(bx_, by_, ry, -rx, tz), bx_, by_, False)      # traffic drives with the shelter on its right
                STOPS.append((round(px, 1), round(py, 1), round(dx, 3), round(dy, 3), round(qx + rx * (e["w"] / 2 - 1.2), 1),
                              round(qy + ry * (e["w"] / 2 - 1.2), 1), nm))
                counts["stops"] += 1
    return xw, posts, lamps
