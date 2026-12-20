"""Turn-by-turn road GPS navigation for driving during active missions (toggled with G)."""

import heapq
import math

import driving
import vehicles

_STATIC_TASKS = frozenset(("basket", "warmup", "hold"))
_TURN_RAD = math.radians(32.0)


def _edge_height(world, x, y, bridge):
    if bridge:
        dh = world.deck_h(x, y) if hasattr(world, "deck_h") else None
        if dh is not None:
            return dh + 0.16
    return world.ground_y(x, y) + 0.16


def _nearest_drive_edge(world, x, y, radii=(120.0, 360.0)):
    """Return (edge_idx, seg_idx, proj_x, proj_y) for the closest drive edge, or None."""
    edges = getattr(world, "edges", None)
    cells = getattr(world, "drive_cells", None)
    sg = getattr(world, "sg", None)
    if not edges or not cells or not sg:
        return None
    for radius in radii:
        best_d2 = radius * radius
        best = None
        seen = set()
        cx0, cx1 = int((x - radius) // sg), int((x + radius) // sg)
        cy0, cy1 = int((y - radius) // sg), int((y + radius) // sg)
        for cx in range(cx0, cx1 + 1):
            for cy in range(cy0, cy1 + 1):
                for ei in cells.get((cx, cy), ()):
                    if ei in seen:
                        continue
                    seen.add(ei)
                    e = edges[ei]
                    if not e.get("drive"):
                        continue
                    pts = e["pts"]
                    for k in range(len(pts) - 1):
                        ax, ay = pts[k]
                        bx, by = pts[k + 1]
                        dx, dy = bx - ax, by - ay
                        l2 = dx * dx + dy * dy
                        t = 0.0 if l2 < 1e-9 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
                        px, py = ax + dx * t, ay + dy * t
                        d2 = (px - x) ** 2 + (py - y) ** 2
                        if d2 < best_d2:
                            best_d2 = d2
                            best = (ei, k, px, py)
        if best is not None:
            return best
    return None


def _simple_route(world, start, goal, goal_xy, budget=14000):
    """Fallback A* over directed drive edges without strict lane-movement filtering."""
    if start == goal:
        return ()
    edges = world.edges
    out = world.out
    best = {start: 0.0}
    prev = {}
    todo = [(0.0, 0.0, start)]
    gx, gy = goal_xy
    while todo:
        _, cost, node = heapq.heappop(todo)
        if cost != best.get(node):
            continue
        if node == goal:
            path = []
            cur = node
            while cur != start:
                pnode, move = prev[cur]
                path.append(move)
                cur = pnode
            return tuple(reversed(path))
        if budget <= 0:
            break
        budget -= 1
        for move in out.get(node, ()):
            ei, direction = move
            e = edges[ei]
            nxt = e["b"] if direction == 1 else e["a"]
            nd = cost + max(1.0, e.get("len", 1.0))
            if nd < best.get(nxt, math.inf):
                best[nxt] = nd
                prev[nxt] = (node, move)
                ex, ey = e["pts"][-1 if direction == 1 else 0]
                heapq.heappush(todo, (nd + math.hypot(ex - gx, ey - gy), nd, nxt))
    return None


def _build_polyline(world, sx, sy, sh, tx, ty):
    """Compute a 3D road polyline [(x, y, z), ...] and turn markers [(x, y, z, out_ang), ...]."""
    start_hit = _nearest_drive_edge(world, sx, sy)
    goal_hit = _nearest_drive_edge(world, tx, ty)
    if start_hit is None or goal_hit is None:
        return [], []
    edges = world.edges
    s_ei, s_k, s_px, s_py = start_hit
    g_ei, g_k, g_px, g_py = goal_hit
    se, ge = edges[s_ei], edges[g_ei]

    # Pick start direction matching car heading (respecting one-way).
    s_pts = se["pts"]
    sdx = s_pts[s_k + 1][0] - s_pts[s_k][0]
    sdy = s_pts[s_k + 1][1] - s_pts[s_k][1]
    along = sdx * math.cos(sh) + sdy * math.sin(sh)
    if se.get("ow"):
        s_dir = 1
    else:
        s_dir = 1 if along >= 0.0 else -1
    start_node = se["b"] if s_dir == 1 else se["a"]

    # Pick goal node closer to destination (or the entry node for one-way).
    g_pts = ge["pts"]
    ga_d = (g_pts[0][0] - tx) ** 2 + (g_pts[0][1] - ty) ** 2
    gb_d = (g_pts[-1][0] - tx) ** 2 + (g_pts[-1][1] - ty) ** 2
    goal_candidates = [ge["a"], ge["b"]] if (ge.get("ow") or ga_d <= gb_d) else [ge["b"], ge["a"]]

    route = None
    if s_ei == g_ei:
        route = ()
    else:
        for goal_node in goal_candidates:
            route = driving.fastest_route(world, start_node, goal_node, (tx, ty), budget=12000)
            if route is not None:
                break
        if route is None:
            for goal_node in goal_candidates:
                route = _simple_route(world, start_node, goal_node, (tx, ty), budget=14000)
                if route is not None:
                    break
        if route is None and not se.get("ow"):
            alt_dir = -s_dir
            alt_node = se["b"] if alt_dir == 1 else se["a"]
            for goal_node in goal_candidates:
                route = _simple_route(world, alt_node, goal_node, (tx, ty), budget=14000)
                if route is not None:
                    s_dir = alt_dir
                    break
    if route is None:
        return [], []

    raw = []

    def append_pt(px, py, bridge):
        if raw and (px - raw[-1][0]) ** 2 + (py - raw[-1][1]) ** 2 < 0.36:
            return
        raw.append((px, py, _edge_height(world, px, py, bridge)))

    s_br = bool(se.get("bridge"))
    append_pt(s_px, s_py, s_br)
    if s_ei == g_ei:
        if s_k < g_k:
            for p in s_pts[s_k + 1:g_k + 1]:
                append_pt(p[0], p[1], s_br)
        elif s_k > g_k:
            for p in reversed(s_pts[g_k + 1:s_k + 1]):
                append_pt(p[0], p[1], s_br)
        append_pt(g_px, g_py, s_br)
    else:
        if s_dir == 1:
            for p in s_pts[s_k + 1:]:
                append_pt(p[0], p[1], s_br)
        else:
            for p in reversed(s_pts[:s_k + 1]):
                append_pt(p[0], p[1], s_br)
        for idx_r, (ei, direction) in enumerate(route):
            e = edges[ei]
            br = bool(e.get("bridge"))
            if idx_r == len(route) - 1 and ei == g_ei:
                if direction == 1:
                    for p in g_pts[1:g_k + 1]:
                        append_pt(p[0], p[1], br)
                else:
                    for p in reversed(g_pts[g_k + 1:-1]):
                        append_pt(p[0], p[1], br)
                append_pt(g_px, g_py, br)
                break
            pts = e["pts"] if direction == 1 else list(reversed(e["pts"]))
            for p in pts[1:]:
                append_pt(p[0], p[1], br)
        else:
            # Final approach along goal edge toward projected destination.
            g_br = bool(ge.get("bridge"))
            if raw:
                last_x, last_y = raw[-1][0], raw[-1][1]
                d_a = (last_x - g_pts[0][0]) ** 2 + (last_y - g_pts[0][1]) ** 2
                d_b = (last_x - g_pts[-1][0]) ** 2 + (last_y - g_pts[-1][1]) ** 2
                if d_a <= d_b:
                    for p in g_pts[1:g_k + 1]:
                        append_pt(p[0], p[1], g_br)
                else:
                    for p in reversed(g_pts[g_k + 1:-1]):
                        append_pt(p[0], p[1], g_br)
            append_pt(g_px, g_py, g_br)

    # Detect turn points along the polyline (heading change >= 32 deg, spaced >= 14 m apart).
    turns = []
    last_turn = None
    for i in range(1, len(raw) - 1):
        ax, ay, _ = raw[i - 1]
        bx, by, bz = raw[i]
        cx, cy, _ = raw[i + 1]
        in_len = math.hypot(bx - ax, by - ay)
        out_len = math.hypot(cx - bx, cy - by)
        if in_len < 1.5 or out_len < 1.5:
            continue
        ang_in = math.atan2(by - ay, bx - ax)
        ang_out = math.atan2(cy - by, cx - bx)
        delta = math.remainder(ang_out - ang_in, math.tau)
        if abs(delta) >= _TURN_RAD:
            if last_turn is None or (bx - last_turn[0]) ** 2 + (by - last_turn[1]) ** 2 >= 14.0 ** 2:
                turns.append((bx, by, bz + 0.06, ang_out))
                last_turn = (bx, by)
    return raw, turns


START_AHEAD = 15.0                                            # m: the GPS line starts at least this far in front of the car


class MissionGPS:
    """Visual turn-by-turn 3D GPS overlay for map 'Навигирај' routes and active mission driving."""

    def __init__(self, world):
        self.world = world
        self.active = False
        self.mode = "mission"            # "map" (cyan hovering AR line) or "mission" (magenta road ribbon)
        self.path = []
        self.turns = []
        self._dest = None
        self.seed = None
        self._recalc_cd = 0.0

    @staticmethod
    def _target(sim):
        """Return (mode, (tx, ty)) for the active navigation target (map waypoint or mission destination), or (None, None)."""
        wp = getattr(sim, "map_wp", None)
        if wp is not None:
            if sim.mode == "car" and (sim.car is None or not sim.car.alive or sim.car.kind in vehicles.FLY):
                return None, None
            fx, fy = sim.focus()[:2]
            if math.hypot(wp[0] - fx, wp[1] - fy) > 20.0:
                return "map", (float(wp[0]), float(wp[1]))
        missions = getattr(sim, "missions", None)
        if missions is None or not missions.enabled or missions.active is None:
            return None, None
        if sim.mode != "car" or sim.car is None or not sim.car.alive or sim.car.kind in vehicles.FLY:
            return None, None
        task = missions.step()
        if task is None or task["kind"] in _STATIC_TASKS:
            return None, None
        dest = missions.destination()
        if dest is None:
            return None, None
        fx, fy = sim.focus()[:2]
        if math.hypot(dest[0] - fx, dest[1] - fy) > 20.0:
            return "mission", (float(dest[0]), float(dest[1]))
        return None, None

    @staticmethod
    def _origin(sim):
        if sim.mode == "car" and sim.car is not None:
            return sim.car.x, sim.car.y, sim.car.h
        if getattr(sim, "walker", None) is not None:
            return sim.walker.x, sim.walker.y, sim.walker.h
        fx, fy = sim.focus()[:2]
        return fx, fy, 0.0

    def can_use(self, sim):
        mode, dest = self._target(sim)
        return mode is not None and dest is not None

    def clear(self):
        self.path = []
        self.turns = []
        self._dest = None

    def toggle(self, sim):
        if not self.can_use(sim):
            self.active = False
            self.clear()
            return False
        self.active = not self.active
        if self.active:
            self._recompute(sim)
        else:
            self.clear()
        return self.active

    def _recompute(self, sim):
        mode, dest = self._target(sim)
        if mode is None or dest is None:
            self.clear()
            return
        self.mode = mode
        self._dest = dest
        ox, oy, oh = self._origin(sim)
        self.seed = (ox, oy, oh, *dest)
        self.path, self.turns = _build_polyline(self.world, *self.seed)
        self._recalc_cd = 1.0

    def sync_remote(self, mode, seed, points, turns, head):
        # Rebuild only on reroutes. Remaining counts also catch up after missed packets.
        if self.seed != seed:
            self.seed = seed
            self.path, self.turns = _build_polyline(self.world, *seed)
        self.mode = mode
        self.active = 2 <= points <= len(self.path)
        if self.active:
            del self.path[:len(self.path) - points]
            self.path[0] = head
            del self.turns[:max(0, len(self.turns) - turns)]

    def update(self, sim, dt):
        self._recalc_cd = max(0.0, self._recalc_cd - dt)
        mode, dest = self._target(sim)
        if mode is None or dest is None:
            if self.active or self.path:
                self.active = False
                self.clear()
            return
        if not self.active:
            return
        if self._dest != dest or self.mode != mode:
            self._recompute(sim)
            return
        cx, cy, ch = self._origin(sim)
        if len(self.path) >= 2:
            # Trim passed vertices from the front of the polyline.
            scan = min(len(self.path) - 1, 18)
            best_i = 0
            best_d2 = math.inf
            best_proj = None
            for i in range(scan):
                ax, ay, az = self.path[i]
                bx, by, bz = self.path[i + 1]
                dx, dy = bx - ax, by - ay
                l2 = dx * dx + dy * dy
                t = 0.0 if l2 < 1e-9 else max(0.0, min(1.0, ((cx - ax) * dx + (cy - ay) * dy) / l2))
                px, py, pz = ax + dx * t, ay + dy * t, az + (bz - az) * t
                d2 = (px - cx) ** 2 + (py - cy) ** 2
                if d2 < best_d2:
                    best_d2 = d2
                    best_i = i
                    best_proj = (px, py, pz)
            if best_d2 > 26.0 * 26.0 and self._recalc_cd <= 0.0:
                self._recompute(sim)
                return
            if best_proj is not None:
                self.path = [best_proj, *self.path[best_i + 1:]]
            # Drop turns that are already behind or within 7 m of the player.
            if self.turns:
                hx, hy = math.cos(ch), math.sin(ch)
                while self.turns:
                    tx, ty, _tz, _ang = self.turns[0]
                    dx_, dy_ = tx - cx, ty - cy
                    if dx_ * dx_ + dy_ * dy_ < 49.0 and (dx_ * hx + dy_ * hy) < 2.0:
                        self.turns.pop(0)
                    else:
                        break
        elif self._recalc_cd <= 0.0:
            self._recompute(sim)

    def _lookahead_limit(self):
        """Return max cumulative distance to render so at least 3 turns ahead (+65 m) are always shown."""
        min_dist = 360.0
        if len(self.turns) >= 3:
            t3x, t3y = self.turns[2][0], self.turns[2][1]
            cum = 0.0
            for i in range(len(self.path) - 1):
                ax, ay, _ = self.path[i]
                bx, by, _ = self.path[i + 1]
                seg = math.hypot(bx - ax, by - ay)
                cum += seg
                if (bx - t3x) ** 2 + (by - t3y) ** 2 < 25.0:
                    return max(min_dist, cum + 65.0)
        return max(min_dist, 1200.0)

    def draw3d(self, rect, t, rl, color=None):
        """Draw the 3D hovering GPS navigation line (map cyan / mission magenta), chevrons, and turn markers."""
        if not self.active or len(self.path) < 2:
            return
        max_dist = self._lookahead_limit()
        fade_len = 40.0
        is_map = self.mode == "map"

        lift = 0.0
        if color is not None:
            col_aura = col_core = col_turn_h = color
            col_chev = col_turn_i = tuple((c + 255) // 2 for c in color)
            # Separate coincident ribbons in the same order on every client.
            lift = vehicles.MP_COLORS.index(color) * 0.32
            hover_h = 1.15 if is_map else 0.0
        elif is_map:
            col_aura = (36, 184, 255)
            col_core = (175, 242, 255)
            col_chev = (238, 252, 255)
            col_turn_h = (36, 184, 255)
            col_turn_i = (225, 250, 255)
            hover_h = 1.15
        else:
            col_aura = (247, 58, 191)
            col_core = (255, 88, 224)
            col_chev = (255, 218, 248)
            col_turn_h = (247, 58, 191)
            col_turn_i = (255, 235, 252)
            hover_h = 0.0

        rl.rl_draw_render_batch_active()
        rl.rl_disable_depth_mask()
        rl.rl_disable_backface_culling()
        try:
            rl.rl_begin(rl.RL_TRIANGLES)

            def quad(ax, az, ay, bx, bz, by, cx, cz, cy, dx, dz, dy, r, g, b, a):
                ai = int(max(0, min(255, a)))
                if ai <= 0:
                    return
                rl.rl_color4ub(r, g, b, ai)
                rl.rl_vertex3f(ax, az, ay)
                rl.rl_vertex3f(bx, bz, by)
                rl.rl_vertex3f(cx, cz, cy)
                rl.rl_vertex3f(ax, az, ay)
                rl.rl_vertex3f(cx, cz, cy)
                rl.rl_vertex3f(dx, dz, dy)

            def chevron_3d(px, py, pz, ang, scale, r, g, b, a):
                ai = int(max(0, min(255, a)))
                if ai <= 0:
                    return
                ca, sa = math.cos(ang), math.sin(ang)
                nx, ny = -sa, ca
                tip = (px + ca * 1.45 * scale, py + sa * 1.45 * scale)
                wr = (px - ca * 0.75 * scale + nx * 1.15 * scale, py - sa * 0.75 * scale + ny * 1.15 * scale)
                wl = (px - ca * 0.75 * scale - nx * 1.15 * scale, py - sa * 0.75 * scale - ny * 1.15 * scale)
                nt = (px - ca * 0.15 * scale, py - sa * 0.15 * scale)
                rl.rl_color4ub(r, g, b, ai)
                rl.rl_vertex3f(tip[0], pz, tip[1])
                rl.rl_vertex3f(wr[0], pz, wr[1])
                rl.rl_vertex3f(nt[0], pz, nt[1])
                rl.rl_vertex3f(tip[0], pz, tip[1])
                rl.rl_vertex3f(nt[0], pz, nt[1])
                rl.rl_vertex3f(wl[0], pz, wl[1])

            # 1. Ground shadow/guide + hovering luminous ribbon + flowing directional chevrons.
            cum = 0.0
            phase = (t * 11.0) % 10.0
            for i in range(len(self.path) - 1):
                if cum >= max_dist:
                    break
                ax, ay, az = self.path[i]
                bx, by, bz = self.path[i + 1]
                az += lift
                bz += lift
                seg = math.hypot(bx - ax, by - ay)
                if seg < 0.1:
                    continue
                ux, uy = (bx - ax) / seg, (by - ay) / seg
                nx, ny = -uy, ux
                s0 = cum
                s1 = cum + seg
                if s1 <= START_AHEAD:                       # the line begins START_AHEAD m in front of the car, not under it
                    cum = s1
                    continue
                if s0 < START_AHEAD:
                    k_ = (START_AHEAD - s0) / seg
                    ax, ay, az = ax + (bx - ax) * k_, ay + (by - ay) * k_, az + (bz - az) * k_
                    seg = s1 - START_AHEAD
                    s0 = START_AHEAD
                fade = 1.0 if s1 < max_dist - fade_len else max(0.0, (max_dist - s0) / fade_len)
                fade *= min(1.0, (s0 - START_AHEAD) / 6.0 + 0.35)         # a short fade-in at the start
                if is_map:
                    # Subtle ground projection strip under the hovering line
                    gw = 0.36
                    quad(ax - nx * gw, az, ay - ny * gw,
                         ax + nx * gw, az, ay + ny * gw,
                         bx + nx * gw, bz, by + ny * gw,
                         bx - nx * gw, bz, by - ny * gw,
                         col_aura[0], col_aura[1], col_aura[2], 46 * fade)
                    # Gently undulating hovering AR navigation ribbon
                    ha = az + hover_h + 0.09 * math.sin(t * 2.8 - s0 * 0.07)
                    hb = bz + hover_h + 0.09 * math.sin(t * 2.8 - s1 * 0.07)
                    aw = 0.40
                    quad(ax - nx * aw, ha, ay - ny * aw,
                         ax + nx * aw, ha, ay + ny * aw,
                         bx + nx * aw, hb, by + ny * aw,
                         bx - nx * aw, hb, by - ny * aw,
                         col_aura[0], col_aura[1], col_aura[2], 92 * fade)
                    cw = 0.13
                    quad(ax - nx * cw, ha + 0.02, ay - ny * cw,
                         ax + nx * cw, ha + 0.02, ay + ny * cw,
                         bx + nx * cw, hb + 0.02, by + ny * cw,
                         bx - nx * cw, hb + 0.02, by - ny * cw,
                         col_core[0], col_core[1], col_core[2], 235 * fade)
                else:
                    gw = 0.52
                    quad(ax - nx * gw, az, ay - ny * gw,
                         ax + nx * gw, az, ay + ny * gw,
                         bx + nx * gw, bz, by + ny * gw,
                         bx - nx * gw, bz, by - ny * gw,
                         col_aura[0], col_aura[1], col_aura[2], 72 * fade)
                    cw = 0.19
                    quad(ax - nx * cw, az + 0.02, ay - ny * cw,
                         ax + nx * cw, az + 0.02, ay + ny * cw,
                         bx + nx * cw, bz + 0.02, by + ny * cw,
                         bx - nx * cw, bz + 0.02, by - ny * cw,
                         col_core[0], col_core[1], col_core[2], 225 * fade)
                # Animated flowing chevrons every 10 m along the path
                first = math.floor((s0 - phase) / 10.0) * 10.0 + phase
                if first < s0:
                    first += 10.0
                ang = math.atan2(uy, ux)
                s = first
                while s <= s1:
                    f = (s - s0) / seg
                    pz_ = az + (bz - az) * f + (hover_h + 0.09 * math.sin(t * 2.8 - s * 0.07) + 0.04 if is_map else 0.04)
                    chevron_3d(ax + (bx - ax) * f, ay + (by - ay) * f, pz_,
                               ang, 0.78 if is_map else 0.72, col_chev[0], col_chev[1], col_chev[2], 240 * fade)
                    s += 10.0
                cum = s1

            # 2. Pulsing turn arrows at significant turns (always render at least the next 3 turns ahead).
            pul = 1.0 + 0.14 * math.sin(t * 5.5)
            shown_turns = self.turns[:max(4, len(self.turns))]
            for idx, (tx, ty, tz, out_ang) in enumerate(shown_turns):
                if idx >= 3:
                    # Beyond the guaranteed 3 turns ahead, skip very distant off-screen turns
                    if (tx - self.path[0][0]) ** 2 + (ty - self.path[0][1]) ** 2 > max_dist * max_dist:
                        continue
                tz_h = tz + lift + (hover_h + 0.14 if is_map else 0.0)
                if is_map:
                    # Subtle vertical light pillar tying the hovering turn arrow to the road surface
                    pw = 0.12
                    quad(tx - pw, tz, ty, tx + pw, tz, ty, tx + pw, tz_h, ty, tx - pw, tz_h, ty,
                         col_turn_h[0], col_turn_h[1], col_turn_h[2], 90)
                    quad(tx, tz, ty - pw, tx, tz, ty + pw, tx, tz_h, ty + pw, tx, tz_h, ty - pw,
                         col_turn_h[0], col_turn_h[1], col_turn_h[2], 90)
                chevron_3d(tx, ty, tz_h, out_ang, 1.55 * pul, col_turn_h[0], col_turn_h[1], col_turn_h[2], 165)
                chevron_3d(tx, ty, tz_h + 0.03, out_ang, 1.15 * pul, col_turn_i[0], col_turn_i[1], col_turn_i[2], 245)

            rl.rl_end()
        finally:
            rl.rl_enable_backface_culling()
            rl.rl_enable_depth_mask()
