"""Time and dispatch accounting for live stress routes. No game dependencies."""
import math
from bisect import bisect_right

HZ = 60


class CameraTrack:
    """Interpolate recorded eye, look-at, up, vertical FOV and streaming focus.

    Never interpolate between stops. Sample by simulation tick so holding a
    missed deadline cannot skip ahead of the simulated scene.
    """
    def __init__(self, source):
        self.tracks = {}
        for frame in sorted(source["samples"] + source["transitions"], key=lambda f: f["frame_id"]):
            if "seg" not in frame:
                continue
            ticks, poses = self.tracks.setdefault(frame["seg"], ([], []))
            tick = frame["clock"]["ticks"]
            values = frame["camera"] + frame.get("stream_focus", frame["xy"])
            if len(values) != 12 or not all(map(math.isfinite, values)) or (ticks and tick < ticks[-1]):
                raise ValueError("invalid camera sample")
            if ticks and tick == ticks[-1]:
                poses[-1] = values
            else:
                ticks.append(tick)
                poses.append(values)

    def at(self, seg, tick):
        ticks, poses = self.tracks[seg]
        i = bisect_right(ticks, tick)
        if i == 0:
            return poses[0]
        if i == len(ticks):
            return poses[-1]
        w = (tick - ticks[i-1]) / (ticks[i] - ticks[i-1])
        return [a + (b-a)*w for a,b in zip(poses[i-1], poses[i])]


def boulevard(car, spawn, traffic, previous):
    """Script driver input for the three straight eastbound lanes at the spawn.

    Rank lanes by closing time, including approaching traffic from behind.
    Keep the chosen lane unless another buys a material increase in clearance.
    """
    x, z, h = spawn
    dx, dz = math.cos(h), math.sin(h)
    side = (car.y-z)*dx - (car.x-x)*dz
    lanes = (0., -3.25, -6.5)
    margin = [5., 5., 5.]
    for other in traffic:
        u, v = other.x - car.x, other.y - car.y
        along = u*dx + v*dz
        if not -30 < along < 150:
            continue
        lateral = side + v*dx - u*dz
        speed = other.v * math.cos(other.h - h)
        for i, lane in enumerate(lanes):
            if abs(lateral - lane) >= 2.15:
                continue
            closing = car.speed - speed if along >= 0 else speed - car.speed
            ttc = (abs(along) - 6.) / max(1., closing)
            margin[i] = min(margin[i], ttc)
    candidates = [i for i in range(3) if previous is None or abs(lanes[i] - side) < 4.7]
    best = max(candidates or range(3), key=lambda i: margin[i] - .12*abs(lanes[i]-side)
               + (.75 if previous == i else 0.))
    if previous is None:
        # Choose the initial lane once, while placing the entire route.
        side = lanes[best]
        car.x, car.y = x-dz*side, z+dx*side
    steer = .075*(lanes[best]-side) - 2.8*math.sin(car.h-h) - 1.15*car.steer
    throttle = -1. if margin[best] < .6 else (0. if margin[best] < 1.15 or car.speed > 31.5 else 1.)
    return best, margin, dict(throttle=throttle, steer=max(-1., min(1., steer)))


class RouteClock:
    def __init__(self, start, sim_start):
        self.start = start
        self.sim_start = sim_start
        self.ticks = 0

    def advance(self, now, update):
        # Derive the due tick from the origin. A stall cannot erase game time.
        elapsed = now - self.start
        due = int(elapsed * HZ)
        count = min(8, due - self.ticks)
        for _ in range(count):
            update(self.ticks / HZ)
            self.ticks += 1
        return dict(elapsed_s=elapsed, ticks=self.ticks, steps=count,
                    debt_ticks=due - self.ticks, residual_s=elapsed - due / HZ)

    def sample(self, timing, sim_now):
        actual = sim_now - self.sim_start
        return dict(timing, sim_s=actual,
                    lag_ms=1000 * (timing["elapsed_s"] - actual - timing["residual_s"]))


class DispatchTrace:
    """One outstanding batch per traffic ring. Consume a result exactly once."""

    def __init__(self):
        self.seq = 0
        self.sent_sim = None

    def step(self, tp, dt, sim_time, fn, *args):
        pending, sent, span, acc = tp.pending, tp.sent_at, tp.sent_dt, tp.dt_acc
        ok = fn(tp, dt, *args)
        if not ok or not tp.ok:
            self.sent_sim = None
            return ok, {"unavailable": True}
        if sent == tp.sent_at:
            return ok, {"dropped_ms": 1000 * max(0., acc + dt - tp.dt_acc)}
        event = {"dispatch": self.seq + 1, "span_ms": tp.sent_dt * 1000}
        if pending:
            event["completed"] = self.seq
            event["advanced_ms"] = span * 1000
            event["cycle_ms"] = (tp.sent_at - sent) * 1000
            if self.sent_sim is not None:
                event["age_ms"] = (sim_time - self.sent_sim) * 1000
            event["workers"] = [w.bench_times.popleft() for w in tp.ws]
        self.seq += 1
        self.sent_sim = sim_time
        return ok, event
