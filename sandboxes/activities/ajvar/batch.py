"""One stove. All times in seconds, independent of the window and save slot."""
import math
import random

STAGES = ("Печење", "Лупење", "Мелење", "Пржење", "Полнење", "Етикета", "Остава")
COUNT = 5
STRIPS = 12


def strip_area(i):
    # Projected width at the centre of each band in kitchen.fs.
    y = (i+.5)*2/STRIPS - 1
    return (1-y*y)**.37 * (.88-.39*y)


AREAS = tuple(map(strip_area, range(STRIPS)))


class Batch:
    def __init__(self, seed):
        self.seed = seed
        rng = random.Random(seed)
        self.rates = [rng.uniform(.075, .115) for _ in range(COUNT)]
        self.heat = [[0., 0.] for _ in self.rates]
        self.side = [0] * COUNT  # face against the iron
        self.off = [False] * COUNT
        self.pepper = self.face = 0
        self.skin = [[0, 0] for _ in self.rates]
        self.seeds = 7
        self.fed = 0
        self.turns = self.angle = 0.
        self.temp, self.fuel, self.oil = 43., 0., 0.
        self.cooked = self.stir = self.burn = self.fill = self.spill = 0.
        self.ruined = ""

    def roast(self, dt, lifted=-1):
        for i, rate in enumerate(self.rates):
            if not self.off[i] and lifted != i:
                self.heat[i][self.side[i]] += dt * rate

    def take(self, i):
        if min(self.heat[i]) >= .55:
            self.off[i] = True
        return self.off[i]

    def peel(self, strip):
        self.skin[self.pepper][self.face] |= 1 << strip

    @property
    def clean(self):
        # A strip on a charred face counts more than a narrow, lightly roasted tip.
        total = removed = 0.
        bottom = self.side[self.pepper]
        for side, mask in enumerate(self.skin[self.pepper]):
            heat = self.heat[self.pepper][bottom if side else 1-bottom]
            char = min(1., max(.1, heat-.4))
            total += sum(AREAS)*char
            removed += sum(a for i,a in enumerate(AREAS) if mask & (1<<i))*char
        return removed / total

    def advance_pepper(self):
        if self.clean < .9 or self.seeds:
            return False
        if self.pepper == COUNT - 1:
            return True
        self.pepper += 1
        self.face, self.seeds = 0, 7
        return False

    def sweep(self, radians, grind):
        self.angle += radians
        if grind:
            self.turns = min(self.fed, self.turns + abs(radians) / math.tau)
        else:
            self.stir = min(3., self.stir + abs(radians) * .85)

    @property
    def consistency(self):
        return self.oil + .12 * self.cooked

    def cook(self, dt, oil=False):
        if self.ruined:
            return
        self.oil += .16 * dt * oil
        self.stir = max(0., self.stir - dt)
        self.temp = max(20., self.temp + (min(1., self.fuel) * 7 - 2.4) * dt)
        self.fuel = max(0., self.fuel - dt)
        if self.temp > 88 or (self.temp > 60 and self.stir == 0):
            self.burn += dt * (2 if self.temp > 88 else 1)
        if self.burn >= 5:
            self.ruined = "Загорен ајвар"
        elif self.consistency > .82:
            self.ruined = "Премногу масло"
        elif self.stir and 58 <= self.temp <= 82:
            if self.consistency > .73:
                # Stirring can still emulsify a small excess before it separates.
                self.oil -= .035 * dt
            elif self.consistency >= .39:
                self.cooked = min(1., self.cooked + dt / 14)

    def pour(self, dt, inside):
        if inside:
            self.fill = min(1., self.fill + dt * .34)
        else:
            self.spill = min(1., self.spill + dt * .32)

    @property
    def quality(self):
        error = sum(min(1., max(0., abs(h-.92)-.12)) for pair in self.heat for h in pair)
        skin = sum(STRIPS-m.bit_count() for pair in self.skin for m in pair)
        return max(1, round(100 - 6*error - skin - 4*self.burn - 15*self.spill
                            - 35*abs(self.consistency-.56) - 100*abs(self.fill-.95)))

    @classmethod
    def fixture(cls, seed, stage):
        b = cls(seed)
        if stage:
            b.off = [True] * COUNT
            b.heat = [[.87, .98] for _ in b.rates]
        if stage >= 2:
            b.skin = [[(1 << STRIPS)-1]*2 for _ in b.rates]
        if stage >= 4:
            b.oil, b.cooked = .44, 1.
        if stage >= 5:
            b.fill = .95
        return b
