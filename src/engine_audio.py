"""One vehicle per audible channel. Physics owns motion and launch timing."""
import math

import actors
import engine_synth as synth
import vehicles

GEARS = (.30, .48, .66, .84, 1.04)
# Older factory models without a model year in their catalogue name.
OLD_MANUAL = {0, 1, 2, 3, 4, 7, 9, 10, 11, 12, 13, 14, 15, 17, 18, 19, 21, 22, 24, 25, 27, 32, 34, 55}
RATIOS = {
    "engine_truck": (.18, .30, .44, .60, .79, 1.02),
    "engine_bus": (.24, .45, .70, 1.02),
    "engine_tractor": (.36, .65, 1.02),
    "engine_moto": (.46, 1.02),
}
CLUTCH_END = actors.CLUTCH_FLARE + actors.CLUTCH_BITE + actors.CLUTCH_SETTLE


def _ease(x):
    x = min(1., max(0., x))
    return x * x * (3 - 2 * x)


def _follow(value, target, dt, tau):
    return target + (value - target) * math.exp(-dt / tau)


class Engine:
    def __init__(self, audio, traffic=False):
        self.audio = audio
        self.traffic = traffic
        self.bus = "traffic" if traffic else "engine"
        self.active = set()
        self.car = None
        self.rpm, self.gear = 0., 1

    def _select(self, car, key, speed, now):
        self.car, self.key = car, key
        self.speed, self.time = speed, now
        self.gear, self.shift = 1, None
        self.load = self.boost = self.rpm = 0.
        self.pop_due = -1.
        self.motor = synth.PROFILES.get(key[7:])
        self.heavy = key in ("engine_bus", "engine_truck")
        name = vehicles.IDS[car.kind].lower()
        self.turbo = key in ("engine_tdi", "engine_diesel") or "turbo" in name or "gti-" in name
        self.ratios = RATIOS.get(key, GEARS)
        self.cvt = key == "engine_scooter" or "toyota-prius" in vehicles.IDS[car.kind]
        year = name.rsplit("-", 1)[-1]
        older = car.kind in OLD_MANUAL or (year.isdigit() and 1900 <= int(year) < 2000)
        self.reverse_gain = .17 if older else (.12 if self.heavy else .085)
        color = getattr(car, "color", 1)
        self.striped = vehicles.has_stripes(car.kind, color)
        self.sport = self.striped or key == "engine_v8" or car.kind in vehicles.SPORTY_KINDS
        self.seed = (car.kind * 113 + color * 37) % 101
        self.size = vehicles.sound_gain(car.kind)
        self.pneumatic = vehicles.STYLE[car.kind] in ("bus", "truck") and "iveco-daily" not in vehicles.IDS[car.kind]
        if self.pneumatic:
            self.charging, self.braking = True, False
            self.pressure = .15 + .7 * ((now * .037 + self.seed * .017) % 1)
        if self.motor:
            self.idle = self.motor.idle * (.975 + .0005 * self.seed)

    def _compressor(self, dt):
        # Audio only. Zero and one represent governor cut-in and cut-out.
        # A brake application uses air once, holding the pedal doesn't drain it.
        braking = self.car.braking
        if braking and not self.braking:
            self.pressure = max(-.35, self.pressure - .14)
        self.braking = braking
        if not self.charging:
            self.pressure -= dt * (.012 + .00007 * self.seed)
            self.charging = self.pressure <= 0
        else:
            self.pressure += dt * min(2., self.rpm / self.idle) / 17
            if self.pressure >= 1:
                self.pressure, self.charging = 1., False
                pitch = .91 + .0016 * self.seed
                self.audio.play("dryer_purge", .60 * self.volume, pitch * self.doppler, self.bus, self.pan)

    def _drive(self, speed, pedal, now, dt):
        p = self.motor
        reverse = speed < -.25 or (speed <= .8 and pedal < 0)
        demand = max(0., -pedal if reverse else pedal)
        if getattr(self.car, "braking", False):
            demand = 0.
        fr = min(1.05, abs(speed) / vehicles.PERF[self.car.kind][0])
        ct = getattr(self.car, "clutch_t", None)
        launch = ct is not None and ct < CLUTCH_END and demand > .2 and not reverse
        idle = self.idle + (12 if p.clatter else 7) * (math.sin(now * 5 + self.seed) + .47 * math.sin(now * 13))
        g = self.gear
        if reverse or self.cvt:
            g = 1
        else:
            while g < len(self.ratios) and fr > self.ratios[g - 1]:
                g += 1
            while g > 1 and fr < .86 * self.ratios[g - 2]:
                g -= 1
        cut = self.load > .55 and demand < .08
        self.bite = 0.
        if reverse or launch or self.cvt:
            self.shift = None
        elif g != self.gear and self.rpm:
            down = g < self.gear
            duration = .47 if p.clatter else (.26 if self.sport else .36)
            self.shift = (now, self.rpm, down, duration)
            cut |= not down and self.load > .55
        self.gear = g
        target = max(idle, p.shift * fr / self.ratios[g - 1])
        if reverse:
            # actors.drive caps reverse at 60% of forward speed. Give the
            # manoeuvring range a short ratio and allow clutch slip on pickup.
            u = min(1., fr / .60)
            target = idle + (p.shift - idle) * (u * (1.7 - .7 * u) + .13 * demand * (1 - u)**3)
        if self.cvt and not reverse:
            target = idle + (p.shift - idle) * min(1., .48 * fr + .67 * demand + .16 * min(1., fr * 9))
            if self.rpm:
                target = _follow(self.rpm, target, dt, .18)
        elif launch:
            # Follow the same clutch clock as actors.drive, including slow motion and pause.
            flare = idle + (p.shift - idle) * (.63 if p.clatter else .82) * demand
            bite = idle + (flare - idle) * .46
            if ct < actors.CLUTCH_FLARE:
                target = idle + (flare - idle) * _ease(ct / actors.CLUTCH_FLARE)
            elif ct < actors.CLUTCH_FLARE + actors.CLUTCH_BITE:
                target = flare + (bite - flare) * _ease((ct - actors.CLUTCH_FLARE) / actors.CLUTCH_BITE)
            else:
                target = bite + (target - bite) * _ease(1 - (CLUTCH_END - ct) / actors.CLUTCH_SETTLE)
        elif self.shift:
            start, initial, down, duration = self.shift
            t = (now - start) / duration
            blip = down and self.sport and not p.clatter
            if t < 1:
                if down and not blip:
                    initial *= 1 - .055 * _ease(t / .42)
                    blend = _ease((t - .32) / .68)
                else:
                    blend = _ease((t - .08) / (.52 if blip else .85))
                target = initial + (target - initial) * blend
                demand *= 1 - _ease(t / .16) + _ease((t - .68) / .32)
                if blip:
                    demand += .76 * _ease((t - .12) / .19) * (1 - _ease((t - .34) / .24))
            if t >= .68 and t - dt / duration < .68:
                self.bite = min(.4, abs(initial - target) / p.shift + .09)
            if t >= 1:
                self.shift = None
        elif self.rpm:
            target = _follow(self.rpm, target, dt, .045 if p.clatter else .032)
        # A weak cylinder makes the idle hunt. Wheel inertia suppresses this in gear.
        self.damage = min(1., max(0., (70 - getattr(self.car, "health", 100)) / 70))
        self.stumble = self.damage * max(0., math.sin(19 * now + self.seed) + .47 * math.sin(7 * now) - .55)
        self.rpm = max(idle, target) * (1 - .105 * self.stumble * max(0., 1 - fr * 6))
        self.load = _follow(self.load, demand, dt, .035 if demand > self.load else .076)
        if self.turbo:
            boost = self.load * min(1., max(0., (self.rpm / self.idle - 1.) * .64))
            self.boost = _follow(self.boost, boost, dt, .34 if boost > self.boost else .28)
        return cut

    def _loop(self, key, gain, pitch):
        if gain > .01 and not self.audio.muted:
            self.playing.add(key)
            self.audio.loop(key, gain, pitch * self.doppler, self.bus, self.pan)

    def _combustion(self, cut, now, night):
        key, p = self.key, self.motor
        speed = self.rpm / p.idle
        rev = min(1., max(0., (self.rpm - p.idle) / (p.shift - p.idle)))
        damage = self.damage
        opened = self.striped and night
        gain = self.volume * vehicles.ENGINE_VOLUME
        if self.striped:
            gain *= math.sqrt(vehicles.STRIPED_NIGHT_VOLUME if night else vehicles.STRIPED_VOLUME)
        gain *= 1 - .42 * self.stumble
        # Keep the low orders moving on lift. Unload the exhaust and injection detail faster.
        core = (.33 + .14 * rev + .20 * self.load) * (1 - .26 * damage)
        detail = (.075 + .17 * p.clatter + .10 * rev + self.load * (.17 + .06 * p.clatter))
        detail *= (.87 + .0026 * self.seed) * (1.24 if opened else 1.)
        if self.audio.cabin and not self.traffic:
            detail *= .72
        anchors = synth.ANCHORS[key]
        rate = self.rpm / anchors[3][1]
        if self.traffic:
            self._loop("ai_" + key, gain * core, rate)
            self._loop("ai_" + key + "_run", gain * detail, rate)
            return
        # Leave headroom for several independent stems, particularly on large vehicles.
        gain = 1.60 * gain / (gain + .78)
        self._loop(key, gain * core, rate)
        if self.speed < -.25 and not self.cvt and self.car.kind not in vehicles.BIKES:
            # Use one RPM detail loop in reverse, leaving room for both the
            # idler and the usual turbo, transmission or damage voice.
            self._loop(key + "_run", gain * detail, rate)
            v = -self.speed
            level = self.reverse_gain * _ease(v / 3) * (.63 + .37 * self.load)
            self._loop("engine_reverse", gain * level, .16 + .115 * min(v, 28.))
        else:
            i = 0
            while i < len(anchors) - 2 and self.rpm > anchors[i + 1][1]:
                i += 1
            (lo, a), (hi, b) = anchors[i:i + 2]
            theta = _ease((self.rpm - a) / (b - a)) * math.pi * .5
            self._loop(key + lo, gain * detail * math.cos(theta), self.rpm / a)
            self._loop(key + hi, gain * detail * math.sin(theta), self.rpm / b)
        if damage > .1:
            # Pitch the irregular fault with the shaft and leave room for the original motor.
            fault = "engine_knock" if damage > .6 else "engine_misfire"
            # Fade through the change of fault without opening a fifth stream.
            fade = _ease(abs(damage - .6) / .16) * _ease((damage - .1) / .14)
            level = (.24 if damage > .6 else .35) * damage * gain * fade
            self._loop(fault, level, (.66 + .33 * speed) * (.8 if p.clatter else 1.))
        elif self.heavy:
            # Output shaft follows road speed through gear changes and on overrun.
            v = abs(self.speed)
            whir = _ease(v / 5) * (.076 + .062 * self.load) * (1 - 10 * damage)
            self._loop("engine_gearbox", gain * whir, .36 + .049 * min(v, 32.))
        elif self.turbo:
            self._loop("engine_turbo", gain * .078 * self.boost * (1 - 10 * damage),
                       .68 + .59 * self.boost)
        if self.bite:
            self.audio.play("shift_bite", self.bite, .79 if p.clatter else 1., "engine")
        if opened and cut and speed > 2 and now >= self.pop_due and not p.clatter:
            self.audio.play(("exhaust_pop", "exhaust_pop_b", "exhaust_pop_c")[int(now * 13) % 3],
                            .47, .94 + .001 * self.seed, "engine")
            self.pop_due = now + .65

    def update(self, car, now, pedal=0., volume=1., pan=.5, doppler=1., night=False):
        self.playing = set()
        self.pan, self.doppler = pan, doppler
        if car is None or getattr(car, "exploded", False) or car.kind in vehicles.FLY or car.kind in vehicles.NO_MODEL:
            self.car, self.rpm, self.gear = None, 0., 1
        else:
            key = vehicles.ENGINE_SOUND[car.kind]
            speed = car.vx * math.cos(car.h) + car.vy * math.sin(car.h) if hasattr(car, "vx") else car.v
            if car is not self.car or key != self.key or not 0 <= now - self.time <= .6:
                self._select(car, key, speed, now)
            dt = max(0., now - self.time)
            if self.traffic:
                accel = (speed - self.speed) / max(.001, dt)
                pedal = min(1., max(0., .26 + .24 * accel)) if speed > .5 else 0.
            self.speed, self.time = speed, now
            self.volume = volume * self.size
            if key == "engine_cycle":
                if not self.traffic:
                    self._loop(key, min(.65, abs(speed) * .1), .6 + .16 * abs(speed))
            elif getattr(car, "fuel", 1.) <= 0:
                self.rpm, self.shift = 0., None
            elif key == "engine_ev":
                av, ap, mv, mp = synth.ev_mix(abs(speed) * 3.6, speed < -.25, car.kind not in vehicles.BIKES)
                pre = "ai_" if self.traffic else ""
                self._loop(pre + ("engine_ev_avas_rev" if speed < -.25 else "engine_ev_avas"), self.volume * av * .7, ap)
                # Regeneration has a quieter gear note than a powered pull.
                drive = max(0., -pedal if speed < -.25 else pedal)
                self._loop(pre + key, self.volume * mv * (.32 + .22 * drive), mp)
            else:
                cut = self._drive(speed, pedal, now, dt)
                if self.pneumatic:
                    self._compressor(dt)
                if not self.audio.muted:
                    self._combustion(cut, now, night)
        for key in self.active - self.playing:
            self.audio.loop(key, 0., bus=self.bus)
        self.active = self.playing
