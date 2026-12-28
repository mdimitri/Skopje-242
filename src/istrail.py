"""Ultra railway geometry shared by the asset builder and live train paths."""

import math

import numpy as np

CENTRE = (1480.0, 701.0)
ROT = np.array([[5.0, 6.0], [-6.0, 5.0]]) / math.sqrt(61)
HALLS = {"osm_144759771_Skopje_Rail", "osm_1512281050_Skopje_Bus"}
DECK = "osm_square_istok_station_deck"
APPROACHES = {"osm_square_istok_approach_ne", "osm_square_istok_approach_sw"}
STOPS = {"osm_square_istok_lisice": "Лисиче", "osm_square_istok_madzari": "Маџари"}
TRACKS = (-41.7, -27.6, -23.45, -8.7, -3.2, 13.0, 16.7, 32.1, 37.7, 53.3)
LIMIT = 460.0


def approaches(lines):
    """Align the through tracks and northeast siding, retaining all original branch endpoints outside the blend."""
    for i, line in enumerate(lines):
        q = np.array(line, float)
        p = (q[:, :2] - CENTRE) @ ROT
        idx = np.flatnonzero((abs(p[:, 0]) < LIMIT) & (abs(p[:, 1]) < 60))
        if not len(idx):
            continue
        mid = idx[np.argmin(abs(p[idx, 0]))]
        x, z = p[mid]
        if abs(x) > 10 and not (70 < x < 85 and 35 < z < 40):
            continue
        rail = min(TRACKS, key=lambda a: abs(a - z))
        # Sample the deck joints explicitly. Trains and the mesh use these same vertices.
        out = []
        for j, b in enumerate(p):
            if j and abs(b[1]) < 60 and abs(p[j - 1, 1]) < 60:
                a = p[j - 1]
                for end in (-LIMIT, -146.0, 156.0, LIMIT):
                    if min(a[0], b[0]) < end < max(a[0], b[0]):
                        t = (end - a[0]) / (b[0] - a[0])
                        out.append((end, a[1] + t * (b[1] - a[1]), q[j - 1, 2] + t * (q[j, 2] - q[j - 1, 2])))
            out.append((*b, q[j, 2]))
        local = np.array(out)
        x, z, y = local.T
        k = (abs(x) <= LIMIT + 0.001) & (abs(z) < 60)
        t = np.clip(np.maximum((-146 - x) / 314, (x - 156) / 304), 0, 1)
        u = t * t * (3 - 2 * t)
        z[k] = rail + (z[k] - rail) * np.minimum(1, u[k] * 3)
        # One vertical curve per approach so all turnouts meet at the same height.
        y[k] = (
            10.74
            + (np.where(x[k] < 0, 1.6, 0.0) - 10.74) * u[k]
            + (y[k] - np.where(x[k] < 0, 1.6, 0.0)) * np.clip((t[k] - 0.94) / 0.06, 0, 1)
        )
        yield i, local[k], [tuple(row) for row in np.column_stack((local[:, :2] @ ROT.T + CENTRE, y))]


def footprint(station, x, z, pad=0):
    name, sx, sz, a = station
    if name == "Скопје":
        u, v = (np.array((x, z)) - CENTRE) @ ROT
        return -65 - pad < u < 17 + pad and abs(v) < 46 + pad
    u = (x - sx) * math.cos(a) + (z - sz) * math.sin(a)
    v = (z - sz) * math.cos(a) - (x - sx) * math.sin(a)
    return (
        abs(u) < 40 + pad
        and abs(v) < 3 + pad
        or abs(u) < 11 + pad
        and -1 - pad < v * (1 if name == "Лисиче" else -1) < (18 if name == "Лисиче" else 23) + pad
    )


def garden_spans(pos, col, stations):
    """tools/fill.garden is a run of fence boxes, beds, shed, roof and an eight-sided barrel."""
    wood = (134, 103, 70)
    for j in np.flatnonzero((col[24::3, :3] == wood).all(1)) * 3:
        if j < 900 or j + 126 > len(pos) or abs(pos[j + 2, 1] - pos[j + 1, 1] - 1.9) > 0.005:
            continue
        if abs(math.dist(pos[j, ::2], pos[j + 1, ::2]) - 2) > 0.003:
            continue
        x, z = (pos[j, ::2] + pos[j + 7, ::2]) * 0.5
        if not any(footprint(st, x, z, 8) for st in stations):
            continue
        # The eight horizontal rails precede two boxes per bed, then the shed.
        start = j
        while start >= 30 and abs(math.dist(pos[start - 29, ::2], pos[start - 23, ::2]) - 0.45) < 0.003:
            start -= 60
        start -= 240
        while start >= 30 and abs(math.dist(pos[start - 30, ::2], pos[start - 29, ::2]) - 0.08) < 0.003:
            start -= 30
        if 28 * 30 <= j - start <= 42 * 30:
            yield int(start), int(j + 126 - start)


def legacy_boxes(pos, col, stations, centre):
    """Identify tools/rail.py G.box spans by top colour, dimensions and site. Leave road furniture intact."""
    if len(pos) < 30:
        return []
    top = col[:, :3]
    starts = np.flatnonzero((top[24:-5:3, 0] == 168) & (top[24:-5:3, 1] == 166)) * 3
    spans = list(garden_spans(pos, col, stations))
    for j in starts:
        if pos[j + 1, 1] != pos[j, 1] or j + 540 > len(pos) or abs(math.dist(pos[j, ::2], pos[j + 1, ::2]) - 60) > 0.01:
            continue
        mid = (pos[j, ::2] + pos[j + 7, ::2]) * 0.5
        if any(math.dist(mid, (x - 4.2 * math.sin(a), z + 4.2 * math.cos(a))) < 0.02 for _, x, z, a in stations):
            spans.append((int(j), 540))
    if centre:
        # G.box emits four sides and a top, each six vertices, with fixed upward face shading.
        for rgb, depths in [
            ((168, 166, 161), (6.0, 5.8, 2.8)),
            ((134, 132, 126), (0.3, 1.1)),
            ((105, 99, 92), (4.2, 2.8)),
            ((92, 94, 101), (0.08, 0.11)),
            ((70, 57, 46), (2.5,)),
            ((118, 117, 111), (1.5,)),
        ]:
            j = np.flatnonzero((top[24:-5:3] == rgb).all(1)) * 3
            j = j[
                (pos[j + 1, 0] == pos[j + 2, 0])
                & (pos[j + 1, 2] == pos[j + 2, 2])
                & (pos[j, 0] == pos[j + 24, 0])
                & (pos[j, 2] == pos[j + 24, 2])
                & (pos[j, 1] < pos[j + 24, 1])
            ]
            dep = np.linalg.norm(pos[j + 7, ::2] - pos[j + 1, ::2], axis=1)
            x, z = ((0.5 * (pos[j, ::2] + pos[j + 7, ::2]) - CENTRE) @ ROT).T
            hits = (abs(x) < LIMIT) & (abs(z) < 60) & (np.min(abs(dep[:, None] - depths), axis=1) < 0.003)
            spans.extend((int(start), 30) for start in j[hits])
    return spans


def install(world, names, installed, hide):
    """Only retire base-world geometry for complete, installed stations."""
    import json

    centre = DECK in names
    active = {STOPS[n] for n in names if n in STOPS}
    if centre:
        active.add("Скопје")
        lines = list(world.track["lines"])
        for i, _, pts in approaches(lines):
            lines[i] = pts
        world.track = dict(world.track, lines=lines)
    stations = [s for s in world.stations if s[0] in active]

    # Remove the shed circles and autocollide samples of the retired station and garden geometry.
    def retired(p):
        extra = len(p) > 5 and isinstance(p[5], (list, tuple)) and tuple(p[5][:2]) == (0.01, 99.0)
        if not extra and p[2] != 1.5:
            return False
        return any(math.dist(p[:2], st[1:3]) < 88 and footprint(st, *p[:2], 0 if extra else 8) for st in stations)

    world.posts = [p for p in world.posts if not retired(p)]
    world.rail_stops = {}
    world.rail_walks = []
    for name in sorted(names | (APPROACHES if centre else set())):
        with installed[name].with_name("manifest.json").open(encoding="utf8") as f:
            data = json.load(f)[0]
        world.rail_walks.extend(data["walks"])
        if name in names:
            world.rail_stops[STOPS.get(name, "Скопје")] = data["alight"]
    for key, ch in world.chunks.items():
        span = ch["m"].get(3)
        if not span:
            continue
        x, z = [(a + 0.5) * world.chunk for a in key]
        near = centre and math.dist((x, z), CENTRE) < LIMIT + world.chunk
        if near or any(math.dist((x, z), s[1:3]) < world.chunk for s in stations):
            pos, _, col = world.mesh_arrays(*span)
            cuts = legacy_boxes(pos, col, stations, near)
            if cuts:
                hide.setdefault((key, 3), []).extend(cuts)


def walkways(world):
    # Do not mutate the cached lists while the background cache writer is using them.
    rings = {tuple(map(tuple, r)) for r in getattr(world, "rail_rings", ())}
    rings.update(
        tuple(map(tuple, world.buildings[i]["ring"]))
        for i in world.gates
        if math.dist(world.buildings[i]["ring"][0], CENTRE) < 70.0
    )
    grid = dict(world.pg2)
    for cell, ps in world.pg2.items():
        if math.dist((8 * cell[0], 8 * cell[1]), CENTRE) < 90:
            grid[cell] = [p for p in ps if p[0] != 1 or tuple(map(tuple, p[1])) not in rings]
    copied = set()
    for p in world.rail_walks:
        _, x, z, c, s, w, d, _, _ = p
        a, b = abs(c) * w + abs(s) * d, abs(s) * w + abs(c) * d
        for i in range(math.floor((x - a) / 8), math.floor((x + a) / 8) + 1):
            for j in range(math.floor((z - b) / 8), math.floor((z + b) / 8) + 1):
                key = i, j
                if key not in copied:
                    grid[key] = list(grid.get(key, ()))
                    copied.add(key)
                grid[key].append(p)
    world.pg2 = grid
