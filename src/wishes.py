"""Coins in the fountain: E throws one and makes a wish, F picks up those that lie in the water. World.wishes holds the
basins of the Ultra models as (x, z, inner radius, outer radius, height of the water)."""
import math
import random

COST, REACH, FLIGHT, MOST = 10, 1.5, .95, 110
VALUES = (1, 1, 1, 2, 2, 2, 5, 5, 10, 10, 50)
BRASS, NICKEL = (226, 178, 84), (206, 208, 212)
T_THROW, T_TAKE, T_BROKE = "[E] Фрли паричка и замисли желба (10 ден.)", "[F] Собери ги паричките од водата", "Немаш ни десет денари за желба."
LINES = ("Желбата е примена. Рок на извршување: по изборите.", "Желбата е слушната. Воинот кимна, ама само малку.",
         "Плус десет денари за чистачот на фонтаната.", "Замисли, а не кажувај. Комшиите слушаат.",
         "Паднала на глава: желбата се исполнува. На писмо: чекај одговор.", "Желба број 24.317. Во ред си, чекаме уште некој потпис.",
         "Ако не се исполни, паричката не се враќа.", "Лавот те виде. Тој сè памети.",
         "Паркинг место во Центар? Тоа ни фонтаната не го може.", "Среќата е на пат, само е заглавена кај Рекорд.")


class Wishes:
    def __init__(self, world, rng=None):
        self.rng = rng or random.Random()
        self.basins = [(b, []) for b in getattr(world, "wishes", ())]      # coins: [x, z, value, turn, seconds in the air, start]
        self.hint, self.wait, self.drift = "", 0., 0.
        for basin, coins in self.basins:
            while len(coins) < MOST*.6:
                coins.append(self._coin(basin))

    def _coin(self, basin):
        x, z, r0, r1, _ = basin
        a, r = self.rng.uniform(0, math.tau), max(self.rng.uniform(r0+.4, r1-.4) for _ in range(2))      # most land near the rim
        return [x+r*math.cos(a), z+r*math.sin(a), self.rng.choice(VALUES), self.rng.uniform(0, math.tau), 0., None]

    def update(self, sim, dt, free, throw):
        """One frame; free: the player may act; throw: E went down."""
        self.hint, self.wait = "", max(0., self.wait-dt)
        wk = sim.walker if sim.mode == "foot" else None
        if wk is not None and getattr(wk, "clip_t", 0.) > 0:
            wk.clip_t -= dt
        self.drift += dt
        for basin, coins in self.basins:
            for c in coins:
                if c[4] > 0:
                    c[4] -= dt
                    if c[4] <= 0:
                        sim.ev("wish", x=c[0], y=c[1], h=basin[4], text=self.rng.choice(LINES))
            if self.drift > 20 and len(coins) < MOST*.6:     # passers-by throw some too
                coins.append(self._coin(basin))
            if wk is None or not free or wk.health <= 0:
                continue
            x, z, r0, r1, y = basin
            d = math.hypot(wk.x-x, wk.y-z)
            if d > r1+4.5 or wk.az is None or abs(wk.az-y) > 4:
                continue
            if self._near(wk, basin, coins):
                self.hint = T_TAKE
            elif self.wait <= 0:
                self.hint = T_THROW
            if throw and self.wait <= 0:
                self._throw(sim, wk, basin, coins)
        if self.drift > 20:
            self.drift = 0.

    def _near(self, wk, basin, coins):
        if abs((wk.az or 0.)-basin[4]) > 1.:
            return []
        return [c for c in coins if c[4] <= 0 and math.hypot(c[0]-wk.x, c[1]-wk.y) < REACH]

    def _throw(self, sim, wk, basin, coins):
        self.wait = 1.2
        if sim.money < COST:
            sim.ev("wish_broke", text=T_BROKE)
            return
        x, z, r0, r1, _ = basin
        far = self.rng.uniform(3.2, 5.5)
        px, pz = wk.x+far*math.cos(wk.h), wk.y+far*math.sin(wk.h)
        d = math.hypot(px-x, pz-z)
        if not r0+.4 < d < r1-.4:                            # thrown past the basin: it still finds the water
            a = math.atan2(pz-z, px-x) if d > .1 else wk.h
            r = min(r1-.4, max(r0+.4, d))
            px, pz = x+r*math.cos(a), z+r*math.sin(a)
        c, s = math.cos(wk.h), math.sin(wk.h)
        coins.append([px, pz, COST, self.rng.uniform(0, math.tau), FLIGHT, (wk.x+.45*c-.25*s, wk.az+1.5, wk.y+.45*s+.25*c)])
        del coins[:-MOST]
        sim.money -= COST
        wk.clip, wk.clip_t = "throw", .5
        sim.ev("wish_throw", x=wk.x, y=wk.y, amount=COST)

    def take(self, sim):
        """F: gather everything within reach. -> True when there was something"""
        wk = sim.walker if sim.mode == "foot" else None
        if wk is None or wk.health <= 0:
            return False
        for basin, coins in self.basins:
            got = self._near(wk, basin, coins)
            if got:
                for c in got:
                    coins.remove(c)
                total = sum(c[2] for c in got)
                sim.money += total
                wk.clip, wk.clip_t = "reach", .5
                sim.ev("pay", x=wk.x, y=wk.y, amount=total)
                return True
        return False

    def draw(self, cam, t, dark):
        """Small discs that tremble under the moving water, and the ones in the air."""
        from gl3d import rl
        e = cam.position
        near = [q for q in self.basins if math.dist(q[0][:2], (e.x, e.z)) < 45.]
        if not near:
            return
        rl.begin_mode_3d(cam)
        for basin, coins in near:
            for x, z, value, turn, air, start in coins:
                k = (1-.35*dark)*(.8+.2*math.sin(t*2.1+turn*5))
                glint = max(0., math.sin(t*.9+turn*7))**40
                col = rl.Color(*(int(min(255, v*k+150*glint)) for v in (NICKEL if value > 5 else BRASS)), 255)
                r = .065 if value < 5 else .075
                if air > 0:
                    u = 1-air/FLIGHT
                    y = start[1]+(basin[4]-start[1])*u+4.4*u*(1-u)
                    x, z = start[0]+(x-start[0])*u, start[2]+(z-start[2])*u
                    n = (.007*math.cos(u*40)*math.cos(turn), .007*math.sin(u*40), .007*math.cos(u*40)*math.sin(turn))
                else:
                    y, n = basin[4]+.012, (.0012*math.cos(turn), .008, .0012*math.sin(turn))
                    x, z = x+.012*math.sin(t*1.7+turn), z+.012*math.cos(t*1.3+turn*2)
                rl.draw_cylinder_ex((x-n[0], y-n[1], z-n[2]), (x+n[0], y+n[1], z+n[2]), r, r, 12, col)
        rl.end_mode_3d()
