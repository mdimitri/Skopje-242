"""Verify tank, cab, lamp and wheel separation through a turn at every IFA mesh level."""
import math
import os
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import actors
import carmesh
import carsketch
import gl3d
import vehicles as V


def test_joint():
    assert V.WASHER not in V.RIGS
    for kind in (V.TANKER, V.IFA):
        if kind == V.IFA and not carsketch.path(carsketch.IFA):
            continue
        rig = V.RIGS[kind]
        c = actors.Car()
        c.kind = kind
        c.x = c.y = c.h = 0
        actors.tow(c)
        c.x, c.y, c.h = 1, .2, .4
        actors.tow(c)
        hitch = (c.x + rig.hitch*math.cos(c.h), c.y + rig.hitch*math.sin(c.h))
        assert 0 < c.trh < c.h and math.isclose(math.dist(hitch, c.tra), rig.axle)
        if kind == V.IFA:
            for level in carsketch.LEVELS:
                with patch.dict(os.environ, SK242_CAR_ULTRA="1"), carmesh.detail(level):
                    cab = gl3d.car_arrays(kind, 0)[0]
                    tank = gl3d.trailer_arrays(True, kind)[0]
                    assert cab[:,0].min() > -.15 and cab[:,0].max() < 5.21
                    assert abs(tank[:,0].min() + rig.length) < .02
                    assert tank[:,0].max() < 1 and tank[:,1].max() > 3
                    body, wheels = gl3d._ifa_trailer()
                    assert len(wheels) == 2 and len(gl3d.axle_arrays(kind)) == 2
                    assert all(abs(hub[0] - rig.hitch + rig.axle) < .01 for hub, _, _ in wheels)
                    assert any(mat == "taillight" for mat, _, _ in body)


if __name__ == "__main__":
    test_joint()
