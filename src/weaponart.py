"""Weapon profiles for HUD icons and lofted meshes for the wheel, pickups and hands.
Each box is (x, y, w, h, colour): x along the barrel (grip at 0), y up from the grip line."""
STEEL, DARK, WOOD, OLIVE, GRIP = (92, 94, 100), (38, 40, 46), (140, 92, 48), (84, 98, 52), (28, 28, 32)
RED = (176, 34, 30)                  # bolt-cutter handles

BOXES = {
    "pistol": [(-0.02, 0.0, 0.26, 0.06, STEEL), (-0.02, 0.06, 0.26, 0.015, DARK), (-0.02, -0.12, 0.06, 0.12, GRIP), (0.0, -0.02, 0.07, 0.02, DARK)],
    "uzi": [(-0.04, -0.02, 0.32, 0.09, DARK), (0.28, 0.0, 0.1, 0.03, STEEL), (-0.02, -0.18, 0.045, 0.16, STEEL), (-0.08, -0.12, 0.05, 0.1, GRIP),
            (-0.16, 0.0, 0.12, 0.03, STEEL)],
    "shotgun": [(0.0, 0.0, 0.8, 0.04, STEEL), (0.0, -0.045, 0.8, 0.03, DARK), (0.22, -0.07, 0.2, 0.045, WOOD), (-0.4, -0.06, 0.4, 0.1, WOOD),
                (-0.1, -0.05, 0.1, 0.07, DARK)],
    "kalash": [(0.0, 0.0, 0.5, 0.06, DARK), (0.5, 0.01, 0.35, 0.025, STEEL), (-0.38, -0.03, 0.38, 0.09, WOOD), (0.12, -0.2, 0.05, 0.2, STEEL),
               (0.17, -0.2, 0.06, 0.04, STEEL), (-0.02, -0.1, 0.05, 0.1, GRIP), (0.1, 0.06, 0.4, 0.02, WOOD)],
    "bat": [(-0.1, 0.0, 0.2, 0.045, GRIP), (0.1, -0.01, 0.8, 0.075, WOOD)],
    "knuckles": [(-0.02, 0.0, 0.1, 0.05, STEEL), (-0.02, -0.05, 0.1, 0.015, STEEL), (0.0, 0.05, 0.015, 0.015, DARK), (0.03, 0.05, 0.015, 0.015, DARK),
                 (0.06, 0.05, 0.015, 0.015, DARK)],
    "chain": [(-0.1, 0.0, 0.2, 0.045, GRIP)] + [(0.1 + 0.09 * i, -0.012 * (i % 2), 0.075, 0.03, STEEL) for i in range(9)],
    "zolja": [(-0.45, -0.05, 1.1, 0.13, OLIVE), (-0.55, -0.07, 0.12, 0.17, DARK), (0.65, -0.07, 0.1, 0.17, DARK), (-0.1, -0.12, 0.05, 0.08, GRIP),
              (0.35, -0.12, 0.05, 0.08, GRIP)],
    "machete": [(-0.1, 0.0, 0.16, 0.04, GRIP), (0.06, -0.015, 0.5, 0.09, STEEL), (0.5, 0.02, 0.12, 0.06, STEEL)],
    "revolver": [(-0.02, 0.0, 0.34, 0.06, STEEL), (-0.02, 0.06, 0.34, 0.015, DARK), (-0.02, -0.12, 0.06, 0.12, WOOD), (0.0, -0.03, 0.1, 0.07, DARK)],
    "smg": [(-0.02, -0.01, 0.2, 0.07, DARK), (0.18, 0.0, 0.14, 0.03, STEEL), (0.0, -0.17, 0.045, 0.16, DARK), (-0.12, 0.0, 0.1, 0.03, STEEL)],
    "cutters": [(-0.2, 0.012, 0.24, 0.035, RED), (-0.2, -0.047, 0.24, 0.035, RED), (0.04, -0.03, 0.06, 0.06, STEEL),
                (0.1, 0.0, 0.14, 0.03, STEEL), (0.1, -0.035, 0.14, 0.03, STEEL), (0.06, -0.012, 0.03, 0.024, DARK)],
}
DEPTH = {"machete": 0.03, "revolver": 0.05, "smg": 0.06, "pistol": 0.05, "uzi": 0.07, "shotgun": 0.06, "kalash": 0.07, "bat": 0.07, "knuckles": 0.09, "chain": 0.04, "zolja": 0.13, "cutters": 0.04}


def mesh(kind):
    """Loft sections (x, centre height, height, depth) along the hand's +X axis."""
    import math
    import numpy as np

    vertices, colours = [], []
    chrome = (182, 191, 196)
    brass = (207, 151, 65)

    def loft(col, sections, round_bar=False):
        profile = [(math.cos(i * math.pi / 6), math.sin(i * math.pi / 6)) for i in range(12)] if round_bar else [
            (1, .65), (.7, 1), (-.7, 1), (-1, .65), (-1, -.65), (-.7, -1), (.7, -1), (1, -.65)]
        rings = [[(x, y + a*h/2, b*d/2) for a, b in profile] for x, y, h, d in sections]
        for i in range(len(profile)):
            for a, b in zip(rings, rings[1:]):
                vertices.extend((a[i-1], a[i], b[i], a[i-1], b[i], b[i-1]))
            vertices.extend(((*sections[0][:2], 0), rings[0][i], rings[0][i-1]))
            vertices.extend(((*sections[-1][:2], 0), rings[-1][i-1], rings[-1][i]))
        colours.extend([col] * (len(vertices) - len(colours)))

    def bar(x, y, w, h, d, col, rounded=False):
        loft(col, [(x, y, h, d), (x+w, y, h, d)], rounded)

    if kind == "bat":
        loft(WOOD, [(-.12,.02,.055,.055), (-.095,.02,.035,.035), (.16,.02,.035,.035),
                    (.58,.02,.08,.08), (.87,.02,.08,.08), (.9,.02,.055,.055)], True)
        for i in range(11):
            bar(-.094+i*.021, .02, .02, .043, .043, GRIP, True)
        bar(.68, .02, .035, .082, .082, RED, True)
    elif kind == "machete":
        bar(-.1, .02, .16, .046, .04, GRIP)
        bar(.05, .02, .022, .095, .045, brass)
        loft(chrome, [(.07,.02,.055,.014), (.46,.018,.104,.014), (.55,.038,.074,.012), (.63,.078,.004,.003)])
        loft(STEEL, [(.07,.028,.044,.017), (.46,.03,.085,.017), (.55,.048,.057,.015), (.61,.075,.005,.006)])
    elif kind in ("chain", "knuckles"):
        chain = kind == "chain"
        r = .021 if chain else .014
        if chain:
            bar(-.1, .015, .21, .044, .044, GRIP, True)
        else:
            bar(-.023, -.026, .126, .022, .026, brass)
        for i in range(9 if chain else 4):
            start = len(vertices)
            x = .14+i*.089 if chain else -.008+i*.032
            w = .051 if chain else .016
            for sign in (-1, 1):
                y = .012 + sign*r
                loft(chrome if chain else brass, [(x-w,.012,.012,.014), (x-w*.65,y,.012,.014),
                                                   (x+w*.65,y,.012,.014), (x+w,.012,.012,.014)])
            if chain and i % 2:
                for j in range(start, len(vertices)):
                    px, py, pz = vertices[j]
                    vertices[j] = px, .012+pz, py-.012
    elif kind == "cutters":
        for s in (-1, 1):
            loft(RED, [(-.21,s*.063,.038,.036), (-.09,s*.047,.036,.036), (.075,0,.022,.023)])
            loft(chrome, [(.05,0,.033,.026), (.13,s*.026,.042,.032), (.24,s*.013,.014,.017)])
        bar(.05, 0, .046, .048, .046, DARK)
        bar(.064, 0, .018, .018, .05, brass)
    else:
        for x, y, w, h, col in BOXES[kind]:
            tube = w > .09 and (kind == "zolja" or col == STEEL and h <= .04)
            d = min(DEPTH[kind], h if tube else .043 if h > w else .065)
            if col == WOOD and x < -.2:
                loft(WOOD, [(x,-.035,.13,.055), (x+.11,-.016,.107,.052), (-.09,.008,.055,.038), (0,.018,.08,.047)])
                bar(x-.012, -.035, .018, .133, .057, GRIP)
            else:
                bar(x, y+h/2, w, h, d, col, tube)
        if kind == "zolja":
            for x in (-.41, -.18, .28, .58):
                bar(x, .015, .032, .145, .145, STEEL, True)
            bar(.32, .112, .03, .082, .025, DARK)
        else:
            end = max(x+w for x, y, w, h, col in BOXES[kind])
            top = max(y+h for x, y, w, h, col in BOXES[kind])
            bar(-.012, top+.009, .026, .02, .028, DARK)
            bar(end-.04, top/2, .015, top+.036, .015, DARK)
            bar(end-.027, .025, .04, .042, .042, DARK, True)
            bar(end+.013, .025, .002, .029, .029, GRIP, True)
            bar(.02, -.046, .082, .009, .02, STEEL)
            bar(.094, -.022, .008, .048, .02, STEEL)
            if kind == "revolver":
                bar(.005, .031, .092, .089, .081, STEEL, True)
                bar(.093, .031, .01, .09, .082, chrome, True)
            for i in range(5):
                bar(.01+i*.015, top-.018, .006, .029, .069, STEEL if kind in ("uzi", "smg") else DARK)
            if kind in ("shotgun", "kalash"):
                for i in range(8):
                    bar(.23+.024*i, -.048 if kind == "shotgun" else .053, .012, .051, .071, WOOD)

    pos = np.asarray(vertices, np.float32)
    a, b, c = pos.reshape(-1, 3, 3).transpose(1, 0, 2)
    normals = np.cross(b-a, c-a)
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    light = .86 + normals @ (-.21, .4, .18)
    rgba = np.full((len(pos), 4), 255, np.uint8)
    rgba[:, :3] = np.clip(np.asarray(colours) * light.repeat(3)[:, None], 0, 255)
    return pos, rgba


def swing_az(u):
    """Body-local azimuth (rad, 0 = straight ahead, + = the batter's right/back) of a two-handed swung weapon at progress u 0..1:
    wound up behind the right shoulder, whipped across the front, followed through to the left. Shared by the hit test and the pose."""
    e = u * u * (3 - 2 * u)
    return 2.3 - 3.9 * e


def swing_grip(psi):
    """Body-local (x forward, y up, z side) point where the hands hold a weapon swung at azimuth psi."""
    import math
    return 0.42 * math.cos(0.8 * psi), 1.18, 0.42 * math.sin(0.8 * psi)
