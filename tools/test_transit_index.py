"""Check indexed transit spawning against the original ordered radius scan."""
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from transit import Transit


def check():
    rng = np.random.default_rng(42)
    transit = Transit.__new__(Transit)
    edge = [(s*r, 0) for r in (219.9999,220,220.0001,419.9999,420,420.0001)
            for s in (-1,1)]
    for routes in ([], [np.repeat(edge,6,axis=0)],
                   [rng.uniform(-2500,2500,(i,2)) for i in (0,3,7,500,7009)]):
        transit.lines = [SimpleNamespace(pts=p) for p in routes]
        starts = np.asarray([p[i] for p in routes for i in range(0,len(p)-3,6)]).reshape(-1,2)
        for x,y in [(0,0),(-420,420),*rng.uniform(-3000,3000,(200,2))]:
            d = np.hypot(starts[:,0]-x,starts[:,1]-y)
            np.testing.assert_array_equal(transit._candidates(x,y),
                                          np.flatnonzero((d>220)&(d<420)))


if __name__ == "__main__":
    check()
    print("Transit candidate order and boundary checks passed")
