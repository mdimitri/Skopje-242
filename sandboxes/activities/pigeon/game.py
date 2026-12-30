"""Гулаб: choose a neighbourhood, wake up on a random Ultra roof there and roam. main.py calls Roam.frame instead of its own frame."""
import json
import math
import random
import traceback
from functools import lru_cache
from types import SimpleNamespace

import numpy as np
import pyray as rl

import font
from sandboxes.runtime import manager
from sandboxes.runtime.manager import GOLD, INK, MILK, PAPER, RED, Canvas, text

from .beak import Beak
from .bird import ASSETS, D2R, SOUNDS, Bird, clamp, ss, turn
from .perches import Perches
from .player import Player
from .solids import Solids
from .vision import Vision

HOODS = json.loads((ASSETS / "hoods.json").read_text("utf8"))     # neighbourhoods with Ultra roofs, tools/pigeon_hoods.py
BIRDS = json.loads((ASSETS / "birds.json").read_text("utf8"))
GESTURES = {rl.KEY_ONE: "peck", rl.KEY_TWO: "coo", rl.KEY_THREE: "ruffle-and-shake", rl.KEY_FOUR: "stretch-left-wing-and-leg",
            rl.KEY_FIVE: "bow-and-coo", rl.KEY_SIX: "preen-left-wing", rl.KEY_SEVEN: "poop", rl.KEY_EIGHT: "scratch-head", rl.KEY_NINE: "yawn"}
HELP = (("Глувче", "глава и поглед"), ("W A S D", "одење, лет, нишање на тенко место"), ("Space", "скок / држи 1 с за лет"), ("Shift", "трчање / нуркање"), ("S", "кочење и слетување"), ("Слетај", "гледај половина секунда во место и гулабот сам слетува"),
        ("F", "лебдење"), ("Q E X Z", "буре, салто, вител"), ("Alt", "слободен поглед"), ("1 – 9", "колвање, гугање, чистење…"), ("B", "друг вид очи"),
        ("C", "поглед: очи, одзади, слободно околу гулабот, одозгора"), ("H", "помош"), ("O", "подесувања"), ("Esc", "пауза и мени"))
EYES, CHASE, ORBIT, TOP = range(4)


# ------------------------------------------------------------------ choosing
def choose(music=None, aud=None, volume=0., back="Назад"):
    """The neighbourhood cards. Returns (hood, bird, name), None to go back or False when the window closes."""
    rng = random.Random()
    pictures, scroll, aim, sel, first = {}, 0., 0., 0, True
    cards = [None]+list(range(len(HOODS)))                       # None: surprise me
    cols, cw, ch, x0, y0 = 6, 190, 146, 50, 196
    rows = math.ceil(len(cards)/cols)
    end = max(0, rows*ch-(720-y0-14))

    def picture(path):
        if path not in pictures:
            t = pictures[path] = rl.load_texture(str(path))
            rl.gen_texture_mipmaps(rl.ffi.addressof(t))
            rl.set_texture_filter(t, rl.TEXTURE_FILTER_TRILINEAR)
        return pictures[path]

    def show(t, x, y, w, h, tint=rl.WHITE):
        k = min(t.width/w, t.height/h)
        rl.draw_texture_pro(t, (t.width/2-w*k/2, t.height/2-h*k/2, w*k, h*k), (x, y, w, h), (0, 0), 0, tint)

    def pick_bird():
        b = rng.randrange(len(BIRDS))
        return b, rng.choice(BIRDS[b]["names"])
    bird, name = pick_bird()
    try:
        while not rl.window_should_close():
            if music:
                music.update()
            if aud:
                aud.update(paused=True)
                aud.reap()
            ui = Canvas()
            if first:
                ui.click = False
            step = rl.is_key_pressed(rl.KEY_RIGHT)-rl.is_key_pressed(rl.KEY_LEFT)+cols*(rl.is_key_pressed(rl.KEY_DOWN)-rl.is_key_pressed(rl.KEY_UP))
            if step:
                sel = clamp(sel+step, 0, len(cards)-1)
                aim = clamp(aim, (sel//cols+1)*ch-(720-y0-14), sel//cols*ch)
            aim = clamp(aim-rl.get_mouse_wheel_move()*90, 0, end)
            scroll += (aim-scroll)*(1-math.exp(-14*rl.get_frame_time()))
            chosen = not first and rl.is_key_pressed(rl.KEY_ENTER)
            leave = not first and rl.is_key_pressed(rl.KEY_ESCAPE)
            rl.begin_drawing()
            rl.clear_background(INK)
            rl.begin_mode_2d(ui.camera)
            try:
                rl.draw_rectangle_gradient_v(-2000, -720, 5280, 2160, (23, 45, 40, 255), INK)
                moved = rl.get_mouse_delta()
                for i, h in enumerate(cards):
                    x, y = x0+i % cols*(cw+8), y0+i//cols*ch-scroll
                    if y > 720 or y < y0-ch:
                        continue
                    hot = ui.y > y0-8 and ui.hit(x, y, cw, ch-10)
                    if hot and (moved.x or moved.y or ui.click):
                        sel = i
                    if hot and ui.click:
                        chosen = True
                    if h is None:
                        rl.draw_rectangle_gradient_v(x, int(y), cw, ch-10, RED, (96, 30, 60, 255))
                        text("?", x+cw/2, y+4, 84, GOLD, "cond", 0, True)
                        label = "Изненади ме!"
                    else:
                        show(picture(ASSETS / "hoods" / f"{h:02d}.jpg"), x, y, cw, ch-10)
                        label = HOODS[h]["name"]
                    rl.draw_rectangle_gradient_v(x, int(y+ch-58), cw, 48, rl.BLANK, (10, 12, 14, 235))
                    text(label, x+cw/2, y+ch-36, 18, GOLD if i == sel else MILK, True, cw-14, True)
                    if i == sel:
                        rl.draw_rectangle_lines_ex((x-2, y-2, cw+4, ch-6), 3, GOLD)
                rl.draw_rectangle_gradient_v(-2000, -720, 5280, 720+y0-8, INK, (23, 45, 40, 255))
                text("ГУЛАБ", x0, 18, 74, MILK, "cond")
                text("Од кој покрив полетуваш денес?", x0+2, 100, 24, GOLD, True, 520)
                text("Стрелки или глувче, Enter за полетување", x0+2, 134, 17, PAPER, False, 520)
                show(picture(ASSETS / f"{bird:02d}.jpg"), 640, 16, 208, 156)
                text(name, 866, 26, 25, MILK, True, 366)
                text(BIRDS[bird]["class"], 866, 60, 18, GOLD, False, 366)
                if ui.button(866, 122, 176, 46, "Друг гулаб") or rl.is_key_pressed(rl.KEY_R):
                    bird, name = pick_bird()
                if ui.button(1054, 122, 176, 46, back, RED):
                    leave = True
                if end:
                    rl.draw_rectangle_rounded((1246, y0+scroll/end*(510-90), 6, 90), 1, 4, GOLD)
            finally:
                rl.end_mode_2d()
                rl.end_drawing()
                first = False
            if leave:
                return None
            if chosen:
                h = cards[sel]
                return (rng.randrange(len(HOODS)) if h is None else h), bird, name
        return False
    finally:
        for t in pictures.values():
            rl.unload_texture(t)
        font.clear_latch()


# ------------------------------------------------------------------ what the bird can stand on
class City:
    """Heights in metres. Ultra roofs, balconies and ledges come from the drawn triangles."""
    def __init__(self, world):
        self.w = world
        self.near = {}
        for i, asset in world.ultra_roofs.items():
            ring = np.array(world.buildings[i]["ring"])
            (x0, y0), (x1, y1) = ring.min(0)-2, ring.max(0)+2
            for a in range(int(x0//8), int(x1//8)+1):
                for b in range(int(y0//8), int(y1//8)+1):
                    self.near.setdefault((a, b), []).append((asset, (x0, y0, x1, y1), i))
        self.levels = lru_cache(20000)(self._levels)

    def _levels(self, i, x, z):
        """Every up or down facing surface of an Ultra building above a point given in 5 cm steps, lowest first."""
        import firestairs
        path, (offset, count), base, _, dx, dz = self.w.ultra_roofs[i]
        x, z = x*.05-dx, z*.05-dz
        a, u, v, det = firestairs._patch(path, offset, count, 2*math.floor(x/2), 2*math.floor(z/2))
        px, pz = x-a[:, 0], z-a[:, 2]
        s, t = (px*v[:, 2]-pz*v[:, 0])/det, (pz*u[:, 0]-px*u[:, 2])/det
        hit = (s >= -1e-6) & (t >= -1e-6) & (s+t <= 1.000001)
        return tuple(np.sort(base+(a[:, 1]+s*u[:, 1]+t*v[:, 1])[hit]).tolist())

    def ultra(self, x, z, y):
        """(building, levels) of the Ultra models at a point; from well above only the roof's top is worth knowing."""
        for asset, (x0, z0, x1, z1), i in self.near.get((int(x//8), int(z//8)), ()):
            if x0 <= x <= x1 and z0 <= z <= z1 and y < asset[3]+8:
                yield i, self.levels(i, round(x*20), round(z*20))

    def floor(self, x, z, top):
        """Highest surface at (x, z) that is not above `top`."""
        w = self.w
        best = w.ground_y(x, z)
        d = w.deck_h(x, z)
        if d is not None and best < d <= top:
            best = d
        h = w.plat_h(x, z, top-.7)
        if h is not None and h > best:
            best = h
        for _, levels in self.ultra(x, z, top):
            for h in reversed(levels):
                if h <= top:
                    best = max(best, h)
                    break
        return best

    def wall(self, x, z, top):
        """Is (x, z) inside a building, or under the ground, for feet at `top`?"""
        w = self.w
        return w.ground_y(x, z) > top or w.plat_wall(x, z, top-.7)

    def open(self, x, y, z, heading):
        """Under the open sky, free to look and fly ahead, and not down in a light shaft."""
        def top(a, r):
            return self.floor(x+math.cos(a)*r, z-math.sin(a)*r, 1e4)-y
        if top(0, 0) > .05 or self.wall(x, z, y+.2) or any(top(heading, r) > .35 for r in (.4, .8, 1.5, 3, 5, 8)):
            return False
        return sum(max(top(heading+i*math.pi/4, r) for r in (.7, 1.6, 3.5)) > 1.2 for i in range(1, 8)) <= 3

    def roofs(self, hood):
        """Ultra buildings of a neighbourhood."""
        if not hasattr(self, "by_hood"):
            import places
            find = places.Places(self.w)
            self.by_hood = {}
            for i in self.w.ultra_roofs:
                ring = np.array(self.w.buildings[i]["ring"])
                self.by_hood.setdefault(find.where(*ring.mean(0)), []).append(i)
        return self.by_hood.get(hood) or list(self.w.ultra_roofs)

    def perch(self, hood, rng):
        """A flat spot near the edge of a random Ultra roof: x, y, z and the heading that looks out over the street."""
        w = self.w
        names = self.roofs(hood)
        for i in rng.sample(names, len(names)):
            asset, ring = w.ultra_roofs[i], np.array(w.buildings[i]["ring"])
            lo, hi = ring.min(0), ring.max(0)
            a, b = ring, np.roll(ring, -1, 0)
            spots = []
            for _ in range(90):
                x, z = (rng.uniform(lo[k], hi[k]) for k in (0, 1))
                if not w._in_ring(x, z, w.buildings[i]["ring"]):
                    continue
                k = np.clip((((x, z)-a)*(b-a)).sum(1)/np.maximum(((b-a)**2).sum(1), 1e-9), 0, 1)
                out = a+(b-a)*k[:, None]-(x, z)
                d = np.hypot(*out.T)
                j = int(d.argmin())
                h = [(self.levels(i, round((x+p)*20), round((z+q)*20)) or (0,))[-1] for p, q in ((0, 0), (.3, 0), (-.3, 0), (0, .3), (0, -.3))]
                if h[0] < asset[2]+.55*(asset[3]-asset[2]) or h[0] < w.ground_y(x, z)+3:
                    continue
                score = 6*(max(h)-min(h))+abs(d[j]-.9)
                if score < 2.5:
                    spots.append((score, x, h[0], z, math.atan2(-out[j][1], out[j][0])))
            for _, x, y, z, heading in sorted(spots)[:12]:
                if self.open(x, y, z, heading):
                    return x, y, z, heading
        x, z = w.walk_spawn[:2]
        return x, w.ground_y(x, z), z, 0.


# ------------------------------------------------------------------ roaming
class Roam:
    """c: the parts of main.py that a frame needs."""
    def __init__(self, c, hood, bird, name, seed=None, home=None):
        """home: (x, y) of the flock when the player joined it in the city; leaving then gives them their body back."""
        self.c, self.rng, self.home, self.quit = c, random.Random(seed), home, False
        w = c.sim.walker
        self.body = {k: getattr(w, k) for k in ("x", "y", "az", "z", "h", "lx", "ly", "health", "vx", "vy")} if home else None
        self.vision, self.above = Vision(), 9.
        self.city, self.solids, self.ride, self.low = City(c.world), Solids(c.world), None, 1.
        self.perches = Perches(c.world)
        self.bird, self.next, self.leave, self.view = None, None, False, EYES
        self.back, self.help_t, self.time, self.fov, self.jump_fov, self.was = 95., 22., 0., 78., True, "ground"
        self.drops, self.splats, self.sounds, self.high = [], [], {}, False
        if not c.aud.muted:
            for f in sorted((ASSETS / "sounds").glob("*.wav")):
                self.sounds.setdefault(f.stem.rstrip("0123456789"), []).append(rl.load_sound(str(f)))
        wind = ASSETS / "sounds" / "wind.ogg"
        self.wind, self.gust = None, 0.
        if not c.aud.muted and wind.is_file():
            self.wind = rl.load_music_stream(str(wind))
            self.wind.looping = True
            rl.set_music_volume(self.wind, 0.)
            rl.play_music_stream(self.wind)
        self.help, self.orbit, self.paused, self.shot = HELP, [0., 0.], False, None
        self.start(hood, bird, name)

    def start(self, hood, bird, name):
        self.hood, self.name = hood, name
        if self.bird is None or self.index != bird:
            if self.bird:
                self.bird.close()
                self.beak.close()
            self.index, self.bird = bird, Bird(bird)
            self.beak = Beak(self.bird.horn)
            self.bird.upload()
        k = self.k = self.bird.size/100
        city = self.city
        self.ride = None

        def magnet(x, z, y):
            m = self.solids.magnet(x*k, z*k, y*k)
            return m and (m[0]/k, m[1]/k)

        def perches(x, z):
            q = self.perches.near(x*k, z*k).copy()
            q[:, :3] /= k
            return q
        self.p = Player(self.bird.meta, lambda x, z, y: self.floor(x*k, z*k, y*k)[0]/k, lambda x, z, y: self.wall(x*k, z*k, y*k+.16),
                        lambda x, z, y: city.w.wet(x*k, z*k, y*k), ((city.w.hx-12)/k, (city.w.hy-12)/k), magnet, self.rng, perches)
        if self.home:
            x, z = self.home
            y, heading = city.floor(x, z, city.w.ground_y(x, z)+1.5), self.rng.uniform(-math.pi, math.pi)
            import places
            self.place = places.Places(city.w).where(x, z) or ""
        else:
            self.place = HOODS[hood]["name"]
            x, y, z, heading = city.perch(self.place, self.rng)
        self.p.place(x/k, y/k, z/k, heading)
        self.solids.update(self.c.sim, x, z)
        self.bird.fresh = True
        self.cover, self.cover_t = None if self.home else rl.load_texture(str(ASSETS / "hoods" / f"{hood:02d}.jpg")), 0.
        self.drops.clear()
        self.splats.clear()
        rl.disable_cursor()
        self.skip_mouse = 2

    def floor(self, x, z, top):
        """(height, thing) underfoot: the city, or something that stands or drives on it."""
        y = float(self.city.floor(x, z, top))
        p = self.p
        h, thing = self.solids.floor(x, z, top, p.mode != "ground" or p.landT < 1.2)
        return (h, thing) if h > y else (y, None)

    def wall(self, x, z, y):
        return self.city.wall(x, z, y) or self.solids.wall(x, z, y)

    def close(self):
        from render import Frustum
        self.bird.close()
        self.beak.close()
        if self.wind:
            rl.stop_music_stream(self.wind)
            rl.unload_music_stream(self.wind)
        for s in self.sounds.values():
            for q in s:
                rl.unload_sound(q)
        if self.cover:
            rl.unload_texture(self.cover)
        self.vision.close()
        self.c.present.warp, self.c.present.detail = None, 1.
        self.c.aud.loop("amb_wind_high", 0.)
        self.c.renderer.heli_view, self.c.renderer.mesh_rect = False, None
        Frustum.lod_k = self.c.streamer.tree_k = 1.
        w = self.c.sim.walker
        w.hidden = False
        for k, v in (self.body or {}).items():
            setattr(w, k, v)
        rl.enable_cursor()

    def play(self, name, vol=1., pitch=1.):
        if name in self.sounds:
            takes = self.sounds[name]
            i = self.rng.randrange(max(1, len(takes)-1))         # never the same take twice in a row
            s = takes.pop(i)
            takes.append(s)
            rl.set_sound_volume(s, clamp(vol*self.c.cfg.get("pigeon_voice", 1.)*self.c.aud.master*self.c.aud.bus["sfx"]))
            rl.set_sound_pitch(s, pitch*self.rng.uniform(.97, 1.03))
            rl.play_sound(s)

    def keys(self):
        down, hit = rl.is_key_down, rl.is_key_pressed
        i = {"fwd": down(rl.KEY_W) or down(rl.KEY_UP), "back": down(rl.KEY_S) or down(rl.KEY_DOWN), "left": down(rl.KEY_A) or down(rl.KEY_LEFT),
             "right": down(rl.KEY_D) or down(rl.KEY_RIGHT), "up": down(rl.KEY_SPACE), "tap": hit(rl.KEY_SPACE), "fast": down(rl.KEY_LEFT_SHIFT) or down(rl.KEY_RIGHT_SHIFT),
             "hover": down(rl.KEY_F), "rollL": down(rl.KEY_Q), "rollR": down(rl.KEY_E), "tumble": down(rl.KEY_X), "spin": down(rl.KEY_Z),
             "free": down(rl.KEY_LEFT_ALT) or rl.is_mouse_button_down(1)}
        i = {k: int(v) for k, v in i.items()}
        d, k = rl.get_mouse_delta(), .13*self.c.cfg["mouse_sens"]
        if self.skip_mouse:
            self.skip_mouse -= 1
            k = 0
        i["yaw"], i["pitch"] = -d.x*k, -d.y*k
        if self.view == ORBIT:                                   # the mouse only turns the camera: the bird goes by its keys and evens out by itself
            self.orbit = [self.orbit[0]+i["yaw"], clamp(self.orbit[1]+i["pitch"], -80, 60)]
            i["yaw"] = i["pitch"] = 0
            if self.p.aim is None:
                e = math.exp(-3*rl.get_frame_time())
                self.p.yaw *= e
                self.p.pitch = 28*i["up"]*(1-e)+self.p.pitch*e
        for key, name in GESTURES.items():
            if hit(key) or (name == "peck" and rl.is_mouse_button_pressed(0)):
                self.gesture(name)
        if hit(rl.KEY_C):
            self.view = (self.view+1) % 4
            if self.view == ORBIT:
                self.orbit = [self.p.heading/D2R+self.p.yaw, self.p.pitch*.8]
        if hit(rl.KEY_B) and self.view == EYES:
            self.vision.step()
        if hit(rl.KEY_H):
            self.help_t = 0 if self.help_t > 0 else 1e9
        zoom = 1-.1*rl.get_mouse_wheel_move()
        if self.view == TOP:
            self.above = clamp(self.above*zoom, 3, 60)
        else:
            self.back = clamp(self.back*zoom, 45, 400)
        return i

    def gesture(self, name):
        p = self.p
        if (p.mode == "ground" or name == "poop" or p.mode == "perch" and name != "stretch-left-wing-and-leg") and not any(o[0] == name for o in p.over):
            p.play(name)

    def update(self, dt, inp):
        p, k = self.p, self.k
        was, before = {o[0]: o[1] for o in p.over}, p.mode
        fall, fast = p.vy, p.v
        pose = p.update(dt, inp)
        self.dust(before, fall, fast)
        # what is heard comes from the motion and from the gestures' own cues
        for s in p.heard:
            self.play(*s)
        p.heard.clear()
        for name, t in p.over:
            for e in SOUNDS.get(name, ()):
                if was.get(name, 0) <= e["t"] < t:
                    self.play(e["n"], e.get("g", 1), e.get("p", 1))
            if name == "poop" and was.get(name, 0) < .55 <= t:
                h, v = p.heading, p.v*math.cos(p.gamma*D2R) if p.mode not in ("ground", "perch") else 0
                x, _, z = p.world(-9, 0)
                self.drops.append([x*k, (p.y+6)*k, z*k, math.cos(h)*v*k, p.vy*k if p.mode != "ground" else 0, -math.sin(h)*v*k])
        for d in self.drops:
            d[4] -= 9.81*dt
            for i in range(3):
                d[i] += d[i+3]*dt
            y, thing = self.floor(d[0], d[2], d[1]-min(0, d[4]*dt)+.05)
            if d[1] <= y:
                if not thing:
                    self.splats = self.splats[-40:]+[(d[0], y, d[2], .009+.002*min(8, -d[4]))]
                self.play("splat", .8)
                d[1] = -1e9
        self.drops = [d for d in self.drops if d[1] > -1e8]
        self.low += ((p.mode != "air")-self.low)*(1-math.exp(-4*dt))
        self.bird.set_pose(pose, self.c.cfg.get("pigeon_feet", 10.4)*self.low*(.35 if p.mode == "perch" and not p.rail else 1.), self.c.cfg.get("pigeon_legs", .32))
        self.pose = pose

    def dust(self, before, fall, fast):
        """The wings blow dust off the ground: a cloud at take-off and landing, a little with every beat close to it."""
        p, k, now = self.p, self.k, self.p.mode
        down, up = ("ground", "perch"), ("ground", "jump", "perch")
        h = (p.y-p.ground_y)*k
        if now in down and before not in down:
            power, n = .45+.5*clamp((abs(fall)+.3*fast)/300), 30
        elif before in up and now == "air" or before == "ground" and now == "jump":
            power, n = (1., 34) if now == "air" else (.6, 16)
        elif now in ("air", "jump", "land") and h < 1.3 and any(s[0] == "flap" for s in p.heard):
            power, n = .75*(1-h/1.3), 4
        else:
            return
        w, x, z, y = self.city.w, p.x*k, p.z*k, (p.y-.3 if now == "perch" else p.ground_y)*k
        wet = 1-ss(.15, .6, self.c.wx.wetness)
        if now == "perch" or before == "perch":
            power, n = power*.5, 5
        n = round(n*wet)
        if not n or p.wet(p.x, p.z, p.ground_y):
            return
        ground = y < w.ground_y(x, z)+.4
        col = (176, 170, 160) if not ground else (156, 151, 144) if w.surface(x, z) == 3 else (170, 150, 120)
        v = p.v*k*.12
        self.c.particles.dust(x, z, y, col, power, n, math.cos(p.heading)*v, -math.sin(p.heading)*v)

    def carry(self, dt):
        """The city has moved: a bird on a roof, on a train or on somebody's head goes along, and a bird in the way is pushed aside."""
        p, k, ride = self.p, self.k, self.ride
        if p.mode in ("grab", "perch"):                          # nothing down there reaches it
            self.ride, self.was = None, "air"
            return
        now = ride and self.solids.again(ride)
        if now and p.mode != "air":
            f = ss(0, .5, p.ld["t"]) if p.mode == "land" else 1.
            a, b = ride.local(p.x*k, p.z*k)
            x, z = now.world(a, b)
            turn_ = math.remainder(now.h-ride.h, math.tau)*f
            p.carry(p.x, p.z, p.x+(x/k-p.x)*f, p.z+(z/k-p.z)*f, turn_, (now.y-ride.y)/k*f if abs(now.y-ride.y) < 1 else 0.)
        elif ride and p.mode == "air" and self.was != "air":     # off it with the speed it had
            p.v = min(p.v+max(0., ride.v*math.cos(ride.h+p.heading))/k, 2600)
        x, z, y = p.x*k, p.z*k, p.y*k
        if p.mode in ("ground", "land"):
            h, thing = self.floor(x, z, y+.2)
            self.ride = thing if thing and (p.mode == "land" or y-h < .3) else None
        elif p.mode == "air":
            self.ride = None
        elif self.ride:
            self.ride = now
        self.was = p.mode
        car = None if self.ride else self.solids.hit(x, z, y+.08)
        if car:
            a, b = car.local(x, z)
            m = car.map
            lo, hi, l, r = (m[1], m[1]+m[0].shape[0]*m[3], m[2], m[2]+m[0].shape[1]*m[3]) if m else (-car.l, car.l, -car.w, car.w)
            _, a, b = min((a-lo+1, lo-.15, b), (hi-a+1, hi+.15, b), (b-l, a, l-.15), (r-b, a, r+.15))     # rather aside than on ahead
            u, v = car.world(a, b)
            if not self.city.wall(u, v, y+.16):
                p.heading = math.atan2(-(v-z), u-x)
                p.x, p.z = u/k, v/k
            self.play("clap", .8)
            self.play("alarm", .8)
            if p.mode != "air":
                p.take_off()
                p.lift = 260
                p.smooth.want = True
            p.v = max(180., p.v*.4)

    def camera(self, dt):
        p, k, rig = self.p, self.k, self.bird.rig
        yaw, view = p.heading+p.yaw*D2R, p.view or [0, 0]
        up = self.bird.meta["extraLeg"]

        def at(q):
            x, _, z = p.world(q[0], q[2])
            return np.array((x, p.y+q[1]+up, z))
        wide, p.tilt = None, 0.
        if self.view == TOP:
            t = np.array((p.x, p.y+8, p.z))
            look, eye, near = t, t+(0, self.above/k, 0), .3
            top = np.array((math.cos(p.heading), 0, -math.sin(p.heading)))
        elif self.view in (CHASE, ORBIT):
            a, b = (yaw, clamp(p.pitch*.8, -70, 60)) if self.view == CHASE else (self.orbit[0]*D2R, self.orbit[1])
            q = turn((0, 1, 0), a-math.pi/2) @ turn((1, 0, 0), b*D2R)
            t = np.array((p.x, p.y+15, p.z))
            eye = t
            for n in range(1, 13):                               # stop in front of a wall behind the bird
                e = t+q[:, 2]*self.back*n/12+(0, n, 0)
                e[1] = max(e[1], self.floor(e[0]*k, e[2]*k, e[1]*k+.6)[0]/k+4)
                if self.wall(e[0]*k, e[2]*k, e[1]*k):
                    break
                eye = e
            if eye is t:
                eye = t+(0, 25, 0)-q[:, 2]*4
            look, top, near = t, np.array((0., 1, 0)), .12
        else:
            head, sway = at(rig.P[rig.id["head"]]), self.c.cfg.get("pigeon_sway", 1.)
            if p.mode in ("ground", "perch"):                    # half of the head bob reaches the eyes
                x, y, _ = self.pose["H"]
                head = at((p.hx, y, 0))*(1-.5*sway)+head*.5*sway
            # the eyes rest a little below the horizon, less so in the air or when the bird looks up or straight down
            low, g, air = self.low, p.glance, self.c.cfg.get("pigeon_tilt_air", .45)
            tilt = self.c.cfg.get("pigeon_tilt", -24.)*(air+(1-air)*low)*(1-ss(25, 75, abs(p.pitch)))
            p.tilt = tilt
            m = (.4*low+.15)*sway*(p.aim is None)
            q = turn((0, 1, 0), yaw+g[0]*m*D2R-math.pi/2) @ turn((1, 0, 0), (p.pitch+tilt+g[1]*m+view[1])*D2R) @ turn((0, 0, 1), -view[0]*D2R)
            # on foot the eyes sit further back and higher than on the real head, and they never dip into the body
            tall = low*ss(9, 17, self.pose["H"][1])
            x, y, z = p.local(head[0], head[2])[0]+1.2-3.3*tall+self.c.cfg.get("pigeon_eye_x", 0.), head[1]-p.y-up+1.5+2.2*tall+6*ss(60, 150, abs(p.yaw))+self.c.cfg.get("pigeon_eye", 0.), p.local(head[0], head[2])[1]
            body, r = rig.P[rig.id["body"]], rig.R[rig.id["body"]]
            v = ((x, y, z)-body) @ r
            d = math.sqrt(((v/(15., 13., 12.))**2).sum())
            x, y, z = r @ (v/clamp(d, .05, 1))+body
            eye = at((x, y, z))
            look, top = eye-q[:, 2]*100, q[:, 1]
            near, wide = .03, self.vision.fov(self.c.present)
            self.eyes = eye*k, q
        if wide:
            self.fov, self.jump_fov = wide, True                                      # the lens has to fit the shader exactly
        else:
            fov = 45 if self.view != EYES else clamp((78+14*ss(900, 3000, p.v))*self.c.cfg.get("pigeon_fov", 1.), 30, 125)
            self.fov = fov if self.jump_fov else self.fov+(fov-self.fov)*(1-math.exp(-6*dt))
            self.jump_fov = False
        V = rl.Vector3
        cam = self.cam = rl.Camera3D(V(*(eye*k)), V(*(look*k)), V(*top), self.fov, rl.CAMERA_PERSPECTIVE)
        return cam, near

    def draw(self, renderer):
        """Called by the renderer inside its 3D pass."""
        p, k = self.p, self.k
        r = turn((0, 1, 0), p.heading)*k
        x, y, z = p.x*k, (p.y+self.bird.meta["extraLeg"])*k, p.z*k
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = r, (x, y, z)
        shadow = None
        sx, sz, strength = getattr(renderer, "_sh_k", (0, 0, 0))
        floor = p.ground_y*k+.012
        h = p.y*k+.012-floor
        if strength > 0 and h < 5:
            s = np.array(((1, sx, 0, -sx*floor), (0, 0, 0, floor), (0, sz, 1, -sz*floor), (0, 0, 0, 1)))
            shadow = rl.Matrix(*(s @ m).ravel().tolist()), 110*strength*(1-h/5)
        self.bird.draw(renderer.motion, rl.Matrix(*m.ravel().tolist()), shadow, self.view == EYES)
        beak = self.c.cfg.get("pigeon_beak", 1.)
        if self.view == EYES and beak > .05:
            self.beak.draw(renderer.motion, *self.eyes, k, .03, self.vision.bottom(self.fov, self.jump_fov), beak, self.c.cfg.get("pigeon_beak_y", .67))
        for x, y, z, *_ in self.drops:
            rl.draw_sphere((x, y, z), .006, rl.RAYWHITE)
        for i, (x, y, z, r) in enumerate(self.splats):
            for a, b, q in ((0, 0, 1), (1.1, .3, .5), (-.6, 1, .45), (-.5, -1.1, .4)):
                rl.draw_cylinder((x+a*r, y+.003+.0003*(i % 5), z+b*r), r*q, r*q, .001, 10, rl.Color(240, 239, 230, 255))

    def frame(self, sw, sh, dt):
        c, sim, p, k = self.c, self.c.sim, self.p, self.k
        r, cfg, wx = c.renderer, c.cfg, c.wx
        self.time += dt
        self.cover_t += dt
        p.magnetism = cfg.get("pigeon_snap", 1.)
        p.lively, p.lean = cfg.get("pigeon_fidget", 1.), cfg.get("pigeon_roll", 1.)
        if rl.is_key_pressed(rl.KEY_ESCAPE):
            self.paused = True                                   # this frame is still drawn: it is the picture behind the menu
        if rl.is_key_pressed(rl.KEY_O):
            return self.options()
        try:
            self.update(dt, c.keys() if c.keys else self.keys() if rl.is_window_focused() else self.idle())
        except Exception:  # noqa: BLE001 - a bad step must not end the game: write it down and stand still
            traceback.print_exc()
            p.place(*(v if math.isfinite(v) else 0. for v in (p.x, p.y, p.z, p.heading)))
        x, y, z = p.x*k, p.y*k, p.z*k
        # the city lives on around an invisible, untouchable player
        w = sim.walker
        w.hidden, w.health, w.x, w.y, w.az, w.z, w.vz, w.land_v = True, 100., x, z, y, 0., 0., 0.
        if y > c.world.ground_y(x, z)+.4:                        # up on a car roof nobody has to brake for it
            w.az = y+3
        w.h = -p.heading
        sim.update(dt, {"throttle": 0., "steer": 0., "handbrake": False, "horn": False, "move": (0., 0.), "run": False, "attack": False, "jump": False}, 2)
        self.solids.update(sim, x, z)
        self.carry(dt)
        x, y, z = p.x*k, p.y*k, p.z*k
        w.x, w.y, w.az, w.z, w.health, w.land_v = x, z, y, 0., 100., 0.
        sim.events[:] = [e for e in sim.events if not e[0].startswith(("walker", "hurt"))]
        c.guard.run("riverlife", c.afloat.update, sim, dt)
        c.handle_events()
        sim.lights.update(dt)
        c.particles.update(dt)
        c.popups.update(dt)
        c.handle_audio(x, z)
        fast = clamp(p.v/2600) if p.mode != "ground" else 0
        c.aud.loop("amb_wind_high", .08*clamp(y-c.world.ground_y(x, z), 0, 20)/20+.3*fast, .85+.5*fast)
        if self.wind:                                            # air past the ears: soft when gliding, fuller in a dive
            air = 0. if p.mode in ("ground", "perch") else .10+.42*fast**.8
            self.gust += (air-self.gust)*(1-math.exp(-3*dt))
            rl.set_music_volume(self.wind, clamp(cfg.get("pigeon_wind", 1.)*self.gust*(1+.18*math.sin(self.time*.9)*math.sin(self.time*.37))*c.aud.master*c.aud.bus["sfx"]))
            rl.set_music_pitch(self.wind, .85+.45*fast)
            rl.update_music_stream(self.wind)
        self.render(sw, sh, dt, x, y, z)
        if self.paused:
            self.paused = False
            self.menu()

    def idle(self):
        return dict.fromkeys(("fwd", "back", "left", "right", "up", "tap", "fast", "hover", "rollL", "rollR", "tumble", "spin", "free", "yaw", "pitch"), 0)

    def options(self):
        """The game's own settings; the tilt and the field of view of the bird's eyes are under debug."""
        import menu
        rl.enable_cursor()
        if self.wind:
            rl.set_music_volume(self.wind, 0.)
        if menu.run(self.c.cfg, self.c.apply, aud=self.c.aud, settings_only=True) == "quit":
            self.leave = self.quit = True
        rl.disable_cursor()
        rl.poll_input_events()                                   # the Esc that closed the settings must not end the flight as well
        self.skip_mouse = 2

    def menu(self):
        import present
        present.off()
        rl.enable_cursor()
        self.c.aud.loop("amb_wind_high", 0.)
        if self.wind:
            rl.set_music_volume(self.wind, 0.)
        items = ["Продолжи", "Подесувања"]+([] if self.home else ["Друго маало"])+["Назад во човек" if self.home else "Главно мени"]
        try:
            while True:
                pick = manager.pause(self.name, items, aud=self.c.aud, shot=self.shot)
                if pick == 0:
                    break
                if pick == 1:
                    self.options()
                    rl.enable_cursor()
                    if self.leave:
                        return
                elif pick == 2 and not self.home:
                    to = choose(aud=self.c.aud)
                    if to:
                        if self.cover:
                            rl.unload_texture(self.cover)
                        self.start(*to)
                        break
                    if to is False:
                        self.leave = self.quit = True
                        return
                else:
                    self.leave, self.quit = True, pick is None
                    return
        finally:
            if self.shot:
                rl.unload_texture(self.shot)
                self.shot = None
        rl.disable_cursor()
        rl.poll_input_events()
        self.skip_mouse = 2

    def render(self, sw, sh, dt, x, y, z):
        import gl3d
        import runoff
        import smog
        import weather
        from render import Frustum
        from selfie import VIEW
        c, sim, p = self.c, self.c.sim, self.p
        r, cfg, wx, st, present, night, sun, world = c.renderer, c.cfg, c.wx, c.streamer, c.present, c.night, c.sunshadow, c.world
        t, dark, hour = c.time(), sim.clock.dark, sim.clock.hour
        self.vision.look, self.vision.blink = tuple(cfg.get("pigeon_"+a, b) for a, b in (("color", 1.), ("light", 1.), ("sharp", .5))), cfg.get("pigeon_blink", 1.)
        self.vision.update(dt, clamp(p.v/2600) if p.mode != "ground" else 0., sw, sh, p.mode != "ground", cfg.get("pigeon_fov", 1.),
                           cfg.get("pigeon_spread", .5), cfg.get("pigeon_edge", 1.))
        cam, near = self.camera(dt)
        above = max(0., y-world.ground_y(x, z))
        r.heli_view = above > (12 if r.heli_view else 18)
        size = VIEW if not r.heli_view else min(225., VIEW+above*2)
        q = size*1.35
        rect = x-q, z-q, x+q, z+q
        sim.view_rect = rect[0]-20, rect[1]-20, rect[2]+20, rect[3]+20
        f = np.array((cam.target.x-cam.position.x, cam.target.z-cam.position.z))
        sim.cam_fwd = tuple(f/max(1e-6, np.hypot(*f)))
        sim.shoot_rect = None
        # the fisheye shrinks what is far, so its own eyes make do with simpler shapes sooner; people and cars still show as far as ever
        lod = cfg.get("pigeon_lod", .7) if self.view == EYES else 1.
        Frustum.lod_k, st.tree_k = lod*min(sh, 1080)/min(present.rt.texture.height, 1080), lod
        r.mesh_rect = x-q*lod, z-q*lod, x+q*lod, z+q*lod
        if st.building_stream:
            st.building_stream.camera(cam, sh)
            st.building_stream.scale *= lod
        st.focus, st.eye_height = (x, z), above if r.heli_view else 0.
        want = c.ring_want(x, z, q*lod, size*lod, cam_=cam)[0]
        r.view_far = 4650. if r.heli_view else 1000. if dark > .15 else 850.
        r.far_sprite, r.far_keys = 900. if r.heli_view else 420., (x, z)
        wx.update(dt, int(cfg.get("weather", 1)), cfg.time_mult, dark)
        night.prepare(cam, rect, 26., sim, dark, sh, True)
        r.prepare_far(cam, 0.)
        sun.update(hour, x, z, dark, wx.cloud, r, sim)
        r.sun, r.sun_k = sun.L, sun.strength/.92
        gl3d.set_wet_glints(cfg.get("wet_glints", True))
        gl3d.gloss_frame(cam.position, hour, dark, r.sun, cfg.get("car_gloss", 1), cfg.get("car_gloss_k", 1.), sim.clock.day)
        sim.peds.raining = wx.rain > .15
        haze = smog.density(hour, min(1., sim.clock.traffic*(.5+.5*cfg.get("pollution", 1.))))*cfg.get("smog_level", 1.) if cfg.get("smog", 1) else 0.
        gl3d.weather_frame(cam.position, wx.wetness, wx.rain, dark, t, r.sun, haze, hour, wx.cloud, cfg.get("haze_k", 1.), cfg.get("haze_g", 1.),
                           cfg.get("ambient_k", 1.), sim.clock.day, c.particles.fire_lights(sim.bodies, cam.position, t))
        c.guard.run("river", c.river.update, cam, dt, t, c.afloat.probes)
        c.guard.run("rainwater", runoff.pools.update, world, cam.position.x, cam.position.z, dt, wx.rain, wx.wetness)
        if wx.wetness > .05:
            c.guard.run("spray", c.spray, dt, x, z)
        key = cam.projection, False, True, False, "pigeon", self.view, self.vision.option
        present.warp = self.vision.warp if self.view == EYES else None
        present.detail = cfg.get("pigeon_res", 1.) if self.view == EYES else 1.     # from the next frame on
        rl.begin_drawing()
        present.reflections.prepare(cam, key, r.farview, dark)
        present.begin(True)
        r.facade_jitter = present.facade_offset() if cfg["aa"] else None
        try:
            rl.clear_background(rl.Color(26, 28, 32, 255))
            r.indoor = None
            r.draw(cam, 0., rect, 26., sim, c.particles, t, True, near, True)
            if (present.rt.texture.width, present.rt.texture.height) != (sw, sh):
                rl.rl_set_matrix_projection(rl.matrix_ortho(0., sw, sh, 0., 0., 1.))
            c.selfie.sky(cam, dark, hour, t, sw, sh, wx.cloud, wx.rain, depth_test=True)
            c.cockpit.outside_flare(sw, sh, c.cockpit.sun(cam, world, hour, wx, sw, sh, flight=r.heli_view))
            night.footprints = getattr(r, "footprints", ())
            night.draw(cam, rect, 26., sim, dark, t, sw, sh, True, r.frustum)
            c.guard.run("river flecks", c.river.draw, cam, dark)
            c.guard.run("river mist", c.afloat.haze, sim, cam, dark, sim.clock.day)
            r.draw_fountains(cam, rect, dark, t)
            c.guard.run("runoff", r.draw_runoff, cam, rect, dark, t)
            if c.particles.p or c.particles.jets:
                c.particles.draw(cam, dark)
            weather.draw_rainbow(cam, hour, dark, wx.rain, wx.cloud, wx.wetness)
            if wx.cloud > .02 or wx.rain > .02:
                weather.draw_rain(sw, sh, t, wx.rain, wx.cloud, dark, cam, world.ground_y)
            ahead = rl.vector3_normalize(rl.vector3_subtract(cam.target, cam.position))
            present.camera = r.view_projection, r._clip, False, rl.Vector3(cam.position.x, cam.position.y, cam.position.z), ahead, key, dark, wx.rain
            present.ui_layer()
            self.hud(sw, sh, dt, y-self.p.ground_y*self.k)
        finally:
            present.soft_focus = False
            present.set_dark(dark)
            present.end(cfg["scale"] == 0, cfg["aa"] >= 2)
            c.after_draw and c.after_draw()
            if self.paused:
                self.shot = manager.snapshot()
            rl.end_drawing()
        st.update(want, True, 14. if self.cover else 4.)

    def on_screen(self, q, sw, sh):
        """Pixel of a point of the world, or None."""
        c = self.cam
        a, b, t = (np.array((v.x, v.y, v.z)) for v in (c.position, c.target, c.up))
        f = (b-a)/np.linalg.norm(b-a)
        s = np.cross(f, t)
        s /= np.linalg.norm(s)
        d = np.asarray(q)[:3]-a
        at = self.vision.place(float(d @ f), float(d @ s), float(d @ np.cross(s, f)), self.fov, self.view == EYES and self.jump_fov)
        return at and (sw*(at[0]+1)/2, sh*(1-at[1])/2)

    def marks(self, sw, sh, u, write):
        """Слетај: the perch or the landable place ahead. The ring closes in as the bird flies to it."""
        p = self.p
        self.ring = 0. if p.mark is None else min(1., getattr(self, "ring", 0.)+rl.get_frame_time()*6)
        gold, milk = rl.Color(*GOLD), rl.Color(255, 252, 235, 255)
        if p.mode == "perch" and p.landT < 6:
            s, f = "A D: нишање     глувче: разгледување     Space: полетување", int(22*u)
            w, a = font.measure_text(s, f, True), min(1., 6-p.landT)
            rl.draw_rectangle_rounded((sw/2-w/2-16*u, sh-120*u, w+32*u, 42*u), .4, 6, rl.Color(18, 24, 24, int(150*a)))
            write(s, sw/2-w/2, sh-114*u, f, rl.fade(milk, a), True)
        if p.mark is None:
            return
        at = self.on_screen(p.mark[:3]*self.k, sw, sh)
        if not at:
            return
        (x, y), held = at, p.aim is not None
        d = math.dist(p.mark[:3], (p.x, p.y, p.z))*self.k
        color = gold if held else milk
        r = (13+17*clamp(d/25) if held else 30+2.5*math.sin(self.time*5))*u
        rl.draw_ring((x, y), r+1.5*u, r+6.5*u, 0, 360, 40, rl.Color(10, 14, 14, 120))
        if p.soft:                                               # an ordinary place: the circle fills while the bird keeps looking at it
            rl.draw_ring((x, y), r+1.5*u, r+3.5*u, 0, 360, 48, rl.fade(milk, .45*self.ring))
            rl.draw_ring((x, y), r, r+5*u, -90, -90+360*p.ready, 48, rl.fade(gold, self.ring))
        for i in range(0 if p.soft else 4):                      # four arcs that turn, closed once it holds
            a = i*90+(0 if held else self.time*40)
            rl.draw_ring((x, y), r, r+5*u, a, a+(90 if held else 58), 16, color)
        rl.draw_circle_v((x, y), 3.5*u, color)
        s, f, m = "Слетај", int((32 if held else 26)*u), f"{d:.0f} м"
        w, w2 = font.measure_text(s, f, True), font.measure_text(m, int(19*u), False)
        x0 = clamp(x-(w+w2+10*u)/2, 14*u, sw-w-w2-24*u)
        y0 = y-r-(62 if held else 54)*u
        if y0 < 100*u:
            y0 = y+r+16*u
        rl.draw_rectangle_rounded((x0-13*u, y0-4*u, w+w2+36*u, f+16*u), .45, 8, rl.Color(18, 24, 24, 205 if held else 150))
        write(s, x0, y0, f, color, True)
        write(m, x0+w+10*u, y0+f-int(19*u)+1*u, int(19*u), milk)

    def hud(self, sw, sh, dt, h):
        p, u = self.p, sh/1080

        def panel(x, y, w, h):
            rl.draw_rectangle_rounded((x, y, w, h), .3, 6, rl.Color(18, 24, 24, 150))

        def write(s, x, y, size, color, bold=False):
            font.draw_text(s, x, y, size, color, bold)
            return font.measure_text(s, size, bold)
        self.marks(sw, sh, u, write)
        size = int(26*u)
        speed = f"{abs(p.v)*self.k*3.6:.0f} км/ч"
        up = f"{h:.0f} м" if h > .5 else ""
        x = 26*u
        w = max(font.measure_text(self.name, size, True), font.measure_text(self.place, int(20*u), False))
        panel(x-12*u, 18*u, w+24*u, 74*u)
        write(self.name, x, 24*u, size, rl.Color(255, 252, 235, 255), True)
        write(self.place, x, 58*u, int(20*u), rl.Color(*GOLD))
        line = "   ".join(s for s in (p.label, speed if p.v > 5 else "", up) if s)
        panel(x-12*u, sh-66*u, font.measure_text(line, size, True)+24*u, 46*u)
        write(line, x, sh-60*u, size, rl.Color(255, 252, 235, 255), True)
        if self.view == EYES and self.vision.name_t > 0:
            s, f = self.vision.name, int(34*u)
            tw = font.measure_text(s, f, True)
            panel(sw/2-tw/2-18*u, 90*u, tw+36*u, 56*u)
            write(s, sw/2-tw/2, 98*u, f, rl.Color(*GOLD), True)
        if self.help_t > 0:
            self.help_t -= dt
            f, a = int(19*u), max(font.measure_text(k_, int(19*u), True) for k_, _ in self.help)+16*u
            wide = a+max(font.measure_text(v, f, False) for _, v in self.help)
            x, y, row = sw-wide-38*u, sh-(len(self.help)*27+34)*u, 27*u
            panel(x-14*u, y-10*u, wide+28*u, len(self.help)*row+18*u)
            for i, (k_, v) in enumerate(self.help):
                write(k_, x, y+i*row, f, rl.Color(*GOLD), True)
                write(v, x+a, y+i*row, f, rl.Color(255, 252, 235, 255))
        if self.cover:                                           # the picture hides the first seconds of streaming
            a = 1-ss(1.6, 2.4, self.cover_t)
            t = self.cover
            if a > 0:
                s = max(sw/t.width, sh/t.height)
                rl.draw_texture_ex(t, (sw/2-t.width*s/2, sh/2-t.height*s/2), 0, s, rl.fade(rl.WHITE, a))
            else:
                rl.unload_texture(t)
                self.cover = None


def begin(code, home=None, **parts):
    """code: 'pigeon:hood:bird:name' from the title menu, or 'pigeon' for a surprise. home: see Roam."""
    bits = code.split(":", 3)
    c = SimpleNamespace(keys=None, after_draw=None, **parts)
    if len(bits) < 4:
        b = random.randrange(len(BIRDS))
        bits = ["", random.randrange(len(HOODS)), b, random.choice(BIRDS[b]["names"])]
    return Roam(c, int(bits[1]), int(bits[2]), bits[3], home=home)
