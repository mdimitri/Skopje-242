"""Vodno-inspired closed course. All heights in the driving lanes come from hill.py."""
import math
import random

import numpy as np
import treegen

from .hill import rise, rough


def bank(x, z):
    d = max(0., abs(z)-7)
    return rise(x)-.10+d*(.36+.13*math.cos(.087*x+z*.09))+.55*math.sin(.22*x+z)*min(1., d)


def surface(verge=False):
    # Shared edges between cells, with denser sampling across the tyre tracks.
    if verge:
        xs = range(-70, 352, 2)
        zs = [-84, -55, *range(-40, -5, 2), -5.4, -5, 5, 5.4, *range(6, 41, 2), 55, 84]
    else:
        xs = np.arange(-70., 350.25, .25)
        zs = [-5.4, *np.linspace(-5.4, 5.4, 37), 5.4]
    vertices = []
    for x in xs:
        for i, z in enumerate(zs):
            bump = 0 if verge else rough(float(x), float(z))
            y = bank(x, z) if verge else rise(x)+bump
            if verge and abs(z)==5:
                y -= .24
            if not verge and i in (0, len(zs)-1):
                y -= .30
            vertices.append((x, y, z, -4 if verge else -1, bump))
    row = len(zs)
    index = np.arange(len(vertices)).reshape(-1, row)[:-1, :-1]
    triangles = index.reshape(-1, 1)+[0, 1, row, row, 1, row+1]
    mesh = np.array(vertices, np.float32)[triangles.ravel()]
    color = (92, 102, 55, 255) if verge else (83, 82, 82, 255)
    return mesh[:, :3], mesh[:, 3:], np.broadcast_to(color, (len(mesh), 4))


def forest():
    rng = random.Random(242)
    near, far = [], []
    for side in (-1, 1):
        for row in range(6):
            for i in range(-60, 338, 5):
                x = i+rng.uniform(-2.5, 2.5)
                z = side*(16+row*6+rng.uniform(-1.5, 1.5))
                trees = near if row<2 else far
                trees.append((x, z, 5., 0, bank(x, z)-.48))
            for i in range(-60, 338, 8):
                x = i+rng.uniform(-2, 2)
                z = side*rng.uniform(7.5, 15)
                near.append((x, z, rng.uniform(.72, 1.5), treegen.BUSH_KIND, bank(x, z)-.18))
    for x in (-62, -56, 324, 330):
        for z in range(-15, 16, 5):
            near.append((x, z, 5., 0, bank(x, z)-.48))
    trunks, leaves = treegen.place(near, 2)
    _, distant = treegen.place(far, 1)
    return trunks, tuple(np.concatenate(pair) for pair in zip(leaves, distant))
