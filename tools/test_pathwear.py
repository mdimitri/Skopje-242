"""Headless check of the worn footpaths: the area stays whole, nothing rises, side walls follow the sunken edge."""
import pickle
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pathwear


def area(p):
    a, b = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    return float((a[:, 0] * b[:, 2] - a[:, 2] * b[:, 0]).sum() / 2)


def test_footfall():
    w = SimpleNamespace(hx=600, hy=600,
        roads=[dict(drive=True, tunnel=False, w=7, name="Булевар", pts=[(-400,-300), (-400,300)])],
        areas=[dict(kind="plaza", outer=[(-50,-50), (50,-50), (50,50), (-50,50)])],
        qidx=[0], qidx_a=np.array([[0]]), qstep=1, qtile=100, qcls=np.zeros((1,101,101), "B"))
    w.qcls[0,50,50] = 3
    field = pathwear._footfall(w)
    assert field[60,60] == field[75,89] == field[5,5] == 1
    assert field[60,20] > field[60,27] > field[60,36] == 0
    assert np.abs(np.diff(field, axis=1)).max() < .16
    w.roads.extend(dict(drive=True, bridge=b, tunnel=not b, w=6, name="", pts=[(x, -100), (x, 100)])
                   for x, b in ((200, True), (400, False)))
    maintained = pathwear._footfall(w)
    assert maintained[60, 80] == maintained[60, 100] == 2.
    assert maintained[60, 20] == field[60, 20]
    assert np.abs(np.diff(maintained, axis=1)).max() < .36


def main():
    spots = np.arange(400, dtype="f").reshape(100, 4) / 400
    a, b = (pathwear._tufts(pathwear._rng((4, -2)), spots) for _ in range(2))
    assert len(a[0]) == 50 * 6 and len(np.unique(a[0], axis=0)) == 50
    assert all(np.array_equal(x, y) for x, y in zip(a, b))
    test_footfall()
    tiles = pathwear._split(pathwear._tiles(sh.box(0, 0, 20, 12)), 2., (0, 1))
    assert np.linalg.norm(tiles - np.roll(tiles, 1, 1), axis=2).max() <= 2.
    assert abs(sh.area(sh.polygons(tiles)).sum() - 240.) < .001
    sliver = np.array([[(0., .2, 0.), (0., .2, 1.), (0., .2, 2.)]])
    with np.errstate(divide="raise", invalid="raise"):
        assert pathwear._height(sliver, np.array([[0., .5]]))[0] == .2
    top = np.array(((0, .2, 1), (100, .2, 4), (100, .2, 1), (0, .2, 1), (0, .2, 4), (100, .2, 4)), "f")
    wall = np.array(((0, .2, 1), (0, 0, 1), (100, 0, 1), (0, .2, 1), (100, 0, 1), (100, .2, 1)), "f")
    other = np.array(((0, 0, 9), (5, 0, 9), (5, 0, 12)), "f")
    pos = np.concatenate((top, wall, other))
    col = np.array([(*pathwear.TOPS[0], 255)] * 6 + [(73, 70, 65, 255)] * 6 + [(9, 9, 9, 255)] * 3, "B")
    world = SimpleNamespace(chunk=120.0, chunks={}, _yard_slabs={(0, 0): [sh.box(10, 4, 60, 8)]}, th_v=lambda x, z: np.zeros(len(x)))
    plain = pathwear.decay(world, (0, 0), pos, np.zeros((15, 2), "f"), col, 2)
    assert np.array_equal(plain[0], pos), "without the saved wear the paving is drawn new, not worked out in play"
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / pathwear._page((0, 0))
        file.write_bytes(pickle.dumps((b"test", pathwear.cook(world, (0, 0), pos, col)), 5))
        world._paving = Path(folder), {(0, 0): b"test"}
        p, uv, c, tufts = pathwear.decay(world, (0, 0), pos, np.zeros((15, 2), "f"), col, 2)
        file.write_bytes(pickle.dumps((b"test", pathwear.cook(world, (0, 0), pos, col)), 5))
        again = pathwear.decay(world, (0, 0), pos, np.zeros((15, 2), "f"), col, 2)
    assert all(np.array_equal(a, b) for a, b in zip((p, uv, c), again)), "the same chunk must wear the same way"
    assert np.isfinite(p).all() and p.dtype == pos.dtype
    assert np.array_equal(p[:3], other), "other road mesh stays as it was"
    new = (uv[:, 1] >= pathwear.MARK) & (c[:, 0] == pathwear.TOPS[0][0])
    assert abs(area(p[new].reshape(-1, 3, 3)) - area(top.reshape(-1, 3, 3))) < .1
    low = .2 - p[new][:, 1]
    assert low.min() >= 0 and .02 < low.max() < .1
    side = p[~new & (c[:, 0] == 73)]
    assert side[:, 1].min() == 0 and .1 < side[:, 1].max() < .2                    # the wall sinks along, its foot stays
    assert tufts is not None and np.isfinite(tufts[0]).all()
    slope = np.array((((0, 0, 0), (14, 1.4, .02), (14, 1.4, 0)), ((0, 0, 0), (0, 0, .02), (14, 1.4, .02)),
                      ((0, 0, .02), (0, 0, 2), (14, 1.4, .02)), ((14, 1.4, .02), (0, 0, 2), (14, 1.4, 2))))
    x, z = (v.ravel() for v in np.meshgrid(np.linspace(0, 14, 57), np.linspace(0, 2, 41)))
    assert abs(pathwear._height(slope, np.column_stack((x, z))) - .1 * x).max() < .005     # slivers do not lift their neighbours
    print("Worn footpaths OK")


if __name__ == "__main__":
    main()
