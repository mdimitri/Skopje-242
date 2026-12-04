"""Traffic lights: every signalised junction runs one 50 s cycle (two groups of approaches,
green / yellow / all-red; the group on the bigger road gets the longer green), and neighbouring junctions are offset
into a green wave along the city's main east-west axis, so a car driving at ~45 km/h meets green after green.  AI
traffic stops on red and yellow.  An emergency vehicle with its siren on turns the lights ahead of it green for itself."""
import math

import pyray as rl
from driving import SIGNAL_STOP_BUFFER

CYCLE = 50.0
GREEN, YELLOW, CLEAR = 24.0, 3.0, 1.5          # green of the major group; the minor one gets the rest of the cycle
WAVE = 12.5                                     # m/s: speed of the green wave (≈ 45 km/h)
CANDIDATE_GREEN, CANDIDATE_MAJOR_GREEN, CANDIDATE_SOLO_GREEN = 16.0, 22.0, 24.0
WALK, WALK_CLEAR = 6.0, 5.0
SOLO_WALK, SOLO_WALK_CLEAR = 5.0, 4.0
RANK = {"motorway": 6, "trunk": 5, "primary": 4, "secondary": 3, "tertiary": 2, "unclassified": 1, "residential": 1}
COLS = {0: rl.Color(60, 235, 100, 255), 1: rl.Color(250, 200, 40, 255), 2: rl.Color(240, 50, 40, 255)}


class Signals:
    def __init__(self, world):
        self.edges = getattr(world, "edges", [])
        self.items = list(getattr(world, "signals", []) or [])
        self.w = world
        self.heads = sorted(getattr(world, "signal_heads", ()), key=lambda head: head[2])
        self.head_x = [head[2] for head in self.heads]
        self.by_edge = {}
        self.nodes = {}                                  # junction -> [(x, y), [signal indices]]
        rank = {}
        for i, (node, ei, end, grp, lx, lz, jx, jz, *_h) in enumerate(self.items):
            self.by_edge[(ei, end)] = i
            self.nodes.setdefault(node, [(jx, jz), []])[1].append(i)
            r = RANK.get(world.edges[ei]["cls"].replace("_link", ""), 0) if hasattr(world, "edges") else 0
            if hasattr(world, "edges"):
                e_ = world.edges[ei]
                r += min(0.9, (e_["w"] if e_["ow"] else e_["w"] / 2.0) / 20.0)      # same class: the wider carriageway (a boulevard) wins
            rank[(node, grp)] = max(rank.get((node, grp), 0), r)
        self.anchor = {}                                 # junction -> x of the junction it belongs to: the parts of one big
        anchors = []                                     # crossing (nodes a few metres apart) must switch together, not in a wave
        for n, ((jx, jz), _idx) in sorted(self.nodes.items(), key=lambda kv: kv[1][0]):
            for ax_, az_ in anchors:
                if (ax_ - jx) ** 2 + (az_ - jz) ** 2 < 55.0 ** 2:
                    self.anchor[n] = ax_
                    break
            else:
                anchors.append((jx, jz))
                self.anchor[n] = jx
        self.stopd = {}                                  # (edge, end) -> metres before the junction where its cars stop: right at the pole
        for i, it in enumerate(self.items):
            lx, lz, jx, jz = it[4], it[5], it[6], it[7]
            if len(it) > 9:
                d = it[9]
            elif lx == lx:
                ax, ay = self._axis(i)
                d = min(40.0, max(4.0, (jx - lx) * ax + (jz - lz) * ay - 0.6))
            else:
                d = 10.0
            k = (it[1], it[2])
            self.stopd[k] = min(self.stopd.get(k, 99.0), d)
        self.cl = {}                                     # junction -> its cluster, so a big crossing agrees on which group is major
        for n in self.nodes:
            self.cl[n] = self.anchor[n]
        crank = {}
        for (n, g), r in rank.items():
            crank[(self.cl[n], g)] = max(crank.get((self.cl[n], g), 0), r)
        self.major = {n: (1 if crank.get((self.cl[n], 1), 0) > crank.get((self.cl[n], 0), 0) else 0) for n in self.nodes}
        self.candidate_groups = {node: sorted({self.items[i][3] for i in indices})
                                 for node, (_, indices) in self.nodes.items()
                                 if isinstance(node, tuple) and node[0] == "candidate"}
        self.candidate_phases = {}
        for node, (_, indices) in self.nodes.items():
            if node not in self.candidate_groups:
                continue
            by_grp = {}
            for i in indices:
                grp = self.items[i][3]
                ax, ay = self._axis(i)
                by_grp.setdefault(grp, []).append((ax, ay, rank.get((node, grp), 0.0)))
            grp_meta = []
            for grp, rows in by_grp.items():
                mx = sum(r[0] for r in rows)
                my = sum(r[1] for r in rows)
                mag = math.hypot(mx, my) or 1.0
                grp_meta.append((max(r[2] for r in rows), grp, mx / mag, my / mag))
            grp_meta.sort(key=lambda item: (-item[0], item[1]))
            clusters = []  # [(ax, ay, max_rank, [grps])]
            for grank, grp, ax, ay in grp_meta:
                for cl in clusters:
                    if abs(cl[0] * ax + cl[1] * ay) >= 0.85:
                        cl[3].append(grp)
                        cl[2] = max(cl[2], grank)
                        break
                else:
                    clusters.append([ax, ay, grank, [grp]])
            if len(clusters) == 1:
                phases = [(frozenset(clusters[0][3]), CANDIDATE_SOLO_GREEN)]
                walk_d, clear_d = SOLO_WALK, SOLO_WALK_CLEAR
            else:
                top_rank = clusters[0][2]
                phases = []
                for idx_c, (_ax, _ay, cr, grps) in enumerate(clusters):
                    if idx_c == 0:
                        g_dur = CANDIDATE_MAJOR_GREEN
                    elif cr >= top_rank - 0.15:
                        g_dur = 20.0
                    else:
                        g_dur = CANDIDATE_GREEN
                    phases.append((frozenset(grps), g_dur))
                walk_d, clear_d = WALK, WALK_CLEAR
            total = sum(g + YELLOW + CLEAR for _, g in phases) + walk_d + clear_d
            self.candidate_phases[node] = (tuple(phases), walk_d, clear_d, total)
        self._order = sorted((i for i in range(len(self.items)) if self.items[i][4] == self.items[i][4]), key=lambda i: self.items[i][4])      # head-only signals (no pole: x is NaN) are never drawn, and NaN would break the sort      # by x: draw() only walks the strip in view
        self._xs = [self.items[i][4] for i in self._order]
        self._node_grid = {}
        for node, ((jx, jz), idx) in self.nodes.items():
            self._node_grid.setdefault((int(jx // 64), int(jz // 64)), []).append((node, jx, jz, idx))
        self._cphase_t = -1.0
        self._cphase_cache = {}
        self._item_y = {}
        self._head_base_y = {}
        self._head_rel_y = {}
        self._broken_count = 0
        self._dark_heads = {}
        self.pre = {}                                    # junction -> (requested group, clearing group, yellow end, green start, hold end)
        self.t = 0.0

    def update(self, dt):
        self.t += dt

    def candidate_phase(self, node):
        if self._cphase_t != self.t:
            self._cphase_t = self.t
            self._cphase_cache.clear()
        hit = self._cphase_cache.get(node)
        if hit is not None:
            return hit
        phases, walk_d, clear_d, total = self.candidate_phases[node]
        phase = (self.t - self.anchor[node] / WAVE) % total
        cursor = 0.0
        for grp_set, g_dur in phases:
            span = g_dur + YELLOW + CLEAR
            if phase < cursor + span:
                elapsed = phase - cursor
                res = (grp_set, (0 if elapsed < g_dur else 1 if elapsed < span - CLEAR else 2), False)
                self._cphase_cache[node] = res
                return res
            cursor += span
        res = (None, 2, phase < cursor + walk_d)
        self._cphase_cache[node] = res
        return res

    def pedestrian_green(self, node):
        pre = self.pre.get(node)
        return (node in self.candidate_groups and (pre is None or self.t >= pre[4] + CLEAR)
                and self.candidate_phase(node)[2])

    def state(self, i):
        """0 green, 1 yellow, 2 red for signal i."""
        node, _e, _end, grp, _lx, _lz, jx, _jz, *_h = self.items[i]
        p = self.pre.get(node)
        if p is not None and self.t < p[4] + CLEAR:
            active, clearing, yellow_end, green_start, hold_end = p
            if self.t < yellow_end:
                return 1 if grp == clearing else 2
            return 0 if grp == active and green_start <= self.t < hold_end else 2
        if node in self.candidate_groups:
            active, state, _ = self.candidate_phase(node)
            return state if active is not None and grp in active else 2
        ph = (self.t - self.anchor.get(node, jx) / WAVE) % CYCLE
        g1 = GREEN + YELLOW + CLEAR                      # the major group runs first, the minor one after it
        if grp == self.major.get(node, 0):
            return 0 if ph < GREEN else (1 if ph < GREEN + YELLOW else 2)
        g2 = CYCLE - g1 - YELLOW - CLEAR
        return 0 if g1 <= ph < g1 + g2 else (1 if g1 + g2 <= ph < g1 + g2 + YELLOW else 2)

    def preempt(self, x, y, h, reach=90.0):
        """Hold green for the approach an emergency vehicle at (x, y) heading h is driving up to (within reach m)."""
        hx, hy = math.cos(h), math.sin(h)
        cx, cy = int(x // 64), int(y // 64)
        cr = int(reach // 64) + 1
        ng = self._node_grid
        for gx in range(cx - cr, cx + cr + 1):
            for gy in range(cy - cr, cy + cr + 1):
                for node, jx, jz, idx in ng.get((gx, gy), ()):
                    if node in self.candidate_groups and self.candidate_phase(node)[0] is None:
                        continue  # pedestrians may still be clearing the crossing
                    dx, dy = jx - x, jz - y
                    if abs(dx) > reach or abs(dy) > reach:
                        continue
                    fwd = dx * hx + dy * hy
                    if not 0.0 < fwd < reach or abs(dy * hx - dx * hy) > 20.0:
                        continue
                    best, grp = -2.0, None
                    for i in idx:                                # the approach it comes along points the same way as it drives
                        _n, _e, _end, g, lx, lz, _jx, _jz, *_h = self.items[i]
                        ax, ay = self._axis(i)
                        d = ax * hx + ay * hy
                        if d > best:
                            best, grp = d, g
                    if grp is not None and best > 0.5:
                        p = self.pre.get(node)
                        if p is not None and self.t < p[4]:
                            if p[0] == grp:
                                self.pre[node] = (*p[:4], max(p[4], self.t + 2.0))
                            continue
                        states = {self.items[i][3]: self.state(i) for i in idx}
                        if states[grp] == 0:
                            self.pre[node] = (grp, None, self.t, self.t, self.t + 2.0)
                            continue
                        clearing = next((g for g, state in states.items() if g != grp and state != 2), None)
                        yellow_end = self.t + YELLOW if clearing is not None else self.t
                        green_start = yellow_end + CLEAR
                        self.pre[node] = (grp, clearing, yellow_end, green_start, green_start + 2.0)

    def red_ahead(self, x, y, h, reach=60.0, *, front=0.0, speed=0.0):
        """Distance from (x, y) to the stop line of the nearest signal that is not green on the approach a vehicle at (x, y)
        heading h is driving up to (None when there is none): for vehicles that follow a line of their own, not the road graph."""
        hx, hy = math.cos(h), math.sin(h)
        best = None
        rad = reach + 40.0
        cx, cy = int(x // 64), int(y // 64)
        cr = int(rad // 64) + 1
        ng = self._node_grid
        for gx in range(cx - cr, cx + cr + 1):
            for gy in range(cy - cr, cy + cr + 1):
                for node, jx, jz, idx in ng.get((gx, gy), ()):
                    dx, dy = jx - x, jz - y
                    if abs(dx) > rad or abs(dy) > rad:
                        continue
                    fwd = dx * hx + dy * hy
                    if not -2.0 < fwd < rad or abs(dy * hx - dx * hy) > 14.0:
                        continue
                    for i in idx:
                        ax, ay = self._axis(i)
                        k = (self.items[i][1], self.items[i][2])
                        rem = fwd - self.stopd[k] - front - SIGNAL_STOP_BUFFER
                        if not -1.5 < rem < reach or ax * hx + ay * hy <= 0.8:
                            continue
                        if abs(-dx * ay + dy * ax) > self.edges[k[0]]["w"] / 2 + 1.0:
                            continue
                        state = self.state(i)
                        if state == 1 and speed > 2.0 and rem < speed * speed / 7.0 + 0.5:
                            continue       # already committed when the light changes to yellow
                        if state and (best is None or rem < best):
                            best = rem
        return best

    def _axis(self, i):
        """Unit direction in which traffic on signal i's approach drives into the junction."""
        a = self.__dict__.setdefault("_ax", {})
        if i not in a:
            _n, ei, end, _g, _lx, _lz, jx, jz, *_h = self.items[i]
            p = self.edges[ei]["pts"]
            q = p[-2] if end == 1 else p[1]              # the vertex before the junction end
            dx, dy = jx - q[0], jz - q[1]
            d = math.hypot(dx, dy) or 1.0
            a[i] = (dx / d, dy / d)
        return a[i]

    def state_of(self, ei, end):
        """0 green, 1 yellow, 2 red for the approach (edge ei, end), None when it has no signal."""
        i = self.by_edge.get((ei, end))
        return None if i is None else self.state(i)

    def stop_for(self, ei, end):
        """True when a car on edge ei heading to its end (0 = a, 1 = b) must stop at the line."""
        i = self.by_edge.get((ei, end))
        return i is not None and self.state(i) != 0

    def _smashed(self, i, lx, lz, hb):
        """True when the pole carrying this head was knocked over (its arm is hidden, so the lamp must go dark)."""
        be = getattr(self.w, "broken_extra", None)
        if not be:
            return False
        # World damage only appends to this list. Both render passes share the answer.
        if len(be) != self._broken_count:
            self._broken_count = len(be)
            self._dark_heads.clear()
        hit = self._dark_heads.get(i)
        if hit is not None:
            return hit
        g = self.w.ground_y(lx, lz)
        for bx, by, r, lo, hi, *arm in be:
            if not lo - 0.5 < g + hb < hi:
                continue
            ex, ey = arm if arm else (bx, by)
            sx, sy = ex - bx, ey - by
            u = max(0.0, min(1.0, ((lx - bx) * sx + (lz - by) * sy) / (sx * sx + sy * sy or 1.0)))
            if (lx - bx - sx * u) ** 2 + (lz - by - sy * u) ** 2 < (r + 0.3) ** 2:
                self._dark_heads[i] = True
                return True
        self._dark_heads[i] = False
        return False

    def lit(self, rect):
        """(x, z, lamp height, state 0/1/2) of the signal heads inside rect: the night pass lets them glow like tail lights."""
        import bisect
        x0, y0, x1, y1 = rect
        out = []
        for i in self._order[bisect.bisect_right(self._xs, x0 - 5):bisect.bisect_left(self._xs, x1 + 5)]:
            it = self.items[i]
            if y0 - 5 < it[5] < y1 + 5 and not self._smashed(i, it[4], it[5], it[8] if len(it) > 8 else 2.95):
                st = self.state(i)
                out.append((it[4], it[5], (it[8] if len(it) > 8 else 2.95) + 0.17 + 0.30 * (2 - (2, 1, 0)[st]), st))
        rel_cache = self._head_rel_y
        for idx, x, z, y, _, _, _, state in self._candidate_lamps_idx(rect):
            gy = rel_cache.get(idx)
            if gy is None:
                gy = rel_cache[idx] = self.w.ground_y(x, z)
            out.append((x, z, y - gy, state))
        return out

    def _candidate_lamps_idx(self, rect):
        import bisect
        x0, z0, x1, z1 = rect
        lo = bisect.bisect_left(self.head_x, x0 - 5)
        hi = bisect.bisect_right(self.head_x, x1 + 5)
        base_cache = self._head_base_y
        heads = self.heads
        for idx in range(lo, hi):
            node, edge, x, z, bottom, fx, fz = heads[idx]
            if not z0 - 5 <= z <= z1 + 5:
                continue
            pedestrian = edge is None
            if pedestrian:
                state = 0 if self.pedestrian_green(node) else 2
                height = 0.0 if state == 0 else 0.25
            else:
                approach = edge if isinstance(edge, tuple) else (edge, 1)
                state = self.state_of(*approach)
                if state is None:
                    continue
                height = (0.19, 0.44, 0.69)[state]
            by = base_cache.get(idx)
            if by is None:
                by = base_cache[idx] = self.w.th(x, z) + 0.06 + bottom
            yield idx, x, z, by + height, fx, fz, pedestrian, state

    def _candidate_lamps(self, rect):
        for _idx, x, z, y, fx, fz, pedestrian, state in self._candidate_lamps_idx(rect):
            yield x, z, y, fx, fz, pedestrian, state

    _DISC6 = tuple((math.cos(k * math.tau / 6), math.sin(k * math.tau / 6)) for k in range(6))

    def draw(self, rect, ground_y, seen=None):
        """The live lamp of every visible signal (the poles themselves are baked meshes).
        seen(x, y, z, r): False for a lamp outside the view or smaller than a pixel (street / demo views)."""
        import bisect
        import raylib as RL
        x0, y0, x1, y1 = rect
        d0, d1, d2, d3, d4, d5 = self._DISC6
        item_y = self._item_y
        cols_rgb = ((60, 235, 100), (250, 200, 40), (240, 50, 40))
        v3f = RL.rlVertex3f
        c4ub = RL.rlColor4ub
        RL.rlSetTexture(0)
        RL.rlBegin(RL.RL_TRIANGLES)
        for i in self._order[bisect.bisect_right(self._xs, x0 - 5):bisect.bisect_left(self._xs, x1 + 5)]:
            it = self.items[i]
            lx, lz = it[4], it[5]
            if not (y0 - 5 < lz < y1 + 5):
                continue
            hb = it[8] if len(it) > 8 else 2.95
            if self._smashed(i, lx, lz, hb):
                continue
            y = item_y.get(i)
            if y is None:
                y = item_y[i] = ground_y(lx, lz)
            if seen is not None and not seen(lx, y + hb + 0.6, lz, 0.6):
                continue
            st = self.state(i)
            ax, ay = self._axis(i)                      # the head faces the approaching traffic, so its lamps sit on that side
            ly = y + hb + 0.17 + 0.30 * (2 - (2, 1, 0)[st])
            r_, g_, b_ = cols_rgb[st]
            c4ub(r_, g_, b_, 255)
            # Facing quad (2 triangles = 6 verts) + top-down cap quad in one batched RL_TRIANGLES pass
            cx, cz = lx - ax * 0.165, lz - ay * 0.165
            rx, rz = -ay * 0.105, ax * 0.105
            v3f(cx - rx, ly - 0.105, cz - rz); v3f(cx + rx, ly - 0.105, cz + rz); v3f(cx + rx, ly + 0.105, cz + rz)
            v3f(cx - rx, ly - 0.105, cz - rz); v3f(cx + rx, ly + 0.105, cz + rz); v3f(cx - rx, ly + 0.105, cz - rz)
            cap_y = y + hb + 1.105
            v3f(lx - 0.3, cap_y, lz - 0.3); v3f(lx + 0.3, cap_y, lz - 0.3); v3f(lx + 0.3, cap_y, lz + 0.3)
            v3f(lx - 0.3, cap_y, lz - 0.3); v3f(lx + 0.3, cap_y, lz + 0.3); v3f(lx - 0.3, cap_y, lz + 0.3)
        ped_lines = []
        for _idx, x, z, y, fx, fz, pedestrian, state in self._candidate_lamps_idx(rect):
            if seen is not None and not seen(x, y, z, 0.5):
                continue
            depth = 0.108 if pedestrian else 0.138
            fx, fz = float(fx), float(fz)
            r_, g_, b_ = cols_rgb[state]
            if pedestrian:
                cx, cz = x + fx * depth, z + fz * depth
                c4ub(r_, g_, b_, 255)
                rx, rz = -fz * 0.032, fx * 0.032
                hy = y + 0.075
                v3f(cx - rx, hy - 0.032, cz - rz); v3f(cx + rx, hy - 0.032, cz + rz); v3f(cx + rx, hy + 0.032, cz + rz)
                v3f(cx - rx, hy - 0.032, cz - rz); v3f(cx + rx, hy + 0.032, cz + rz); v3f(cx - rx, hy + 0.032, cz - rz)
                ped_lines.append((cx, y, cz, fx, fz, state, r_, g_, b_))
            else:
                cx, cz = x + fx * depth, z + fz * depth
                c4ub(r_, g_, b_, 255)
                rx, rz = -fz * 0.107, fx * 0.107
                v3f(cx - rx, y - 0.107, cz - rz); v3f(cx + rx, y - 0.107, cz + rz); v3f(cx + rx, y + 0.107, cz + rz)
                v3f(cx - rx, y - 0.107, cz - rz); v3f(cx + rx, y + 0.107, cz + rz); v3f(cx - rx, y + 0.107, cz - rz)
        RL.rlEnd()
        if ped_lines:
            RL.rlBegin(RL.RL_LINES)
            for cx, y, cz, fx, fz, state, r_, g_, b_ in ped_lines:
                c4ub(r_, g_, b_, 255)
                v3f(cx, y + 0.04, cz); v3f(cx, y - 0.02, cz)
                spread = 0.064 if state == 0 else 0.025
                v3f(cx, y - 0.012, cz); v3f(cx + fz * spread, y - 0.085, cz - fx * spread)
                v3f(cx, y - 0.012, cz); v3f(cx - fz * spread, y - 0.085, cz + fx * spread)
            RL.rlEnd()
