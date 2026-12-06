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


class MissionGPS:
    """Visual turn-by-turn magenta road GPS overlay for active mission driving."""

    def __init__(self, world):
        self.world = world
        self.active = False
        self.path = []
        self.turns = []
        self._dest = None
        self._recalc_cd = 0.0

    def can_use(self, sim):
        missions = getattr(sim, "missions", None)
        if missions is None or not missions.enabled or missions.active is None:
            return False
        if sim.mode != "car" or sim.car is None or not sim.car.alive or sim.car.kind in vehicles.FLY:
            return False
        task = missions.step()
        if task is None or task["kind"] in _STATIC_TASKS:
            return False
        dest = missions.destination()
        if dest is None:
            return False
        fx, fy = sim.focus()[:2]
        return math.hypot(dest[0] - fx, dest[1] - fy) > 20.0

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
        dest = sim.missions.destination()
        if dest is None or sim.car is None:
            self.clear()
            return
        self._dest = (float(dest[0]), float(dest[1]))
        self.path, self.turns = _build_polyline(
            self.world, sim.car.x, sim.car.y, sim.car.h, dest[0], dest[1]
        )
        self._recalc_cd = 1.0

    def update(self, sim, dt):
        self._recalc_cd = max(0.0, self._recalc_cd - dt)
        missions = getattr(sim, "missions", None)
        if missions is None or not missions.enabled or missions.active is None or missions.destination() is None:
            if self.active or self.path:
                self.active = False
                self.clear()
            return
        if not self.active or not self.can_use(sim):
            return
        dest = missions.destination()
        dxy = (float(dest[0]), float(dest[1]))
        if self._dest != dxy:
            self._recompute(sim)
            return
        cx, cy = sim.car.x, sim.car.y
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
            # Drop turns that are already behind or within 7 m of the car.
            if self.turns:
                hx, hy = math.cos(sim.car.h), math.sin(sim.car.h)
                while self.turns:
                    tx, ty, _tz, _ang = self.turns[0]
                    dx_, dy_ = tx - cx, ty - cy
                    if dx_ * dx_ + dy_ * dy_ < 49.0 and (dx_ * hx + dy_ * hy) < 2.0:
                        self.turns.pop(0)
                    else:
                        break
        elif self._recalc_cd <= 0.0:
            self._recompute(sim)

    def draw3d(self, rect, t, rl):
        """Draw the glowing magenta road ribbon, flowing chevrons, and turn arrows in 3D."""
        if not self.active or len(self.path) < 2:
            return
        x0, y0, x1, y1 = rect
        pad = 25.0
        rx0, ry0, rx1, ry1 = x0 - pad, y0 - pad, x1 + pad, y1 + pad

        rl.rl_draw_render_batch_active()
        rl.rl_disable_depth_mask()
        rl.rl_disable_backface_culling()
        try:
            rl.rl_begin(rl.RL_TRIANGLES)

            def quad(ax, az, ay, bx, bz, by, cx, cz, cy, dx, dz, dy, r, g, b, a):
                rl.rl_color4ub(r, g, b, a)
                rl.rl_vertex3f(ax, az, ay)
                rl.rl_vertex3f(bx, bz, by)
                rl.rl_vertex3f(cx, cz, cy)
                rl.rl_vertex3f(ax, az, ay)
                rl.rl_vertex3f(cx, cz, cy)
                rl.rl_vertex3f(dx, dz, dy)

            def chevron_3d(px, py, pz, ang, scale, r, g, b, a):
                ca, sa = math.cos(ang), math.sin(ang)
                nx, ny = -sa, ca
                tip = (px + ca * 1.45 * scale, py + sa * 1.45 * scale)
                wr = (px - ca * 0.75 * scale + nx * 1.15 * scale, py - sa * 0.75 * scale + ny * 1.15 * scale)
                wl = (px - ca * 0.75 * scale - nx * 1.15 * scale, py - sa * 0.75 * scale - ny * 1.15 * scale)
                nt = (px - ca * 0.15 * scale, py - sa * 0.15 * scale)
                rl.rl_color4ub(r, g, b, a)
                rl.rl_vertex3f(tip[0], pz, tip[1])
                rl.rl_vertex3f(wr[0], pz, wr[1])
                rl.rl_vertex3f(nt[0], pz, nt[1])
                rl.rl_vertex3f(tip[0], pz, tip[1])
                rl.rl_vertex3f(nt[0], pz, nt[1])
                rl.rl_vertex3f(wl[0], pz, wl[1])

            # 1. Outer soft magenta glow + crisp inner core ribbon + flowing directional chevrons.
            cum = 0.0
            phase = (t * 11.0) % 10.0
            for i in range(len(self.path) - 1):
                ax, ay, az = self.path[i]
                bx, by, bz = self.path[i + 1]
                seg = math.hypot(bx - ax, by - ay)
                if seg < 0.1:
                    continue
                if (max(ax, bx) < rx0 or min(ax, bx) > rx1 or max(ay, by) < ry0 or min(ay, by) > ry1):
                    cum += seg
                    continue
                ux, uy = (bx - ax) / seg, (by - ay) / seg
                nx, ny = -uy, ux
                # Outer soft glow (half-width 0.95 m)
                gw = 0.95
                quad(ax - nx * gw, az, ay - ny * gw,
                     ax + nx * gw, az, ay + ny * gw,
                     bx + nx * gw, bz, by + ny * gw,
                     bx - nx * gw, bz, by - ny * gw,
                     247, 58, 191, 72)
                # Bright inner magenta core (half-width 0.36 m)
                cw = 0.36
                quad(ax - nx * cw, az + 0.02, ay - ny * cw,
                     ax + nx * cw, az + 0.02, ay + ny * cw,
                     bx + nx * cw, bz + 0.02, by + ny * cw,
                     bx - nx * cw, bz + 0.02, by - ny * cw,
                     255, 88, 224, 225)
                # Animated flowing chevrons every 10 m along the path
                s0 = cum
                s1 = cum + seg
                first = math.floor((s0 - phase) / 10.0) * 10.0 + phase
                if first < s0:
                    first += 10.0
                ang = math.atan2(uy, ux)
                s = first
                while s <= s1:
                    f = (s - s0) / seg
                    chevron_3d(ax + (bx - ax) * f, ay + (by - ay) * f, az + (bz - az) * f + 0.04,
                               ang, 0.72, 255, 218, 248, 235)
                    s += 10.0
                cum = s1

            # 2. Pulsing turn arrows at significant turns.
            pul = 1.0 + 0.14 * math.sin(t * 5.5)
            for tx, ty, tz, out_ang in self.turns:
                if not (rx0 < tx < rx1 and ry0 < ty < ry1):
                    continue
                # Magenta halo chevron + bright white-pink inner chevron
                chevron_3d(tx, ty, tz, out_ang, 1.55 * pul, 247, 58, 191, 150)
                chevron_3d(tx, ty, tz + 0.02, out_ang, 1.15 * pul, 255, 235, 252, 245)

            rl.rl_end()
        finally:
            rl.rl_enable_backface_culling()
            rl.rl_enable_depth_mask()
