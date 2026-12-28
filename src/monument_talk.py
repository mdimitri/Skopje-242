"""Local, unprompted conversations discovered by holding the street camera on a figure."""
import math
from pathlib import Path

from statue_lines import LINES
from statue_sites import sites

AUDIO = Path(__file__).resolve().parents[1] / "assets" / "statues"
STARE_SECONDS = 8.
PAIRS = [("goce", "dame"), ("cento", "cupovski"), ("pitu", "karev"), ("jane", "gjorce"), ("aek0", "aek1")]
for prefix, count in (("boat", 6), ("guard", 4), ("soldier", 8), ("art", 26), ("eye", 30)):
    for i in range(0, count, 2):
        PAIRS.append((prefix+str(i), prefix+str(i+1)))


def aim(world, points, cam):
    p, q = cam.position, cam.target
    if not (130 < p.x < 730 and -180 < p.z < 450):
        return None
    dx, dy, dz = q.x-p.x, q.y-p.y, q.z-p.z
    length = math.hypot(dx, dy, dz)
    if not length:
        return None
    dx, dy, dz = dx/length, dy/length, dz/length
    best, result = math.inf, None
    for key, (x, y, z) in points.items():
        a, b, c = x-p.x, y-p.y, z-p.z
        if abs(a) > 48 or abs(c) > 48:
            continue
        d = a*dx+b*dy+c*dz
        if not 1 < d < (48 if key in ("alex", "philip") else 24):
            continue
        error = math.hypot(a-d*dx, b-d*dy, c-d*dz)
        radius = 3.4 if key == "alex" else 2.4 if key == "philip" else .85
        if error > radius+d*min(.032, cam.fovy*.0006):
            continue
        score = error/d + .0004*d
        if score < best:
            best, result = score, key
    if result:
        x, _, z = points[result]
        a, c = x-p.x, z-p.z
        for u, v, s, t in world.edges_near((x+p.x)/2, (z+p.z)/2, math.hypot(a, c)/2+1):
            # Proper intersection of the sight line and a building wall.
            if ((u-p.x)*c-(v-p.z)*a)*((s-p.x)*c-(t-p.z)*a) < 0:
                if ((p.x-u)*(t-v)-(p.z-v)*(s-u))*((x-u)*(t-v)-(z-v)*(s-u)) < 0:
                    return None
    return result


class Encounter:
    def __init__(self, world):
        self.world = world
        self.points = sites(world)
        self.visits = {}
        self.family = None
        self.returned = False
        self.target = self.held_key = self.sound = self.line = None
        self.held = self.remaining = 0.
        self.queue = []
        self.duck = 1.

    def script(self, key, wanted):
        n = self.visits.get(key, 0)
        self.visits[key] = n+1
        if key in ("alex", "philip"):
            previous = self.family
            self.family = key
            if key == "philip" and previous == "alex":
                return [(key, 3 if not self.returned else 4)]
            if key == "alex" and previous == "philip":
                self.returned = True
                return [(key, 4)]
            if key == "alex":
                return [(key, 3)] if n % 2 else [(key, 1), (key, 2)]
        if key == "samuil" and self.visits.get("justinian") and not n:
            return [(key, 3), ("justinian", 2)]
        if key == "justinian" and wanted:
            return [(key, 3)]
        if key in ("cyril", "methodius"):
            met_both = self.visits.get("cyril") and self.visits.get("methodius")
            if (not n and not met_both) or (n > 0 and n % 2 == 0):
                return [(key, 1)]
            return [("cyril", 2), ("methodius", 2), ("cyril", 3), ("methodius", 3)]
        for a, b in PAIRS:
            if key in (a, b):
                if a in self.points and b in self.points and (n % 2 or (not n and self.visits.get(b if key == a else a))):
                    return [(a, 2), (b, 2)]
                return [(key, 1)]
        return [(key, 1+n % 2)]

    def release(self):
        if self.sound is not None:
            import pyray as rl
            rl.stop_sound(self.sound)
            rl.unload_sound(self.sound)
            self.sound = None
        self.line = None
        self.remaining = 0.

    def reset(self, aud):
        self.release()
        self.target = self.held_key = None
        self.queue.clear()
        self.held = 0.
        if self.duck < 1:
            aud.set_duck(1.)
            self.duck = 1.

    @property
    def stare_progress(self):
        if self.held < STARE_SECONDS:
            return self.held / STARE_SECONDS
        return 1. if self.queue and not self.line else 0.

    def tick(self, dt, cam, aud, busy, wanted):
        if cam is None or busy:
            self.reset(aud)
            return
        key = aim(self.world, self.points, cam)
        self.target = key
        if key is None and 0 < self.held < STARE_SECONDS:
            # Keep partial progress on the same statue while the camera drifts.
            self.held = max(0., self.held - min(dt, .1) * .5)
        elif key != self.held_key:
            self.held_key, self.held = key, 0.
            self.queue.clear()
        if self.sound is not None:
            import pyray as rl
            rl.set_sound_volume(self.sound, 0. if aud.muted else aud.master*aud.bus["speech"])
        self.remaining -= dt
        if self.line and self.remaining <= 0:
            self.release()
        if key and self.held < STARE_SECONDS:
            self.held += min(dt, .1)
            if self.held >= STARE_SECONDS:
                self.queue = self.script(key, wanted)
        if self.queue and not self.line and not aud.speaking():
            self.line = self.queue.pop(0)
            who, i = self.line
            self.remaining = max(2., len(LINES[who][i])/12.)
            if aud.ok and not aud.dry and not aud.muted:
                import pyray as rl
                path = AUDIO / f"{who}_{i}.ogg"
                if path.exists():
                    sound = rl.load_sound(str(path))
                    if sound.frameCount:
                        self.sound = sound
                        rl.set_sound_volume(sound, aud.master*aud.bus["speech"])
                        rl.play_sound(sound)
                        self.remaining = sound.frameCount / sound.stream.sampleRate
        # Fade the street out in the last second of the stare, then restore it.
        audible = aud.master*aud.bus["speech"] > 0 and not aud.muted
        goal = .18 if audible and (self.line or self.queue or (key and STARE_SECONDS-1 < self.held < STARE_SECONDS)) else 1.
        if self.duck != goal:
            self.duck += max(-dt, min(dt, goal-self.duck))
            aud.set_duck(self.duck)

    def draw(self, w, h):
        if not self.line:
            return
        import font
        import pyray as rl
        who, i = self.line
        size = max(16, min(28, h//36))
        rows = [LINES[who][0]] + font.wrap(LINES[who][i], size, int(w*.68))
        y = int(h*.81)-len(rows)*(size+5)
        for j, row in enumerate(rows):
            x = (w-font.measure_text(row, size))//2
            rl.draw_rectangle(x-9, y-2, w-2*x+18, size+5, rl.Color(8, 10, 18, 194))
            font.draw_text(row, x, y, size, rl.Color(255, 222, 155, 255) if not j else rl.WHITE)
            y += size+5
