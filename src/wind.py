"""The one wind of the city: flags, trees and grass follow the same gusts, lulls and turns.

The strength and direction come with the recorded cloth of the flags (assets/flag_motion.npz, `WIND` in tools/make_flag_motion.py) and repeat
every LOOP seconds. The shaders read them from a table that is uploaded once, so the wind costs nothing per frame on the processor.
"""
import math
from pathlib import Path

import numpy as np

MOTION = Path(__file__).resolve().parents[1] / "assets" / "flag_motion.npz"
WAY = .8, .6                                            # where the wind usually blows (x, z)
GUST_SPEED = 30.                                        # m/s at which a gust crosses the city
LOOP = 100                                              # seconds

# gale: for each second (the first two again at the end) the push (leans things over) and the swing (shakes them), both along the wind; about 1 in the strongest gust
GLSL = f"""uniform vec4 gale[{LOOP + 2}];
vec4 windAt(vec2 at, float time){{
  float f = {LOOP}.0 * fract(time * {1 / LOOP} - dot(at, vec2({WAY[0] / GUST_SPEED / LOOP:.9f}, {WAY[1] / GUST_SPEED / LOOP:.9f}))); int i = int(f);
  return mix(gale[i], gale[i + 1], f - float(i)); }}
"""


def late(v, tau):
    """v as felt by something that takes tau seconds to follow; the loop stays closed."""
    out = np.array(v, float)
    y = out[-1]
    for _ in range(2):
        for i, x in enumerate(v):
            y += (x - y) * (1 - math.exp(-1 / tau))
            out[i] = y
    return out


def table():
    with np.load(MOTION) as d:
        speed, turn = d["wind"].T
    k = speed / speed.max()
    a = turn + math.atan2(WAY[1], WAY[0])
    way = np.stack([np.cos(a), np.sin(a)], 1)
    gale = np.concatenate([way * late(k * k, .8)[:, None], way * (.08 + .92 * late(k, 1.5))[:, None]], 1)
    return np.concatenate([gale, gale[:2]]).astype(np.float32)


def bind(shader):
    """Give a shader that contains GLSL its table."""
    from gl3d import rl
    t = table()
    rl.set_shader_value_v(shader, rl.get_shader_location(shader, "gale[0]"), rl.ffi.cast("float *", t.ctypes.data), rl.SHADER_UNIFORM_VEC4, len(t))
