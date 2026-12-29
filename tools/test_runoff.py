"""Rainwater: it runs downhill and to the sides, pools spill and drain, roofs shed at their eaves and downpipes."""
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import runoff


def world(meshes, slope):
    """A chunk whose ground falls towards +z."""
    return SimpleNamespace(chunk=120., chunks={(0, 0): {"m": {m: (m, 0) for m in meshes}}},
                           mesh_arrays=lambda m, n: (meshes[m], None, np.tile(np.uint8((57, 61, 66, 255)), (len(meshes[m]), 1))),
                           th_v=lambda x, z: np.float32(-slope * np.asarray(z)), ground_y=lambda x, z: -slope * z)


def quad(a, b, c, d):
    return [a, b, c, a, c, d]


def street(slope):
    """8 m wide, along z."""
    y = -slope * 120
    w = world({3: np.float32(quad((56, 0, 0), (56, y, 120), (64, y, 120), (64, 0, 0)))}, slope)
    runoff.roadwear._faces.clear()
    f = runoff.field(w, (0, 0), None)
    n = runoff.CELLS
    d, vx, vz = np.full((n, n), runoff.DRY), np.zeros((n, n)), np.zeros((n, n))
    d[:120, :120], vx[:120, :120], vz[:120, :120] = f[..., 0], f[..., 1], f[..., 2]
    return f, runoff._links(d, vx, vz)


def test_street():
    f, ground = street(.06)
    assert (f[20:100, 56:64, 2] > .5).all()                          # downhill
    assert (f[20:100, 58, 1] < 0).all() and (f[20:100, 61, 1] > 0).all()   # to both sides
    assert (f[20:100, :54, 0] < 0).all()
    h = np.zeros(runoff.CELLS ** 2, np.float32)
    for _ in range(300):
        h = runoff.step(h, ground, .85)
    h = h.reshape(runoff.CELLS, -1)
    assert h[60, 56] > 5 * h[60, 59] and h[60, 63] > 5 * h[60, 60]
    assert h[100, 56] > 1.5 * h[10, 56]                              # the stream swells on its way


def test_pool():
    _, ground = street(0.)
    h = np.zeros(runoff.CELLS ** 2, np.float32)
    seen = []
    for rain in (.85,) * 400 + (0.,) * 600:
        h = runoff.step(h, ground, rain)
        seen.append(h.reshape(runoff.CELLS, -1)[60, 57])
    assert seen[20] < seen[399] and seen[399] > 2.                    # fills slowly
    assert seen[999] < .3 * seen[399]                                # and drains


def test_roof():
    """A gable, ridge along x, eaves at 4 m; a pipe at one corner."""
    walls = []
    for x in (40, 60):
        walls += quad((x, 0, 40), (x, 4, 40), (x, 4, 50), (x, 0, 50))
    roof = quad((40, 4, 40), (40, 7, 45), (60, 7, 45), (60, 4, 40)) + quad((40, 7, 45), (40, 4, 50), (60, 4, 50), (60, 7, 45))
    falls, source = runoff.roofs(world({1: np.float32(walls + roof)}, 0.), (0, 0))
    assert abs(falls[:, 6].sum() - 200) < 25 and abs(source.sum() - falls[:, 6].sum()) < 1
    assert ((abs(falls[:, 1] - 40) < 1.2) | (abs(falls[:, 1] - 50) < 1.2)).all()
    pipe = quad((40, .2, 39.9), (40.1, .2, 39.9), (40.1, 3.9, 39.9), (40, 3.9, 39.9))
    falls, _ = runoff.roofs(world({1: np.float32(walls + roof + pipe)}, 0.), (0, 0))
    foot = falls[falls[:, 7] > 0]
    assert len(foot) == 1 and foot[0, 6] > 20 and foot[0, 2] < .3


if __name__ == "__main__":
    test_street()
    test_pool()
    test_roof()
    print("Runoff OK")
