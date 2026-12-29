"""Walk up to a flock in the city before it startles and it offers you a place: the way into pigeon mode from the normal game."""
import json
import math
import random

import pyray as rl

import birds
import font

from .bird import ASSETS, ss

NEAR, FLOCK = 8.5, 3                                               # metres to the nearest pigeon; how many have to be on the ground around it
LINES = (                                                          # title, question, yes
    ("ТАГ ЛАЈФ, ПЕРНАТ ЛАЈФ", "Јатото те гледа. Влегуваш во бандата?", "Гу-гу, брат"),
    ("ГАНГСТЕР СО КРИЛЦА", "Ова ќоше е наше. Ама за тебе има место.", "Дај перје"),
    ("ТРОШКА ИЛИ ЖИВОТ", "Ти знаеш премногу за лебот. Стани еден од нас.", "Стапувам"),
    ("БРАТСТВО НА ТРОШКАТА", "Клучот од градот е еден клун. Го сакаш?", "Клун, те молам"),
    ("НЕМА КИРИЈА, ИМА ПОКРИВ", "Живот без сметки. Само семки и слава.", "Каде се потпишува?"),
    ("ДОН ГУГЛЕОНЕ ТЕ ВИКА", "Понуда што не се одбива ниту со метла.", "Да, Дон Гуглеоне"),
    ("ПЛОШТАДОТ Е НАШ", "Газиме бавно, гледаме криво, летаме кога сакаме.", "Гледам криво"),
    ("ВИСОКО ЛЕТАМ, НИСКО ГАЃАМ", "Едно чисто шофершајбне чека во паркингот.", "Нишанам"),
    ("ЈАТО ПРЕД СЕ", "Тука никој не јаде сам. Освен Буцко.", "И јас сум Буцко"),
    ("ДВЕ НОЗЕ, НУЛА ЗАКОНИ", "Црвено светло? Ние сме над тоа. Буквално.", "Полетуваме"),
    ("ОД АСФАЛТ ДО АНТЕНА", "Почнуваш од трошка, завршуваш на покрив.", "Кариера!"),
    ("СИВА ЕКИПА", "Облеката ја имаш во пердуви. Ставот дома?", "Ставот е тука"),
)


class Invite:
    def __init__(self):
        self.birds = json.loads((ASSETS / "birds.json").read_text("utf8"))
        self.rng, self.order = random.Random(), []
        self.offer, self.shown, self.away, self.picture = None, 0., 99., None

    def update(self, sim, dt, free):
        """free: the player is on foot with nothing else going on. Sets offer = (x, y) of the flock, or None."""
        found = None
        w = sim.walker
        if free and w is not None and getattr(sim, "birds", None) and math.hypot(w.vx, w.vy) < 4.5:
            down = [b for b in birds.wild(sim.birds.live) if b.species == "pigeon" and b.state not in ("fly", "land")
                    and abs(b.x-w.x) < 14 and abs(b.y-w.y) < 14 and abs(b.z-(w.az if w.az is not None else b.z)) < 2]
            if down:
                n = min(down, key=lambda b: (b.x-w.x)**2+(b.y-w.y)**2)
                if math.hypot(n.x-w.x, n.y-w.y) < NEAR and sum(math.hypot(b.x-n.x, b.y-n.y) < 6 for b in down) >= FLOCK:
                    found = n.x, n.y
        if found:
            if self.offer is None and self.away > 2:                 # a new meeting: other words, another bird
                self.order = self.order or self.rng.sample(range(len(LINES)), len(LINES))
                self.line = LINES[self.order.pop()]
                self.bird = self.rng.randrange(len(self.birds))
                self.name = self.rng.choice(self.birds[self.bird]["names"])
                self.shown = 0.
                self.close()
            self.away, self.offer = 0., found
        else:
            self.away += dt
            if self.away > .6:                                      # the question stays a moment after they fly
                self.offer = None
        self.shown += dt if self.offer else 0

    @property
    def code(self):
        return f"pigeon:0:{self.bird}:{self.name}"

    def draw(self, sw, sh, t):
        if not self.offer:
            return
        if self.picture is None:
            self.picture = rl.load_texture(str(ASSETS / f"{self.bird:02d}.jpg"))
            rl.set_texture_filter(self.picture, rl.TEXTURE_FILTER_BILINEAR)
        u, a = sh/1080, ss(0, .25, self.shown)
        title, ask, yes = self.line
        big, mid, small = int(46*u), int(26*u), int(22*u)
        keys = f"[B]  {yes}"
        text = max(font.measure_text(title, big, "cond"), font.measure_text(ask, mid, False), font.measure_text(keys, mid, True), font.measure_text(self.name, small, True))
        ph, pw = 190*u, 253*u
        w, h = pw+text+78*u, ph+28*u
        x, y = (sw-w)/2, sh*.60+(1-a)*60*u+math.sin(t*2.4)*3*u
        beat = .5+.5*math.sin(t*7)

        def c(r, g, b, o=255):
            return rl.Color(r, g, b, int(o*a))
        for i, q in enumerate(((255, 60, 150), (255, 205, 60), (60, 225, 190))):      # three offset colour plates, like a cheap poster
            o = (7+3*beat)*u*(i-1)
            rl.draw_rectangle_rounded((x+o, y+o*.6, w, h), .12, 8, c(*q, 200))
        rl.draw_rectangle_rounded((x, y, w, h), .12, 8, c(20, 16, 28, 245))
        px, py = x+14*u, y+14*u
        rl.draw_texture_pro(self.picture, (0, 0, self.picture.width, self.picture.height), (px, py, pw, ph), (0, 0), 0, c(255, 255, 255))
        # the glasses come down and stop on the eyes
        g, drop = 4.2*u, ss(.25, 1.15, self.shown)
        gx, gy = px+pw*.632-7*g, py+ph*(-.10+.392*drop)
        for i, row in enumerate(("11111111111111", ".111111.11111.", "..1111...111..")):
            for j, on in enumerate(row):
                if on == "1":
                    rl.draw_rectangle_rec((gx+j*g, gy+i*g, g+.6, g+.6), c(8, 8, 10, 255 if drop > 0 else 0))
        rl.draw_rectangle_rec((gx+2*g, gy+g, g, g), c(255, 255, 255, 230 if drop > 0 else 0))
        tx = px+pw+24*u
        hue = rl.color_from_hsv((t*70) % 360, .55, 1.)
        font.draw_text(title, tx+3*u, y+17*u, big, c(255, 60, 150, 220), "cond")
        font.draw_text(title, tx, y+14*u, big, c(hue.r, hue.g, hue.b), "cond")
        font.draw_text(self.name, tx, y+70*u, small, c(255, 205, 60), True)
        font.draw_text(ask, tx, y+102*u, mid, c(245, 240, 230), False)
        kw = font.measure_text(keys, mid, True)
        rl.draw_rectangle_rounded((tx-8*u, y+150*u, kw+16*u, 40*u), .35, 6, c(255, 60, 150, 150+90*beat))
        font.draw_text(keys, tx, y+156*u, mid, c(255, 255, 255), True)

    def close(self):
        if self.picture is not None:
            rl.unload_texture(self.picture)
            self.picture = None
