"""the game's own animation frames (src/characterart.py), retargeted onto the hero skeletons"""
import os, sys
from unittest.mock import MagicMock
for n in ('pyray', 'raylib', 'moderngl'): sys.modules.setdefault(n, MagicMock())
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'src'))
import numpy as np
import characterart as CA
from body import BONES, PARENT
def game(key, frame, sk):
    ix = [i for i, c in enumerate(CA._CAST) if c[0] == key][0]
    T = CA._pose(ix, 3, frame); rest = CA._pose(ix, 3, 12); out = {}
    for b in BONES:
        R = T[b][0]; out[b] = (T[PARENT[b]][0].T @ R) if PARENT[b] else R
    return out
def world(key, frame, sk):
    from build import fk
    w = fk(sk, game(key, frame, sk))
    low = min((w['foot' + s][1] + w['foot' + s][0] @ np.array((0, -sk.J['foot1'][1], z)))[1] for s in ('1', '-1') for z in (-.05, .1))
    return fk(sk, game(key, frame, sk), (0, -low, 0))
