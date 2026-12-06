"""Align baked bus shelters and their stop records to the adjoining street."""
import math

import numpy as np

from roadwidth import half_width


def _shelter_span(world, x, z, tx, tz, nx, nz):
    # Seven boxes (roof, three uprights, rear glass and two benches), 30 vertices each.
    expected = (x - 2.4 * tx - nx, world.th(x - nx * (1.6 / 7), z - nz * (1.6 / 7)) + 2.45,
                z - 2.4 * tz - nz)
    for cx in range(math.floor((x - .08) / world.chunk), math.floor((x + .08) / world.chunk) + 1):
        for cz in range(math.floor((z - .08) / world.chunk), math.floor((z + .08) / world.chunk) + 1):
            entry = world.chunks.get((cx, cz), {}).get("m", {}).get(3)
            if entry is None:
                continue
            offset, count = entry
            pos, _, _ = world.mesh_arrays(offset, count)
            for start in 3 * np.flatnonzero(np.all(abs(pos[::3] - expected) < (.095, .35, .095), axis=1)):
                mesh = pos[start:start + 210]
                if len(mesh) != 210 or not np.isclose(np.ptp(mesh[:30, 1]), .1, atol=.003):
                    continue
                roof = mesh[:30]
                along = roof[:, 0] * tx + roof[:, 2] * tz
                depth = roof[:, 0] * nx + roof[:, 2] * nz
                if not (abs(np.ptp(along) - 4.8) < .02 and abs(np.ptp(depth) - 2) < .02
                        and abs(np.ptp(mesh[:, 1]) - 2.55) < .005):
                    continue
                center = (roof.min(axis=0) + roof.max(axis=0)) * .5
                return offset, slice(start, start + 210), mesh, float(center[0]), float(center[2]), float(roof[0, 1] - 2.45)
    return None


def _street_tangent(world, x, z, tx, tz, nx, nz, kerb_x, kerb_z):
    sg = world.sg
    candidates = set()
    for cx in range(math.floor((kerb_x - 12) / sg), math.floor((kerb_x + 12) / sg) + 1):
        for cz in range(math.floor((kerb_z - 12) / sg), math.floor((kerb_z + 12) / sg) + 1):
            candidates.update(world.drive_cells.get((cx, cz), ()))
    best = None
    for i in sorted(candidates):
        edge = world.edges[i]
        if edge["bridge"] or edge["tunnel"]:
            continue
        for j, ((ax, az), (bx, bz)) in enumerate(zip(edge["pts"], edge["pts"][1:])):
            dx, dz = bx - ax, bz - az
            length_sq = dx * dx + dz * dz
            if length_sq < 1e-8:
                continue
            f = max(0., min(1., ((kerb_x - ax) * dx + (kerb_z - az) * dz) / length_sq))
            rx, rz = ax + f * dx, az + f * dz
            kx, kz = rx - kerb_x, rz - kerb_z
            if math.hypot(kx, kz) > 12 or (rx - x) * nx + (rz - z) * nz < 1.8:
                continue
            station = edge["cum"][j] + f * math.sqrt(length_sq)
            width = half_width(edge, station)
            # The stop record's kerb coordinate lies 1.2 m inside the tagged carriageway.
            score = abs(math.hypot(kx, kz) - max(0., width - 1.2)) + .2 * math.hypot(kx, kz)
            heading = abs((dx * tx + dz * tz) / math.sqrt(length_sq))
            score += (1 - heading) * 3.2
            if best is None or score < best[0]:
                best = (score, edge, station)
    if best is None or best[0] > 4:
        return tx, tz
    _, edge, station = best
    ax, az, _, _ = world.edge_point(edge, station - 3.5)
    bx, bz, _, _ = world.edge_point(edge, station + 3.5)
    dx, dz = bx - ax, bz - az
    length = math.hypot(dx, dz)
    if length < .1:
        return tx, tz
    sign = 1 if dx * tx + dz * tz >= 0 else -1
    return sign * dx / length, sign * dz / length


def align_shelters(world, outside_buildings, pgrid_moves=None):
    """Update shelter vertices, collision posts, queue direction and the matching advert mount."""
    result, replacements, completed = [], {}, {}
    shifts = [(along, across) for along in (0., -.75, .75, -1.5, 1.5, -2.5, 2.5, -4., 4.)
              for across in (0., -.35, -.75, -1.15, -1.5, -2.25, -3., -4., .35, .7)]
    shifts.sort(key=lambda p: p[0] ** 2 + p[1] ** 2 + (p[1] > 0) * .3)
    for entry in getattr(world, "bus_stops", ()):
        x, z, tx, tz, kx, kz, name = entry
        if entry[:6] in completed:
            result.append((*completed[entry[:6]][:4], kx, kz, name, *completed[entry[:6]][4:]))
            continue
        length = math.hypot(tx, tz)
        if length < .001:
            continue
        tx, tz = tx / length, tz / length
        side = 1 if (kz - z) * tx - (kx - x) * tz >= 0 else -1
        nx, nz = -side * tz, side * tx
        baked = _shelter_span(world, x, z, nz, -nx, nx, nz)
        if baked is None:
            floor = world.th(x - nx * (1.6 / 7), z - nz * (1.6 / 7))
        else:
            offset, span, mesh, x, z, floor = baked
            ux, uz = _street_tangent(world, x, z, tx, tz, nx, nz, kx, kz)
            vx, vz = -side * uz, side * ux
            # At corners, keep the heading and look along the sidewalk for a clear footprint.
            for along_shift, across_shift in shifts if abs(tx * uz - tz * ux) > .00035 else ():
                px, pz = x + ux * along_shift + vx * across_shift, z + uz * along_shift + vz * across_shift
                footprint = [(px + ux * along + vx * depth, pz + uz * along + vz * depth)
                             for along in (-2.4, -1.2, 0., 1.2, 2.4) for depth in (-1.0, 0., 1.0)]
                if any(not outside_buildings(a, b) or world.surface(a, b) in (1, 2) or world._asphalt(a, b)
                       or world.on_zebra(a, b) or world.crossings.core(a, b) for a, b in footprint):
                    continue
                dx, dz = mesh[:, 0] - x, mesh[:, 2] - z
                along, depth = dx * tx + dz * tz, dx * nx + dz * nz
                shift_y = world.th(px - vx * (1.6 / 7), pz - vz * (1.6 / 7)) - world.th(x - nx * (1.6 / 7), z - nz * (1.6 / 7))
                rotated = mesh.copy()
                rotated[:, 0], rotated[:, 2] = px + ux * along + vx * depth, pz + uz * along + vz * depth
                rotated[:, 1] += shift_y
                replacements.setdefault(offset, []).append((span, rotated))
                for s in (-2.3, 2.3):
                    ox, oz = x + s * tx, z + s * tz
                    for point in world.points_near(ox, oz, .1):
                        if point[2] == .25 and math.hypot(point[0] - ox, point[1] - oz) < .02:
                            world.pgrid[(math.floor(point[0] / world.cg), math.floor(point[1] / world.cg))].remove(point)
                            qx, qz = px + s * ux, pz + s * uz
                            cell = (math.floor(qx / world.cg), math.floor(qz / world.cg))
                            moved = (qx, qz, .25, point[3] + shift_y, point[4] + shift_y)
                            world.pgrid.setdefault(cell, []).append(moved)
                            if pgrid_moves is not None:
                                pgrid_moves.append((point, moved))
                            break
                x, z, tx, tz, nx, nz, floor = px, pz, ux, uz, vx, vz, floor + shift_y
                break
        completed[entry[:6]] = (x, z, tx, tz, nx, nz, floor)
        result.append((x, z, tx, tz, kx, kz, name, nx, nz, floor))
    world.bus_stops = [row[:7] for row in result]
    return result, replacements
