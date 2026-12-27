"""Headless drivetrain replays, bank validation and layer handoffs. Run with the game Python."""
import math
import os
import sys
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import actors
import audio
import engine_audio
import engine_synth as synth
import vehicles


class Sink:
    muted = cabin = False

    def __init__(self):
        self.live, self.events = {}, []

    def loop(self, key, gain, pitch=1., bus="engine", pan=.5):
        assert key in audio.LOOP_KEYS, key
        assert math.isfinite(gain) and 0 < pitch < 4, (key, gain, pitch)
        if gain > .01 and not self.muted:
            self.live[key] = (min(gain, 1.), pitch)
        else:
            self.live.pop(key, None)

    def play(self, key, *args):
        if not self.muted:
            self.events.append(key)


def fleet():
    sink = Sink()
    player = engine_audio.Engine(sink)
    other = engine_audio.Engine(sink, True)
    for i in range(vehicles.N):
        car = actors.Body(0, 0, 0, i)
        for j, fr in enumerate((0., .18, .45, .8, 1., .42, .11, -.16, 0.)):
            car.vx = vehicles.PERF[i][0] * fr
            player.update(car, j * .12, 1. if j < 5 else -1.)
            other.update(car, j * .12, doppler=1.15)
            assert len(player.active) <= 4 and len(other.active) <= 2
            assert set(sink.live) == player.active | other.active
            if i in vehicles.FLY or i in vehicles.NO_MODEL:
                assert not sink.live
            elif fr and i != 89:
                assert player.active, i
        player.update(None, 1.2)
        other.update(None, 1.2)
        assert not sink.live
    assert vehicles.ENGINE_SOUND[62] == "engine_tdi"
    print("Catalogue and voice limits:", vehicles.N)


def replay(hz):
    sink = Sink()
    e = engine_audio.Engine(sink)
    c = actors.Body(0, 0, 0, 1)
    for j in range(3 * hz):
        t = j / hz
        c.vx = max(3, 14 - 4 * t) / 3.6
        e.update(c, t, -1 if t >= 1.25 else 0)
        if t >= 1.25:
            assert e.rpm < 1000 and not e.load, (hz, t, e.rpm)
    # A shift back to first needs to raise the tachometer and the audible rate together.
    c.vx = .32 * vehicles.PERF[1][0]
    e.update(c, 4.)
    assert e.gear == 2
    c.vx = .257 * vehicles.PERF[1][0]
    for j in range(hz):
        e.update(c, 4.1 + j / hz, -1)
        assert e.gear == 1 and e.load == 0
        assert abs(sink.live["engine_i4"][1] * synth.ANCHORS["engine_i4"][3][1] - e.rpm) < .001
    assert sink.events == ["shift_bite"] and abs(e.rpm - 3700 * .257 / .30) < 1
    # Actual physics clock, from closed throttle through clutch take-up.
    c = actors.Body(0, 0, 0, 59)
    road = SimpleNamespace(hilly=False, surface=lambda x, y: 2)
    trace = []
    for j in range(2 * hz):
        actors.drive(c, 1., 0., False, 1 / hz, road)
        e.update(c, 6 + j / hz, c.drive_pedal)
        if j in (hz // 5, hz, hz * 2 - 1):
            trace.append(round(e.rpm))
    assert trace[0] > 2200 and e.shift and e.load < .2
    c.vx, c.vy = 5., 25.
    actors.drive(c, -1., 0., False, 1 / hz, road)
    assert c.braking and c.clutch_t is None
    e.update(c, 8., c.drive_pedal)
    assert e.load < 1 and e.gear == 1
    return trace


def transitions():
    sink = Sink()
    e = engine_audio.Engine(sink)
    c = actors.Body(0, 0, 0, 25, -1)
    c.vx = vehicles.PERF[25][0] * .28
    for i in range(60):
        e.update(c, i / 60, 1 if i < 30 else 0, night=True)
    assert sum(k.startswith("exhaust_pop") for k in sink.events) == 1
    c.vx *= 1.15
    for i in range(30):
        e.update(c, 1 + i / 60, 1.)
    assert e.gear == 2 and sink.events.count("shift_bite") == 1
    c.vx = vehicles.PERF[25][0] * .25
    for i in range(10):
        e.update(c, 1.5 + i / 60, -1.)
    assert e.load > .2 and e.gear == 1
    c.fuel = 0
    e.update(c, 2.)
    assert not sink.live and not e.rpm
    for kind in (42, 89, 90, 91, 92, 59, 55):
        c = actors.Body(0, 0, 0, kind)
        c.set_health(15)
        c.vx = -2
        e.update(c, 3., -1.)
        assert e.gear == 1
        if kind in (42, 89, 92):
            assert "engine_knock" not in sink.live and not e.rpm
        else:
            assert "engine_knock" in sink.live
        if kind == 42:
            assert "engine_ev_avas_rev" in sink.live
        if kind == 89:
            assert set(sink.live) == {"engine_cycle"}
        if kind == 92:
            assert set(sink.live) == {"engine_ev"}
        sink.muted = True
        e.update(c, 3.05, -1.)
        assert not sink.live
        sink.muted = False
        c.exploded = True
        e.update(c, 3.1)
        assert not sink.live
    for kind in (91, 419, 420):
        c = actors.Body(0, 0, 0, kind)
        for i in range(61):
            c.vx = vehicles.PERF[kind][0] * i / 60
            e.update(c, 4 + i / 60, .85)
            assert e.gear == 1 and not e.shift


def damage_sweeps():
    sink = Sink()
    e = engine_audio.Engine(sink)
    kinds = (0, 1, 6, 14, 17, 25, 30, 42, 55, 59, 89, 90, 91, 92, 94, 419)
    assert set(synth.ANCHORS) <= {vehicles.ENGINE_SOUND[k] for k in kinds}
    for kind in kinds:
        c = actors.Body(0, 0, 0, kind)
        key = vehicles.ENGINE_SOUND[kind]
        for mode, pedal in enumerate((0., .26, 1., .51, -1., -.7)):
            for j in range(303):
                u = j / 303
                hp = 100 - j // 3
                c.set_health(hp)
                fr = (0., .135, .03 + .88*u, .91, .91 - .88*u, .355 - .15*(u*4 % 1))[mode]
                c.vx = vehicles.PERF[kind][0] * fr
                c.braking = pedal < 0
                c.clutch_t = j / 50 if mode == 2 else None
                e.update(c, (303 * mode + j) / 50, pedal)
                assert len(sink.live) <= 4
                if key in synth.ANCHORS:
                    assert key in sink.live and e.rpm > 0
                    if hp <= 23:
                        assert "engine_knock" in sink.live
                    if 33 <= hp <= 57:
                        assert "engine_misfire" in sink.live
                    if hp >= 63:
                        assert not {"engine_knock", "engine_misfire"} & sink.live.keys()
                else:
                    assert not e.rpm and not {"engine_knock", "engine_misfire"} & sink.live.keys()
    print("Damage replays:", len(kinds), "drivetrains x 6 patterns x 101 health values")


def driveline():
    road = SimpleNamespace(hilly=False, surface=lambda x, y: 2)
    for kind in (0, 1, 25, 30, 59, 120, 94, 6):
        sink = Sink()
        e = engine_audio.Engine(sink)
        c = actors.Body(0, 0, 0, kind)
        e.update(c, 0.)
        assert not {"engine_gearbox", "engine_turbo"} & sink.live.keys()
        idle = e.rpm
        for j in range(1, 121):
            actors.drive(c, -1., 0., False, 1/60, road)
            e.update(c, j/60, c.drive_pedal)
            assert e.gear == 1 and not e.shift and len(sink.live) <= 4
            if j == 20:
                pickup = e.rpm
        assert c.vx < 0 and idle + 100 < pickup < e.rpm - 100, kind
        if kind in (0, 1, 25):
            assert len(sink.live) <= 3 and not e.boost
        if kind in (30, 59, 120):
            peak = sink.live["engine_turbo"][1]
            for j in range(1, 16):
                e.update(c, 2 + j/60, 0.)
            assert 0 < sink.live["engine_turbo"][1] < peak
        if kind in (94, 6):
            pitch = sink.live["engine_gearbox"][1]
            c.vx *= 1.5
            e.update(c, 2.1, 0.)
            assert sink.live["engine_gearbox"][1] > pitch


def reverse_whine():
    levels = {}
    for kind in (0, 1, 60, 59, 94, 6, 42, 89, 90, 91, 92, 419):
        sink = Sink()
        e = engine_audio.Engine(sink)
        c = actors.Body(0, 0, 0, kind)
        for j, speed in enumerate((0., -2., -5., -5., -8., -3., 0., 4.)):
            c.vx = speed
            e.update(c, j * .2, -1. if j < 3 else 0.)
            assert len(sink.live) <= 4
            if speed >= 0 or kind in (42, 89, 90, 91, 92, 419):
                assert "engine_reverse" not in sink.live
                continue
            level, pitch = sink.live["engine_reverse"]
            if j == 2:
                levels[kind] = level
                assert pitch > last
            if j == 3:
                assert pitch == last and level < levels[kind]
            if j == 4:
                assert pitch > last
            if j == 5:
                assert pitch < last
            last = pitch
    assert min(levels[0], levels[1]) > 1.5 * levels[60]


def compressor():
    def cycle(kind, brakes=False, traffic=False):
        sink = Sink()
        e = engine_audio.Engine(sink, traffic)
        c = actors.Body(0, 0, 0, kind)
        times = []
        for j in range(1200):
            c.braking = brakes and j >= 150 and j % 45 < 12
            e.update(c, j / 10)
            if sink.events:
                assert sink.events == ["dryer_purge"]
                times.append(j / 10)
                sink.events.clear()
        return times

    for kind in (6, 57, 87, 88, 49, 94, 95, 96, 108):
        idle = cycle(kind)
        stop_go = cycle(kind, True)
        assert 2 < idle[0] < 16 and idle[1] - idle[0] > 60
        assert stop_go[0] == idle[0] and stop_go[1] < idle[1]
        assert cycle(kind, traffic=True) == idle
    for kind in (1, 30, 55, 59, 89, 101, 113):
        assert not cycle(kind)


def bank():
    sounds = audio.build()
    assert not (audio.ENGINE_STREAMS - sounds.keys())
    assert all(np.isfinite(sounds[k]).all() and .01 < np.max(abs(sounds[k])) <= .891 for k in audio.ENGINE_STREAMS)
    rng = np.random.default_rng(42)
    worst = 0
    for key, anchors in synth.ANCHORS.items():
        p = synth.PROFILES[key[7:]]
        assert not np.shares_memory(sounds[key], sounds["ai_" + key])
        # Every firing order falls on an FFT bin because the complete cycle repeats.
        bin_ = round(anchors[3][1] * len(p.pattern) * 1.6 / (60 if p.two_stroke else 120))
        fft = abs(np.fft.rfft(sounds[key]))
        assert fft[bin_] > np.median(fft[1:400]) * 8, key
        for (lo, a), (hi, b) in zip(anchors, anchors[1:]):
            assert a < b
            t = np.arange(synth.SR) * (a + b) / 2
            x, y = sounds[key + lo], sounds[key + hi]
            v = np.interp(t / b, np.arange(len(y)), y)
            for offset in rng.integers(len(x), size=8):
                u = np.interp((t / a + offset) % len(x), np.arange(len(x)), x)
                db = 10 * np.log10(np.mean((u + v) ** 2) / np.mean(u*u + v*v))
                worst = max(worst, abs(db))
    print("Detail handoffs, worst sampled power deviation: %.3f dB" % worst)
    assert worst < 2.


if __name__ == "__main__":
    fleet()
    traces = np.array([replay(hz) for hz in (30, 60, 120)])
    print("TDI launch at 30, 60, 120 Hz:", traces.tolist())
    assert np.max(np.ptp(traces, axis=0) / traces.mean(axis=0)) < .06
    transitions()
    damage_sweeps()
    driveline()
    reverse_whine()
    compressor()
    bank()
    print("Engine audio OK")
