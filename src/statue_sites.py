"""Aim points in world x, height, z. Use only collision posts and Ultra sets actually installed."""
import math


def sites(world):
    # tools/statues.py nudges each pedestal up to 14 metres or omits it.
    spots = {"philip": (372, 205), "teresa": (262, 372), "goce": (318, 208), "dame": (330, 228),
             "pitu": (250, 222), "jane": (232, 198), "todor": (342, 250), "karev": (214, 172),
             "gjorce": (205, 132), "gladiator": (402, 98)}
    points = {}
    for p in getattr(world, "posts", ()):
        if len(p) < 5 or not 180 < p[0] < 420 or not 70 < p[1] < 390:
            continue
        x, z, r, lo, hi = p[:5]
        if r == 3.3 and abs(x-287.3) < .1 and abs(z-151.6) < .1:
            points["alex"] = (x, lo+20, z)
        if r == 1.1:
            key = min(spots, key=lambda k: math.dist((x, z), spots[k]))
            height = {"philip": 10.3, "teresa": 5.1, "gladiator": 8.7}.get(key, 8.)
            if abs(hi-lo-height) < .05 and math.dist((x, z), spots[key]) <= 14.01:
                points[key] = (x, hi-(1. if key == "teresa" else 1.4), z)

    # tools/centar_monuments.py. The last coordinate of a solid is its absolute top.
    sets = getattr(world, "statue_sets", {})

    def above(key, post, offset):
        points[key] = (post[0], post[4]+offset, post[1])

    def ring(prefix, n, x, z, radius, start, y):
        for i in range(n):
            a = start + math.tau*i/n
            points[prefix+str(i)] = (x+radius*math.cos(a), y, z+radius*math.sin(a))

    entrance = sets.get("aek", ())
    if len(entrance) == 2:
        above("aek0", entrance[0], -.9)
        above("aek1", entrance[1], -.9)
    north = sets.get("statues_north", ())
    if len(north) == 9:
        above("goce", north[1], -.35)
        above("dame", north[4], -.35)
        above("justinian", north[7], .15)
        x, z, _, _, h = north[8]
        c, s = math.cos(-.75), math.sin(-.75)
        for i, (f, v) in enumerate(((.55, .5), (-.55, .55), (2.1, .1), (1.2, 1.9), (.9, -1.8), (-1.7, -1.2))):
            points[f"boat{i}"] = (x+c*f-s*v, h-(.25 if i < 2 else 1.2), z+s*f+c*v)
    south = sets.get("statues_south", ())
    if len(south) == 3:
        above("samuil", south[0], -1.)
        above("cento", south[1], -1.)
        above("cupovski", south[2], -.9)
    park = sets.get("zena_borec_park", ())
    if len(park) == 15:
        above("hero", park[-1], .6)
    plaza = sets.get("philip_ii_plaza", ())
    if len(plaza) == 102:
        x, z, _, _, h = plaza[0]
        ring("mother", 4, x-6.45, z, 2.7, .4, h+2.35)
        x, z, _, _, h = plaza[53]
        points["philip"] = (x-5.65, h+16.7, z)
        ring("guard", 4, x-5.65, z, 1.65, math.pi/4, h+6.)
        above("cyril", plaza[-2], -.55)
        above("methodius", plaza[-1], -.55)
    basin = sets.get("warrior_fountain", ())
    if len(basin) == 124:
        h = basin[-1][4]
        points["alex"] = (286.65, h+17., 152.3)
        ring("soldier", 8, 286.65, 152.3, 3.3, -.72+math.pi/8, h-.75)

    # centar_river.white_bridge alternates figures and lamps on each parapet.
    for prefix, samples, intervals in (("art", 151, 25), ("eye", 167, 28)):
        bridge = sets.get(prefix+"_bridge", ())
        if len(bridge) < 18+2*samples:
            continue
        i = 0
        for side in range(2):
            for j in range(0, intervals+1, 2):
                k = 18 + side*samples + round(j*(samples-1)/intervals)
                above(f"{prefix}{i}", bridge[k], 1.55)
                i += 1
    return points
