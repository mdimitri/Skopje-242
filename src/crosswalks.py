"""Spatial queries shared by the road mesh and the pedestrian simulation."""
import heapq
import math
import time

_BUDGET_MS = 2.0            # a single route search may take at most this long
_BUDGET_CELLS = 1600        # grid cells all route searches of one frame may expand together
_remaining = 0.0
_cells_left = 0


def begin_frame():
    """Called once per pedestrian update: opens this frame's route-search budget."""
    global _remaining, _cells_left
    _remaining = _BUDGET_MS / 1000.0
    _cells_left = _BUDGET_CELLS


def over_budget():
    return _cells_left <= 0 or _remaining <= 0


class CrossingMap:
    CELL = 24

    def __init__(self, zebras=(), cores=()):
        self.zebras, self.cores = {}, {}
        for x, y, dx, dy, width, *details in zebras:
            r = width / 2 + 2
            node = details[2] if len(details) > 2 else None
            self._add(self.zebras, (x, y, dx, dy, width / 2, node), x - r, y - r, x + r, y + r)
        for ring in cores:
            xs, ys = zip(*ring)
            self._add(self.cores, ring, min(xs), min(ys), max(xs), max(ys))

    def _add(self, grid, value, x0, y0, x1, y1):
        for ix in range(int(x0 // self.CELL), int(x1 // self.CELL) + 1):
            for iy in range(int(y0 // self.CELL), int(y1 // self.CELL) + 1):
                grid.setdefault((ix, iy), []).append(value)

    def _zebras_at(self, x, y):
        for px, py, dx, dy, half, node in self.zebras.get((int(x // self.CELL), int(y // self.CELL)), ()):
            ox, oy = x - px, y - py
            if abs(ox * dx + oy * dy) <= 1.55 and abs(oy * dx - ox * dy) <= half + 1.0:
                yield px, py, node

    def zebra(self, x, y):
        return next(self._zebras_at(x, y), None) is not None

    def wait_for_signal(self, x, y, tx, ty, lights):
        if lights is None or self.zebra(x, y):
            return False
        return any(node in lights.candidate_groups and not lights.pedestrian_green(node)
                   for _, _, node in self._zebras_at(tx, ty))

    def core(self, x, y):
        for ring in self.cores.get((int(x // self.CELL), int(y // self.CELL)), ()):
            if all((bx - ax) * (y - ay) >= (by - ay) * (x - ax)
                   for (ax, ay), (bx, by) in zip(ring, (*ring[1:], ring[0]))):
                return True
        return False

    def nearest_zebra(self, x, y, max_dist=18.0):
        """Return (px, py, dx, dy, half, node) of the closest zebra within max_dist, or None."""
        best_d2, best = max_dist * max_dist, None
        for ix in range(math.floor((x-max_dist)/self.CELL), math.floor((x+max_dist)/self.CELL)+1):
            for iy in range(math.floor((y-max_dist)/self.CELL), math.floor((y+max_dist)/self.CELL)+1):
                for z in self.zebras.get((ix, iy), ()):
                    d2 = (z[0] - x) ** 2 + (z[1] - y) ** 2
                    if d2 < best_d2:
                        best_d2, best = d2, z
        return best


def crosses_wall(world, x, y, tx, ty):
    if not hasattr(world, "edges_near"):
        return False
    dx, dy = tx - x, ty - y
    for ax, ay, bx, by in world.edges_near((x + tx) / 2, (y + ty) / 2, math.hypot(dx, dy) / 2 + 0.3):
        wx, wy = bx - ax, by - ay
        cross = dx * wy - dy * wx
        if abs(cross) < 1e-6:
            continue
        ox, oy = ax - x, ay - y
        t, u = (ox * wy - oy * wx) / cross, (ox * dy - oy * dx) / cross
        if 0.0 < t <= 1.0 and 0.0 <= u <= 1.0:
            return True
    return False


def segment_clear(world, a, b, sample=0.75):
    """True when the straight segment a->b stays on walkable ground and crosses no building wall."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    dist = math.hypot(dx, dy)
    steps = max(1, math.ceil(dist / sample))
    pg = getattr(world, "pedestrian_ground", None)
    if pg is not None:
        for i in range(1, steps + 1):
            f = i / steps
            if not pg(a[0] + dx * f, a[1] + dy * f):
                return False
    return not crosses_wall(world, a[0], a[1], b[0], b[1])


def _string_pull(world, start, path):
    """Collapse collinear/visible grid steps into direct straight-line waypoints (Theta*-style)."""
    if len(path) <= 1:
        return path
    pts = [start, *path]
    out = []
    i = 0
    n = len(pts)
    while i < n - 1:
        j = n - 1
        while j > i + 1 and not segment_clear(world, pts[i], pts[j]):
            j -= 1
        out.append(pts[j])
        i = j
    return out


def walk_path(world, start, goal, max_cells=320, *, shared=False):
    """Charge only search time, leaving independent non-crowd callers their own budget."""
    global _remaining
    start_time = time.perf_counter()
    if not shared:
        return _search(world, start, goal, max_cells, start_time + _BUDGET_MS / 1000, False)
    if over_budget():
        return None
    try:
        return _search(world, start, goal, min(max_cells, _cells_left), start_time + _remaining, True)
    finally:
        _remaining -= time.perf_counter() - start_time


def _search(world, start, goal, max_cells, stop, shared):
    """Find a short string-pulled route around asphalt cores, crossing roads only at marked crossings."""
    if segment_clear(world, start, goal):
        return [goal]
    step = 2.0
    origin = round(start[0] / step), round(start[1] / step)
    finish = round(goal[0] / step), round(goal[1] / step)
    todo = [(math.dist(origin, finish), 0.0, origin)]
    best, links = {origin: 0.0}, {}
    global _cells_left
    while todo and len(best) < max_cells:
        if time.perf_counter() > stop:                # out of time: give up like "no route" (the caller retries later)
            _cells_left -= len(best) if shared else 0
            return None
        _, cost, cell = heapq.heappop(todo)
        if cost != best[cell]:
            continue
        point = start if cell == origin else (cell[0] * step, cell[1] * step)
        if math.dist(point, goal) <= 3.2 and segment_clear(world, point, goal):
            _cells_left -= len(best) if shared else 0
            path = [goal]
            while cell != origin:
                path.append((cell[0] * step, cell[1] * step))
                cell = links[cell]
            path.reverse()
            return _string_pull(world, start, path)
        for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            cell2 = cell[0] + dx, cell[1] + dy
            target = cell2[0] * step, cell2[1] * step
            new = cost + math.hypot(dx, dy)
            if new < best.get(cell2, math.inf) and segment_clear(world, point, target):
                best[cell2], links[cell2] = new, cell
                heapq.heappush(todo, (new + math.dist(cell2, finish), new, cell2))
    _cells_left -= len(best) if shared else 0
    return None
