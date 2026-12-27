"""The three Vardar galleons of Centar, afloat in the game's river channel.

    python tools/centar_ships.py [--world data/cache/world]
"""
import math

import centar_river as river
from square_kit import MeshBuilder, write_ultra_asset

GOLD = (212, 176, 74)
WOOD_DARK = (74, 44, 26)
WOOD_CHEST = (96, 56, 32)
WOOD_ESPR = (58, 34, 20)
WOOD_MID = (114, 72, 42)
WOOD_DECK = (146, 102, 62)
SAIL_CREAM = (232, 224, 206)
CONCRETE = (148, 146, 140)
GLASS_WARM = (252, 218, 142)
IRON = (34, 38, 42)
FLAG_RED = (206, 36, 36)
FLAG_GOLD = (242, 198, 44)


def build_galleon(folder_name, address, cx, cz, yaw, hull_col=WOOD_DARK, trim_col=GOLD, awn_col=SAIL_CREAM):
    yw = river.W.th(cx, cz) - 0.25  # Exact Vardar river waterline!
    mb = MeshBuilder()
    ca, sa = math.cos(yaw), math.sin(yaw)

    def P(f, h, s=0.0):
        return (ca * f - sa * s, yw + h, sa * f + ca * s)

    for fu in (-11.0, -3.5, 4.0, 11.0):
        mb.box(*P(fu, -3.5, 0.0), 2.2, 4.1, 5.2, CONCRETE, yaw=yaw)

    n_st = 24
    sec_v = [(0.3, 0.45), (1.4, 0.88), (2.8, 1.00), (4.2, 0.94), (5.4, 0.86)]

    def hull_beam_and_sheer(t):
        if t > 0.72:
            u = (1.0 - t) / 0.28
            beam = 4.55 * (max(0.02, u) ** 0.72)
        elif t < -0.58:
            u = (t + 1.0) / 0.42
            beam = 3.55 + 1.00 * (u ** 0.7)
        else:
            beam = 4.55 * (1.0 - 0.08 * (t * t))
        sheer = 2.6 * max(0.0, (-t - 0.25) / 0.75) ** 1.4 + 1.15 * max(0.0, (t - 0.35) / 0.65) ** 1.5
        return beam, sheer

    stations = [(t * 17.0, *hull_beam_and_sheer(t)) for t in (-1.0 + 2.0 * (i / n_st) for i in range(n_st + 1))]
    for i in range(n_st):
        f0, bm0, sh0 = stations[i]
        f1, bm1, sh1 = stations[i + 1]
        for j in range(len(sec_v) - 1):
            y0a, bs0a = sec_v[j]
            y0b, bs0b = sec_v[j + 1]
            col_st = hull_col if (j % 2 == 0) else (max(0, hull_col[0] - 12), max(0, hull_col[1] - 8), max(0, hull_col[2] - 6))
            for side in (-1, 1):
                p00 = P(f0, y0a + sh0 * (j / 4.0), side * bm0 * bs0a)
                p10 = P(f1, y0a + sh1 * (j / 4.0), side * bm1 * bs0a)
                p11 = P(f1, y0b + sh1 * ((j + 1) / 4.0), side * bm1 * bs0b)
                p01 = P(f0, y0b + sh0 * ((j + 1) / 4.0), side * bm0 * bs0b)
                if side > 0:
                    mb.quad(p00, p10, p11, p01, col_st)
                else:
                    mb.quad(p10, p00, p01, p11, col_st)
        for side in (-1, 1):
            for jy in (2.8, 4.2, 5.4):
                frac = (jy - 0.3) / 5.1
                mb.tube(P(f0, jy + sh0 * frac, side * (bm0 * 0.96 + 0.08)),
                        P(f1, jy + sh1 * frac, side * (bm1 * 0.96 + 0.08)), 0.09, 0.09, trim_col, n=5, mat=1)
        if 3 <= i <= n_st - 4 and i % 2 == 0:
            fm, bmm, shm = 0.5 * (f0 + f1), 0.5 * (bm0 + bm1), 0.5 * (sh0 + sh1)
            for side in (-1, 1):
                mb.box(*P(fm, 3.0 + shm * 0.5, side * (bmm * 0.98 + 0.06)), 1.05, 0.92, 0.14, GLASS_WARM, yaw=yaw, mat=2, light=i)

    f_st, bm_st, _ = stations[0]
    mb.box(*P(f_st + 0.3, 0.4, 0.0), 0.75, 7.6, bm_st * 1.95, hull_col, yaw=yaw)
    for r_idx, (row_y, w_row) in enumerate(((3.1, 5.8), (4.7, 6.2), (6.3, 6.5))):
        mb.box(*P(f_st - 0.05, row_y - 0.16, 0.0), 0.26, 0.18, w_row + 0.6, trim_col, yaw=yaw, mat=1)
        for k in range(5):
            s = -w_row * 0.42 + k * (w_row * 0.84 / 4.0)
            mb.box(*P(f_st - 0.08, row_y, s), 0.18, 1.18, 0.94, GLASS_WARM, yaw=yaw, mat=2, light=30 + r_idx * 5 + k)
            mb.box(*P(f_st - 0.12, row_y + 1.18, s), 0.24, 0.14, 1.10, trim_col, yaw=yaw, mat=1)
    mb.box(*P(f_st, 7.9, 0.0), 0.45, 0.55, 6.8, trim_col, yaw=yaw, mat=1)
    for s in (-2.4, 0.0, 2.4):
        sx_, _, sz_ = P(f_st + 0.1, 0.0, s)
        mb.lathe(sx_, sz_, [(0.26, yw + 8.4), (0.38, yw + 8.9), (0.20, yw + 9.35)], GLASS_WARM, n=10, mat=2, light=48)
        mb.lathe(sx_, sz_, [(0.28, yw + 9.35), (0.04, yw + 9.75)], trim_col, n=10, mat=1)

    mb.box(*P(1.2, 5.15, 0.0), 23.0, 0.22, 8.0, WOOD_DECK, yaw=yaw)
    mb.box(*P(-11.5, 7.55, 0.0), 9.2, 0.24, 7.0, WOOD_DECK, yaw=yaw)
    mb.box(*P(2.0, 7.6, 0.0), 14.0, 0.18, 6.4, awn_col, yaw=yaw)
    for fu in (-4.5, 2.0, 8.5):
        for s in (-3.0, 3.0):
            mb.tube(P(fu, 5.3, s), P(fu, 7.6, s), 0.09, 0.09, WOOD_MID, n=6)
    for k in range(4):
        fu = -3.8 + k * 3.8
        for s in (-1.9, 1.9):
            tx_, _, tz_ = P(fu, 0.0, s)
            mb.lathe(tx_, tz_, [(0.72, yw + 6.15), (0.72, yw + 6.23)], WOOD_MID, n=10)
            mb.tube(P(fu, 5.35, s), P(fu, 6.15, s), 0.07, 0.07, IRON, n=6, mat=1)

    mb.tube(P(15.8, 5.8, 0.0), P(24.2, 8.8, 0.0), 0.28, 0.12, WOOD_MID, n=10)
    mb.ellipsoid(P(17.2, 5.2, 0.0), (ca, 0.22, sa), 0.85, 0.45, 0.38, trim_col, st=6, sl=10, mat=1)

    masts = [(8.5, 19.5, 7.8), (-0.5, 23.2, 9.4), (-10.5, 17.6, 6.6)]
    for mf, mh, yw_m in masts:
        mb.tube(P(mf, 5.2, 0.0), P(mf, 5.2 + mh, 0.0), 0.35, 0.14, WOOD_MID, n=12)
        mx_, _, mz_ = P(mf, 0.0, 0.0)
        mb.lathe(mx_, mz_, [(1.08, yw + 5.2 + mh * 0.56), (1.22, yw + 5.2 + mh * 0.60), (1.08, yw + 5.2 + mh * 0.64)], WOOD_DARK, n=12)
        for frac, yscale in ((0.42, 1.0), (0.68, 0.78), (0.88, 0.54)):
            yy = 5.2 + mh * frac
            hw_y = yw_m * yscale * 0.5
            mb.tube(P(mf, yy, -hw_y), P(mf, yy, hw_y), 0.13, 0.13, WOOD_DARK, n=8)
            mb.tube(P(mf + 0.16, yy - 0.22, -hw_y * 0.90), P(mf + 0.16, yy - 0.22, hw_y * 0.90), 0.28, 0.28, SAIL_CREAM, n=8)
        for side in (-1, 1):
            for rf in (-1.2, 0.0, 1.2):
                mb.tube(P(mf + rf, 5.3, side * 4.1), P(mf, 5.2 + mh * 0.62, side * 0.35), 0.035, 0.025, IRON, n=5)
    mb.quad(P(-0.5, 26.0, 0.0), P(-3.7, 26.1, 0.2), P(-3.7, 28.1, 0.2), P(-0.5, 28.0, 0.0), FLAG_RED, double_sided=True)
    mb.sphere(P(-2.1, 27.05, 0.1), 0.32, FLAG_GOLD, st=5, sl=8)
    mb.box(*P(0.0, 3.8, -6.8), 2.8, 0.24, 6.5, WOOD_DECK, yaw=yaw)

    mb.tube(P(16.95, 0.2, 0.0), P(17.05, 6.7, 0.0), 0.34, 0.3, hull_col, n=8)       # stem closing the bow
    solids = [[round(cx + P(f, 0)[0], 2), round(cz + P(f, 0)[2], 2), r, yw - 3.0, yw + 6.0]
              for f, r in [(-15.5, 3.6), (-12, 4.2), (-8, 4.5), (-4, 4.5), (0, 4.5), (4, 4.5), (8, 4.4), (11.5, 3.8), (14.5, 2.4), (16.3, 1.0)]]

    ring = [(cx + P(-18, 0, -6)[0], cz + P(-18, 0, -6)[2]),
            (cx + P(22, 0, -6)[0], cz + P(22, 0, -6)[2]),
            (cx + P(22, 0, 6)[0], cz + P(22, 0, 6)[2]),
            (cx + P(-18, 0, 6)[0], cz + P(-18, 0, 6)[2])]
    return write_ultra_asset(
        mb, folder_name, cx, cz, ring,
        address=address, status="centar_ships",
        freestanding=True, elevation_mode="absolute", skirt=False, extra={"solids": solids},
        night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.80, 0.44),
    )


def ships():
    build_galleon("osm_square_galleon_royal", "Royal Macedonia Vardar Galleon", 452.0, 92.0, 0.65, hull_col=WOOD_DARK, trim_col=GOLD)
    build_galleon("osm_square_galleon_senigallia", "Hotel & Restaurant Senigallia Galleon", 552.0, 148.0, 0.46, hull_col=WOOD_CHEST, trim_col=GOLD)
    build_galleon("osm_square_galleon_srekja", "Srekja Vardar Galleon", 362.0, -12.0, 0.84, hull_col=WOOD_ESPR, trim_col=(216, 152, 58))


if __name__ == "__main__":
    river.BUILD = {"ships": ships}
    river.main()
