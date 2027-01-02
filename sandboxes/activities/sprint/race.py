"""Fixed-step drag racing. Distance is measured at each front bumper."""
from dataclasses import dataclass
from .hill import Ride, resistance

DISTANCE = 242
HZ = 120
LIMIT = 24


@dataclass(frozen=True)
class Gearbox:
    idle: int
    redline: int
    launch: tuple
    shift: tuple
    gears: tuple
    rev_rate: int


PETROL = Gearbox(900, 7000, (3300, 4600), (5700, 6550), (12., 20., 29., 39., 51.), 5000)
DIESEL = Gearbox(620, 2800, (1250, 1700), (2100, 2480), (6., 10., 15., 20., 26., 34.), 1450)


@dataclass(frozen=True)
class Truck:
    name: str
    special: str
    low: float
    high: float
    dare: str
    beaten: str


# The first three ratios favour the mixer, the remaining three favour the semi.
TRUCKS = {
    95: Truck("Шлепер", "Силен во високи брзини", .94, 1.10,
              "До Солун возам со една пауза. До тука без ниедна!",
              "Кај да го паркирам поразов? Две места ми требаат."),
    96: Truck("Цистерна", "Рамномерен потисок", 1., 1.,
              "Цистернава е празна. За изговори има место.",
              "Ти помина, јас уште се нишам на старт."),
    51: Truck("Бетонерка", "Најсилна на старт", 1.08, .9,
              "Додека смениш во втора, јас плоча ќе истурам!",
              "Ме закова за асфалтот. А бетонот кај мене!"),
    49: Truck("Пожарна", "Брзо менување", .98, .97,
              "Денес без сирена. Да видиме кој ќе се тргне прв!",
              "Добро е, само гордоста ми чади."),
}
FLEET = (0, *TRUCKS)


def record_key(kind, rival):
    return ("hill/" if kind else "")+f"{kind}/{rival}"


@dataclass(frozen=True)
class Rival:
    name: str
    kind: int
    reaction: float
    change: int
    power: float
    boost_at: int
    dare: str
    beaten: str


RIVALS = (
    Rival("Борче • Кисела Вода", 5, .52, 5250, .94, 4,
          "Ај на една трка, комшија! Ако изгубиш, те возам дома.",
          "Таксиметарот уште на старт, ти веќе на цел!"),
    Rival("Јана • Карпош", 1, .26, 5900, .97, 3,
          "До целта со двојка. Ич не чекам на постојка!",
          "Вака ни двојката по Партизанска не ме има поминато!"),
    Rival("Дуле • Аеродром", 4, .08, 6400, 1., 2,
          "За сто деведесеткава и од тераса навиваат.",
          "Ај сега објасни им на комшиите како ме мина со Југо!"),
)


def opponents(kind):
    if not kind:
        return RIVALS
    drivers = (("Миле • Ѓорче", .54, 1990, .95, 5), ("Снеже • Чаир", .32, 2170, .96, 4),
               ("Кире • Автокоманда", .25, 2430, .94, 3))
    others = [k for k in TRUCKS if k!=kind]
    return tuple(Rival(name, k, delay, rpm, power, boost, TRUCKS[k].dare, TRUCKS[k].beaten)
                 for k, (name, delay, rpm, power, boost) in zip(others, drivers))


@dataclass
class Car:
    kind: int = 0
    x: float = 0.
    speed: float = 0.
    rpm: float = 900.
    gear: int = 1
    cut: float = 0.
    spin: float = 0.
    boost: float = 0.
    used: bool = False
    clean: int = 0
    launch: str = ""
    finish: float = 0.
    ride: Ride | None = None

    @property
    def box(self):
        return DIESEL if self.kind in TRUCKS else PETROL

    @property
    def charged(self):
        return self.clean >= 2 if self.box is DIESEL else self.gear >= 2

    def start(self):
        lo, hi = self.box.launch
        if self.rpm > hi:
            self.launch, self.spin = "spin", .95
        elif self.rpm < lo:
            self.launch, self.cut = "slow", .45
        else:
            self.launch = "clean"

    def shift(self):
        if self.cut > 0 or self.spin > 0 or self.gear == len(self.box.gears) or self.speed < 3:
            return
        self.gear += 1
        lo, hi = self.box.shift
        if lo <= self.rpm <= hi:
            self.clean += 1
            self.cut = .1 if self.box is PETROL or self.kind==49 else .23
            return "clean"
        self.cut = .38 if self.box is PETROL else .56
        return "early" if self.rpm < lo else "late"

    def fire(self):
        if not self.used and self.charged and self.cut <= 0:
            self.boost, self.used = 1.65, True
            return True
        return False

    def drive(self, t, gas, power):
        dt = 1/HZ
        box = self.box
        top = box.gears[self.gear-1]
        if box is DIESEL:
            truck = TRUCKS[self.kind]
            torque = .65+.35*min(1., self.rpm/1450)
            force = (5.1-.41*(self.gear-1))*power*torque*(truck.low if self.gear<=3 else truck.high)
        else:
            torque = .57 + .43*min(1., self.rpm/4800)
            force = (7.2-.84*(self.gear-1))*power*torque
        if self.spin > 0:
            force *= .27
        if self.boost > 0:
            force += 2.6 if box is DIESEL else 4.1
        thrust = force if gas and self.cut <= 0 else 0.
        drag = .32+.00135*self.speed**2
        if box is DIESEL:
            drag += resistance(self.x)
        if self.finish:
            thrust, drag = 0., 10.
        self.speed = min(top, max(0., self.speed+(thrust-drag)*dt))
        self.rpm = max(box.idle, self.speed/top*box.redline, box.redline*.94 if self.spin > 0 else 0.)
        self.spin = max(0., self.spin-dt)
        self.cut = max(0., self.cut-dt)
        self.boost = max(0., self.boost-dt)
        self.x += self.speed*dt
        if self.ride:
            fuel = (.52+.11*thrust) if thrust else 0.
            self.ride.step(dt, self.x, self.speed, thrust, fuel)
        if not self.finish and self.x >= DISTANCE:
            self.finish = t+dt-(self.x-DISTANCE)/self.speed


class Race:
    def __init__(self, rival, kind=0):
        self.rival = rival
        self.player, self.other = Car(kind), Car(rival.kind)
        self.player.rpm = self.player.box.idle
        self.other.rpm = sum(self.other.box.launch)/2
        if kind:
            self.player.ride = Ride(kind, 2)
            self.other.ride = Ride(rival.kind, -2)
        self.key = record_key(kind, rival.kind)
        self.tick = -3*HZ
        self.fraction = 0.
        self.photo = None
        self.photo_poses = None
        self.done = False
        self.notice, self.until = "", 0.

    @property
    def time(self):
        return self.tick/HZ

    @property
    def won(self):
        return self.done and bool(self.player.finish) and self.player.finish < self.other.finish

    def say(self, event, duration=.68):
        self.notice, self.until = event, self.time+duration

    def advance(self, dt, gas, shift=False, boost=False):
        if self.done:
            return
        p, o, r = self.player, self.other, self.rival
        if self.tick >= 0 and not p.finish:
            if shift and (event := p.shift()):
                self.say(event)
            if boost and not p.used:
                self.say("boost" if p.fire() else "clutch" if p.charged else "charge" if p.kind else "wait")
        self.fraction += dt*HZ
        while self.fraction >= 1-1e-9 and not self.done:
            self.fraction -= 1
            t = self.time
            if t < 0:
                box = p.box
                p.rpm = max(box.idle, min(box.redline, p.rpm+box.rev_rate*(1 if gas else -.66)/HZ))
                if p.ride:
                    p.ride.step(1/HZ, 0., 0., 0., .72*p.rpm/box.redline if gas else 0.)
                    o.ride.step(1/HZ, 0., 0., 0., .32)
                if self.tick == -1:
                    p.start()
                    o.start()
                    self.say(p.launch, 1.25)
            else:
                if o.rpm >= r.change and not o.spin:
                    o.shift()
                if o.gear >= r.boost_at:
                    o.fire()
                p.drive(t, gas, 1.)
                o.drive(t, t >= r.reaction, r.power)
                if self.photo is None and (p.finish or o.finish):
                    # Interpolate both bumpers to the same instant, even for a sub-tick win.
                    tail = t+1/HZ-min(v for v in (p.finish, o.finish) if v)
                    self.photo = tuple(c.x-tail*c.speed for c in (p, o))
                    if p.ride:
                        self.photo_poses = tuple(c.ride.frame(x) for c, x in zip((p, o), self.photo))
                self.done = bool(p.finish and o.finish) or self.tick+1 >= LIMIT*HZ
            self.tick += 1

    def record(self, data):
        if not self.done or not self.player.finish:
            return False
        key = self.key
        book = data.setdefault("sprint", {})
        ms = round(1000*self.player.finish)
        previous = book.get(key, {})
        best = previous.get("ms", ms+1)
        book[key] = dict(ms=min(ms, best), won=self.won or previous.get("won", False))
        return ms < best
