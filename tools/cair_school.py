"""Čair, Idnina and Shaban Trstena. Exterior fallback, awaiting verified street elevations.

Dron2026 tile 1_-3 shows the red sports roof and four weathered school wings.
TV21 reported classes relocated pending replacement. Portalb reported the
sports hall out of service. Neutral modular walls, heights and sealed doors
are proxies. Keep the terrain, clipped entrance courts and school path open.
"""

from pathlib import Path
import numpy as np
import shapely as sh
from cair_public import (
    city,
    source_rings,
    Frame,
    Model,
    pitched,
    Wall,
    ultrabld,
    clear_paving,
    paving_asset,
    write_ultra_asset,
    IVORY,
    WHITE,
    STEEL,
    STONE,
    GLASS,
)

SITES = {175912091: ("Trstena", "Шабан Трстена"), 175912110: ("Idnina", "Иднина")}


def block(m, q, gym):
    # The long sides face the yards. Use the plain block system's modular
    # windows with no tenant or decoration claims where only aerials exist.
    y = m.front.y
    h = 8.4 if gym else 3.84
    ring = sh.orient_polygons(sh.Polygon(q)).simplify(0.075)
    outline = list(ring.exterior.coords)
    for a, b in zip(outline, outline[1:]):
        dx, dz = np.subtract(b, a)
        w = Wall(m, a, b, (a[0] + dz, a[1] - dx))
        main = (gym and dz < -39 and a[0] < 1440) or (not gym and a[1] < -2632 and abs(a[0] - 1492) < 1)
        c = w.L / 2
        if main:
            cells = [(c, y, 3.2, 2.54, False)]
        elif (gym and abs(dz) > 39) or (not gym and abs(dx) > 11):
            n = max(1, round(w.L / (5 if gym else 3.2)))
            span = w.L / n
            cells = [((k + 0.5) * span, y + (5.32 if gym else 1.03), span * 0.72, 1.94, False) for k in range(n)]
        else:
            cells = []
        w.wall(y - 3, y + h, cells, IVORY, depth=0.19)
        for lo, hi in [(0, c - 1.6), (c + 1.6, w.L)] if main else [(0, w.L)]:
            w.bar(lo, hi, y - 0.82, y + 0.38, 0, 0.03, STONE)
        for hole in cells:
            x, v, width, hh, _ = hole
            w.window(hole, 0.19, cols=4 if gym else 2, rows=(0.72,), frame=WHITE, glass=GLASS, lit=False)
            w.bar(x - width / 2 - 0.035, x + width / 2 + 0.035, v - 0.05, v, -0.19, 0.084, STEEL)
        w.bar(-0.04, w.L + 0.04, y + h - 0.14, y + h, 0, 0.095, STEEL)
    # Continuous sheet below the four ridges and short cross-links.
    for tri in sh.get_parts(sh.constrained_delaunay_triangles(ring)):
        m.face([(x, y + h - 0.02, z) for x, z in list(tri.exterior.coords)[:3]], STEEL, (0, 1, 0))
    if gym:
        pitched(m, -0.17, m.f.S + 0.17, -0.16, m.f.T + 0.16, h, 1.46, (190, 56, 75))
    else:
        for x0, x1, z0, z1, tone in [
            (-0.12, 31.72, 7.23, 22.26, (167, 166, 155)),
            (63.32, 116.65, -0.13, 15.14, (120, 116, 112)),
            (61.8, 118.88, 24.38, 42.68, (129, 124, 121)),
            (62.46, 119, 50.96, 70.08, (141, 138, 130)),
            (31.46, 63.57, 7.32, 17.22, (162, 160, 151)),
        ]:
            pitched(m, x0, x1, z0, z1, h, 0.79, tone, along=False)
        m.cube(35.36, 44.08, h - 0.025, h + 0.21, 1.64, 7.86, (193, 188, 177))


def generate(out=Path("assets/buildings")):
    W = city()
    raw = source_rings(SITES)
    matches = ultrabld._matches(W, [(i, dict(ring=q)) for i, q in raw.items()])
    for i, _, idx, dx, dz, _ in matches:
        assert dx == dz == 0
        gym = i == 175912091
        a = raw[i]
        f = Frame(a[0], a[-1], a[-2]) if gym else Frame((1456.4, -2634.83), (1575.2, -2634.83), (1575.2, -2564.9))
        q = list(W.buildings[idx]["ring"])
        base = float(W.th_v(*np.array(q).T).mean())
        entry = (1435.32, -2589.16) if gym else (1496.12, -2632.82)
        level = W.th(*entry) + 0.1
        m = Model(q, f, level - base)
        block(m, a, gym)
        name, address = SITES[i]
        label = dict(address=address, district="Чаир", status="Cair")
        if gym:
            area = sh.box(1416.4, -2596, 1436, -2582)
        else:
            area = (
                sh.box(1487.6, -2652, 1506.3, -2627)
                | sh.box(1493.8, -2662, 1499, -2651)
                | sh.box(1509.9, -2618, 1512.22, -2569)
                | sh.box(1483, -2574, 1511, -2564)
                | sh.box(1511, -2577, 1519, -2574)
            )
        area = clear_paving(W, area - sh.Polygon(q))
        print(i, idx, entry, level, round(area.area, 2), flush=True)
        paving_asset(area, out, "osm_square_cair_" + name.lower() + "_walk", (m.cx, m.cz), label, (172, 168, 160))
        write_ultra_asset(
            m,
            f"osm_{i}_Cair{name}",
            m.cx,
            m.cz,
            q,
            **label,
            out_root=out,
            freestanding=False,
            extra=dict(
                noStairs=True, noSkirt=True, uncertainty="Facade layout inferred. Dron2026 roof and site only."
            ),
            elevation_mode="terrain_mean",
        )


if __name__ == "__main__":
    generate()
