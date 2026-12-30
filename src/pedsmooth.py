"""Street people as drawn: limits on how fast they turn and move on screen, and no flicking between standing and walking.
The simulation steps far walkers in bigger steps, shoves overlapping ones apart and snaps headings; none of that is shown raw."""
import math
import sys
from frame_native import install
import time

import characterart as C

TAU = .12                 # s: the drawn person closes most of the gap to the simulated one in about this long
MAX_SPEED = 7.0           # m/s, faster than anybody on foot or on a bicycle moves
MAX_TURN = math.radians(270)          # per second
SNAP = 2.5                # m: farther off than this it was moved on purpose (spawn, hand-over): jump there
HOLD = .3                 # s: the shortest time somebody stands or walks before changing to the other

_state = {}               # key -> [x, z, h, standing, since, last seen, last walking frame]
_swept = [0.]


def _gait(frame):
    """True walking / running, False standing, None anything else (left alone)."""
    if frame in (12, C.UMB_IDLE):
        return False
    for base in (C.WALK_BASE, C.STROLL_BASE, C.RUN_BASE, C.UMB_WALK_BASE, C.UMB_STROLL_BASE, C.UMB_RUN_BASE):
        if base <= frame < base + C.GAIT_STEPS:
            return True
    return None


def smooth(peds, player, now=None):
    """peds: the renderer's (x, y, z, h, arch, tone, frame, ..., key) tuples -> the same, eased."""
    now = time.perf_counter() if now is None else now
    out = []
    for ped in peds:
        key, frame = ped[-1], ped[6]
        walking = _gait(frame)
        if key == player or len(ped) < 15 or walking is None:       # you, riders, and the fallen, the jumping, the fighting
            _state.pop(key, None)
            out.append(ped)
            continue
        x, z, h = ped[0], ped[2], ped[3]
        s = _state.get(key)
        if s is None or now - s[5] > .4 or math.hypot(x - s[0], z - s[1]) > SNAP:
            _state[key] = [x, z, h, not walking, now, now, frame if walking else None]
            out.append(ped)
            continue
        dt = min(.1, max(0., now - s[5]))
        ease = 1. - math.exp(-dt / TAU)
        dx, dz = (x - s[0]) * ease, (z - s[1]) * ease
        step = math.hypot(dx, dz)
        if step > MAX_SPEED * dt:
            dx, dz = dx * MAX_SPEED * dt / step, dz * MAX_SPEED * dt / step
        turn = ((h - s[2] + math.pi) % math.tau - math.pi) * ease
        s[0] += dx
        s[1] += dz
        s[2] += max(-MAX_TURN * dt, min(MAX_TURN * dt, turn))
        s[5] = now
        if walking != (not s[3]) and now - s[4] >= HOLD:
            s[3], s[4] = not walking, now
        if walking:
            s[6] = frame
        umbrella = C.is_umbrella_frame(frame)
        if s[3]:                                    # shown standing
            frame = C.UMB_IDLE if umbrella else 12
        elif not walking and s[6] is not None and C.is_umbrella_frame(s[6]) == umbrella:
            frame = s[6]                            # shown still walking
        out.append((s[0], ped[1], s[1], s[2]) + ped[4:6] + (frame,) + ped[7:])
    if now - _swept[0] > 5.:
        _swept[0] = now
        for key in [k for k, v in _state.items() if now - v[5] > 2.]:
            del _state[key]
    return out


install(sys.modules[__name__])
