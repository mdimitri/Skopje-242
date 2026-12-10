"""Plays a reel script (reels.py) on the running game: sets each shot up, lets it settle unrecorded, then records."""
import json
import math
import os
import traceback


class Director:
    def __init__(self, cfg, game):
        self.cfg_list, self.M = cfg, game
        self.reel = None
        self.sim = self.world = self.wx = self.selfie = self.renderer = self.present = None
        self.out = ""
        self.cam = None
        self.done = self.recording = self.skip_draw = self.hud = False
        self.errors, self.cuts = [], []
        self.frames = self.sub = 0
        self.i, self.n, self.shot = -1, 0, None
        self.nfr, self.got, self.acc, self.abuf, self.frozen = 0, 0, 0.0, [], False
        self.vars = {}

    @property
    def cfg(self):
        return self.cfg_list[-1]

    def _next(self):
        self.i += 1
        if self.i >= len(self.reel.shots):
            self.done, self.recording, self.shot = True, False, None
            return
        self.shot = self.reel.shots[self.i]
        self.n = -int(round(self.shot.warm * 60))
        self.nfr, self.got, self.acc, self.frozen = int(round(self.shot.dur * 30)), 0, 0.0, False
        self.abuf = []
        self.recording, self.cam, self.hud = False, None, self.shot.hud
        if self.shot.setup:
            self.shot.setup(self)

    @property
    def u(self):
        """How far the shot is, 0..1, counted in recorded frames (not game time, which timed() can bend)."""
        return min(1.0, self.got / max(1, self.nfr))

    def step(self):
        """How much of an output frame the next 1/60 s simulation step is worth (2 steps a frame at normal speed)."""
        r = self.shot.rate if self.shot else None
        r = r(self.u) if callable(r) else (r or 1.0)
        return 0.5 / max(0.5, r)

    def before(self, dt, inp):
        inp = {"throttle": 0.0, "steer": 0.0, "handbrake": False, "horn": False, "move": (0.0, 0.0), "run": False,
               "attack": False, "jump": False}
        try:
            if self.shot is None and not self.done:
                self._next()
            elif self.shot is not None and self.got >= self.nfr:
                self._next()
            s = self.shot
            if s is None:
                return inp
            if s.hour is not None:
                self.sim.clock.speed = 0.0
                self.sim.clock.hour = s.hour(self.n / 60) % 24.0 if callable(s.hour) else s.hour
            self.recording = self.n >= 0
            if self.n == 0:
                self.cuts.append(dict(shot=self.i, frame=self.frames))
            f = s.freeze
            self.frozen = bool(f and self.recording and f[0] <= self.u < f[1])
            # a timelapse draws only the steps that end up in a frame
            self.skip_draw = self.n < -40 or (self.recording and self.acc + self.step() < 0.999)
            if s.drive:
                s.drive(self, self.n / 60, inp)
        except Exception:  # noqa: BLE001
            self._fail()
        return inp

    def after(self, dt):
        s = self.shot
        if s is None:
            return
        try:
            t = self.n / 60
            if s.tick and not self.frozen:
                s.tick(self, t, dt)
            self.cam = s.cam(self, t, self.u) if s.cam else None
            if self.cam:
                self._keep_lens_clear()
        except Exception:  # noqa: BLE001
            self._fail()
        if not self.frozen:
            self.n += 1

    def _keep_lens_clear(self):
        """Traffic and people never drive or walk through the camera."""
        x, h, y = self.cam[0]
        if h - self.world.ground_y(x, y) > 5.0:
            return
        cars = self.sim.traffic.cars
        cars[:] = [c for c in cars if (c.x - x) ** 2 + (c.y - y) ** 2 > 30.0]
        self.sim.peds.list = [p for p in self.sim.peds.list if (p.x - x) ** 2 + (p.y - y) ** 2 > 4.0]
    def _fail(self):
        msg = traceback.format_exc()
        print(msg, flush=True)
        self.errors.append(msg.strip().splitlines()[-1])
        self.done, self.shot, self.recording = True, None, False
