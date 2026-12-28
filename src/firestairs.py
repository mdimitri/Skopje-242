"""Fit the final solid-mesh runs emitted by tools/escapes.py to the live roofs."""
import math
from functools import lru_cache

import numpy as np

import startcache

# Each flight and landing comprises 18 six-sided prisms. Jump wedges follow all stairs.
FLIGHT, RAMP = 18 * 36, 90
SCALE = .80


@lru_cache(maxsize=12)
def _surfaces(path, offset, count):
    """Keep projected triangles only for buildings currently being traversed."""
    t = np.memmap(path, 'f', 'r', offset=offset, shape=(count // 3, 3, 3))
    a, b, c = t.transpose(1, 0, 2)
    u, v = b - a, c - a
    det = u[:, 0] * v[:, 2] - u[:, 2] * v[:, 0]
    ok = (np.abs(det) > 1e-6) & (t[:, :, 1].max(1) > 1.)
    t = t[ok]
    return t.min(1), t.max(1), a[ok], u[ok], v[ok], det[ok]


@lru_cache(maxsize=64)
def _patch(path, offset, count, x, z):
    lo, hi, *planes = _surfaces(path, offset, count)
    hit = (lo[:, 0] <= x+2) & (hi[:, 0] >= x) & (lo[:, 2] <= z+2) & (hi[:, 2] >= z)
    return tuple(p[hit].astype(float) for p in planes)


def surface(asset, x, z, fallback):
    """Upper envelope at the feet, including pitched faces, parapets and rooftop equipment."""
    path, (offset, count), base, _, dx, dz = asset
    x, z = x-dx, z-dz
    a, u, v, det = _patch(path, offset, count, 2*math.floor(x/2), 2*math.floor(z/2))
    dx, dz = x - a[:, 0], z - a[:, 2]
    s = (dx * v[:, 2] - dz * v[:, 0]) / det
    t = (dz * u[:, 0] - dx * u[:, 2]) / det
    hit = (s >= -1e-6) & (t >= -1e-6) & (s+t <= 1.000001)
    if hit.any():
        return base + float((a[:, 1] + s*u[:, 1] + t*v[:, 1])[hit].max())
    return fallback


def _roof(asset, x, z):
    """Highest surface at the ride exit, excluding antennae and penthouses elsewhere."""
    path, (offset, count), base, peak, shift_x, shift_z = asset
    x, z = x - shift_x, z - shift_z
    tri = np.memmap(path, 'f', 'r', offset=offset, shape=(count // 3, 3, 3))
    a, b, c = tri.transpose(1, 0, 2)
    u, v = b - a, c - a
    dx, dz = x - a[:, 0], z - a[:, 2]
    det = u[:, 0] * v[:, 2] - u[:, 2] * v[:, 0]
    valid = np.abs(det) > 1e-6
    det[~valid] = 1
    s = (dx * v[:, 2] - dz * v[:, 0]) / det
    t = (dz * u[:, 0] - dx * u[:, 2]) / det
    inside = valid & (s >= 0) & (t >= 0) & (s + t <= 1)
    if inside.any():
        h = float((a[:, 1] + s * u[:, 1] + t * v[:, 1])[inside].max())
        if h > 1:
            return base + h
    # A setback may leave the exit just outside the detailed shell. Use the closest
    # substantial horizontal roof face instead of a rooftop fixture.
    flat = (np.abs(det) > 1.) & (np.ptp(tri[:, :, 1], axis=1) < .02) & (a[:, 1] > (peak - base) * .55)
    if flat.any():
        centers = tri[flat].mean(axis=1)
        nearest = np.argmin((centers[:, 0] - x)**2 + (centers[:, 2] - z)**2)
        return base + float(centers[nearest, 1])
    return peak


def fit(world, roofs):
    """Keep flights, landings, ride prompts, roof collision and jump wedges together."""
    world.stair_spans = {}
    stairs = getattr(world, "esc", {}).get("stairs", ())
    world.stair_heights = {}
    if not stairs or getattr(world, "version", 0) < 100:
        return

    def chunk(x, z):
        return math.floor(x / world.chunk), math.floor(z / world.chunk)

    jobs = []
    for stair in stairs:
        a, b = stair["path"][:2]
        # Wall midpoint used by the baker: toe offset = .50 gap + half a 1.40 m flight.
        mid = tuple((a[i] + b[i]) * .5 - 1.2 * stair["n"][i] for i in range(2))
        jobs.append((stair, mid))

    def scaled(x, z, mid):
        return (mid[0] + (x - mid[0]) * SCALE, mid[1] + (z - mid[1]) * SCALE)

    def heights():
        return {s["b"]: _roof(roofs[s["b"]], *scaled(*s["path"][-1][:2], mid))
                for s, mid in jobs if s["b"] in roofs}

    if roofs:
        world.stair_heights = startcache.cached(world, "stair_roofs", (_roof, fit, SCALE), heights, tuple(roofs.items()))
    old = world.plats
    plats, moved = [], []
    cursor = 0
    bare = getattr(world, "no_stairs", ())                  # landmarks whose fronts stay free of fire stairs
    world.esc["stairs"] = [s for s in stairs if s["b"] not in bare]
    for s, mid in jobs:
        nf, path = s["floors"], s["path"]
        if s["b"] in bare:
            world.stair_spans.setdefault(chunk(*mid), []).append((nf * FLIGHT, mid, [], path[0][2], 1., 1.))
            cursor += 2 * nf + 1
            continue
        ground = path[0][2]
        roof = world.stair_heights.get(s["b"], s["roof"])
        # Add/remove pairs so the upper landing stays on the same end of the wall.
        count = max(2 + nf % 2, nf + 2 * round(((roof - ground) / 3.2 - nf) / 2)) if s["b"] in roofs else nf
        rise = (roof - ground) / count
        source = [j if j < nf - 1 else j % 2 for j in range(count - 1)] + [nf - 1]
        world.stair_spans.setdefault(chunk(*mid), []).append((nf * FLIGHT, mid, source, ground,
                                                              (s["roof"] - ground) / nf, rise))
        ride = []
        for j, k in enumerate(source):
            low, high = ground + j * rise, ground + (j + 1) * rise
            for i, h in enumerate((low, high, high)):
                ride.append([*scaled(*path[3*k + i][:2], mid), h])
            for i in (0, 1):
                _, x, z, ux, uz, hl, hw, _, _ = old[cursor + 2*k + i]
                plats.append((0, *scaled(x, z, mid), ux, uz, hl * SCALE, hw * SCALE, high if i else low, high))
        cursor += 2 * nf
        _, ring, before = old[cursor]
        exit_x, exit_z = scaled(*path[-1][:2], mid)
        if not world._in_ring(exit_x, exit_z, ring):
            # A landing at a tapered corner can overshoot the end of its wall.
            exit_x, exit_z = (mid[i] - stair_n for i, stair_n in enumerate(s["n"]))
        ride.append([exit_x, exit_z, roof])
        cursor += 1
        plats.append((1, ring, roof))
        if before != roof:
            moved.append((ring, before, roof))
        s.update(path=ride, toe=ride[0][:2], roof=roof, floors=count)

    for jump in world.esc["jumps"]:
        for end in "ab":
            pl = old[cursor]
            cursor += 1
            delta = next((h - prev for ring, prev, h in moved
                          if prev == pl[7] and world._in_ring(pl[1], pl[2], ring)), 0.)
            jump["h" + end] += delta
            plats.append((*pl[:7], pl[7] + delta, pl[8] + delta))
            world.stair_spans.setdefault(chunk(*jump[end]), []).append((RAMP, delta))
    world.plats = plats + old[cursor:]


def mesh(spans, pos, uv, col, added=0):
    """Remap only the stair/ramp tail during chunk preparation, preserving all preceding offsets.
    added: vertices of Ultra models that follow the chunk's own mesh and stay as they are."""
    start = len(pos) - added - sum(span[0] for span in spans)
    resize = any(len(s) > 2 and len(s[2]) * FLIGHT != s[0] for s in spans)
    if resize:
        runs = [(pos[:start], uv[:start], col[:start])]
    else:
        pos = pos.copy()
    for span in spans:
        end = start + span[0]
        if len(span) == 2:
            p = pos[start:end]
            if resize:
                p = p.copy()
                runs.append((p, uv[start:end], col[start:end]))
            p[:, 1] += span[1]
        else:
            _, mid, source, ground, old_rise, rise = span
            if not source:
                start = end
                continue
            if resize:
                p, tex, rgba = [a[start:end].reshape(-1, FLIGHT, a.shape[1])[source] for a in (pos, uv, col)]
                runs.append(tuple(a.reshape(-1, a.shape[-1]) for a in (p, tex, rgba)))
            else:
                p = pos[start:end].reshape(-1, FLIGHT, 3)
            for axis, center in zip((0, 2), mid):
                p[:, :, axis] = center + (p[:, :, axis] - center) * SCALE
            if rise != old_rise or len(source) * FLIGHT != span[0]:
                # Vertices are attached to either end of a flight. Preserve rail height and planted legs.
                y = p[:, :, 1]
                level = np.rint((y - ground) / old_rise)
                target = level + (np.arange(len(source)) - source)[:, None]
                shift = target * rise - level * old_rise
                # Only the last two prisms have feet anchored to ground.
                shift[:, -72:][y[:, -72:] < ground] = 0
                y += shift
        start = end
    if resize:
        runs.append((pos[start:], uv[start:], col[start:]))
    return tuple(np.concatenate(group) for group in zip(*runs)) if resize else (pos, uv, col)
