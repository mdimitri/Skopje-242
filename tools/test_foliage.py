"""Foliage atlas, grounding and mesh budget checks. No city cache required."""
from pathlib import Path
import random
import sys
from types import SimpleNamespace

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import grass
import treegen as trees


def check_grass():
    world = SimpleNamespace(chunk=120, margin=0, chunks={}, hilly=False)
    lawn = np.full((160, 160, 3), (94, 127, 59), np.uint8)
    assert grass.grass_arrays(world, (0, 0), lawn, 0) is None
    for level in (1, 2):
        arrays = grass.grass_arrays(world, (0, 0), lawn, level)
        again = grass.grass_arrays(world, (0, 0), lawn, level)
        assert all(np.array_equal(a, b) for a, b in zip(arrays, again))
        pos, uv, col = (a[::6] for a in arrays)
        blades = col[:, 3] >= 112
        assert blades.sum() == level * 3600
        assert set(col[blades, 3]) == set(range(112, 128))
        assert np.all(pos[blades, 1] == 0)
        rows = (col[blades, 3] - 112) // 4
        height = np.abs(uv[blades, 1])
        assert np.median(height[rows == 3]) < np.median(height[rows == 0]) < np.median(height[rows == 1])


def check_trees():
    mesh = trees.M()
    origin = np.array([3., 2., 1.])
    trees.vfold_frond(mesh, origin, [1, 0, 0], [0, 1, 0], ("ovate", 0),
                      origin, np.ones(3), random.Random(7))
    assert np.array_equal(mesh.card[0][0][1], origin)
    for level, triangles in ((1, 6), (2, 8), (3, 48), (4, 128)):
        for seed in range(len(trees.BUSH_SPECIES)):
            _, (pos, uv, _) = trees.tree_mesh("bush", level, seed)
            assert len(pos) == 3 * triangles
            assert np.isfinite(pos).all() and np.all((uv >= 0) & (uv <= 1))
    with Image.open(trees.BRANCH_DIR / "lod.png") as image:
        n = trees.CAPTURE_N
        alpha = np.asarray(image.getchannel("A"))
        tiles = alpha.reshape(trees.CAPTURE_ROWS, n, trees.CAPTURE_COLS, n)
        filled = tiles.max(axis=(1, 3)).ravel()
        assert np.all(filled[:len(trees.CAPTURE_SPECIES) * trees.VARIANTS * 2] > 0)


if __name__ == "__main__":
    check_grass()
    check_trees()
    print("Foliage checks passed.")
