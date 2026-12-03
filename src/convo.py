"""Разговор со пешак што ќе ти пријде: граф од јазли (convo_lines.py), расположение, избори 1-5, без часовник.

Пешакот остава реплика, ти избираш одговор, јазолот се менува; само „заминувам“ го завршува разговорот.
Цената е мала: нема цртање кога нема разговор, текстот се прелома еднаш по јазол, никакви нови текстури."""
import random

import convo_lines as L
from convo_topics import BYE_MORE, LEAVE_MORE

_BY_STYLE = {}
for _tid, _t in L.TREES.items():
    for _s in _t["styles"]:
        _BY_STYLE.setdefault(_s, []).append(_tid)
_ANY = list(L.TREES)
_MAX_CHOICES = 5


def allowed(tid, lang):
    return bool(tid in L.TREES and L.TREES[tid].get("min_lang", 0) <= lang)


def pick(style, rng=random, lang=1):
    """Приказна за стилот и избраното јазично ниво."""
    own = [tid for tid in _BY_STYLE.get(style, ()) if allowed(tid, lang)]
    return rng.choice(own or [tid for tid in _ANY if allowed(tid, 0)])


def opener(tid, rng=random):
    return L.TREES[tid]["open"]


def _node(tid, name):
    return L.SHARED[name] if name in L.SHARED else L.TREES[tid]["nodes"][name]


class Convo:
    def __init__(self, ped, tid, rng=random):
        self.ped, self.tid, self.rng = ped, tid, rng
        self.mood = 0                       # -6 .. +6
        self.turn = 0
        self.pending = None                 # (избор, време кога пешакот одговара)
        self.said = ""                      # што ти тој момент ја кажа
        self.node = L.TREES[tid]["start"]
        self.ended = False
        self.fight = False
        self.leave_labels = tuple(rng.choice((base, *extra)) for base, extra in zip(L.LEAVE, LEAVE_MORE))
        self.child = "kid" in L.TREES[tid]["styles"] and (
            ped is None or self._child_ped(ped)
        )
        self._enter(self.node)

    @staticmethod
    def _child_ped(ped):
        from bible_lines import style_of
        from vehicles import PED_IDS
        return style_of(PED_IDS[ped.arch]) == "kid"

    def allowed(self, lang):
        target = self.pending[1][1] if self.pending and self.pending[0] == "go" else self.node
        return (allowed(self.tid, lang)
                and max(L.TOPIC_LEVEL.get(self.node, 0), L.TOPIC_LEVEL.get(target, 0)) <= lang)

    # ---- јазол
    def _enter(self, name):
        self.node = name
        lines, ch = _node(self.tid, name)
        self.text = self.rng.choice(lines)
        self.wrapped = None                 # преломот го прави цртачот еднаш (според ширината)
        self.choices = (self.rng.sample(L.HUB_CHOICES, len(L.HUB_CHOICES))
                        if name == "g_hub" else list(ch))

    def rows(self, money, lang):
        """[(текст, дозволено)] за цртање; последниот ред е секогаш „заминувам“."""
        out = []
        for lab, _nxt, _m, mon, _lmin in self._visible(lang):
            out.append((lab + (f"  ({mon:+d} ден.)" if mon else ""), mon >= 0 or money >= -mon))
        out.append((self.leave_label(), True))
        return out

    def _visible(self, lang):
        if self.node != "g_hub":
            return [c for c in self.choices if c[4] <= lang][:_MAX_CHOICES - 1]
        eligible = [c for c in self.choices if c[4] <= (0 if self.child else lang)]
        long_topic = next(c for c in eligible if c[1] in L.LONG_TOPICS)
        eligible.remove(long_topic)
        return [long_topic, *eligible[:_MAX_CHOICES - 2]]

    def _mood_band(self):
        return 0 if self.mood <= -2 else 2 if self.mood >= 2 else 1

    def leave_label(self):
        return self.leave_labels[self._mood_band()]

    def bye(self):
        band = self._mood_band()
        original = L.TREES[self.tid]["bye"][band]
        return original if self.rng.random() < 0.5 else self.rng.choice(BYE_MORE[band])

    # ---- избор: враќа реплика на играчот (за да ја каже), се одговара подоцна со answer()
    def choose(self, i, money, lang):
        vis = self._visible(lang)
        if i == len(vis):                   # заминувам
            self.pending = ("leave", None)
            return self.leave_label()
        if not 0 <= i < len(vis):
            return None
        c = vis[i]
        if c[3] < 0 and money < -c[3]:
            return None
        self.pending = ("go", c)
        return c[0]

    def answer(self):
        """Пешакот одговара. -> (реплика, пари за додавање на играчот)."""
        kind, c = self.pending
        self.pending = None
        self.turn += 1
        if kind == "leave":
            self.ended = True
            return self.bye(), 0
        _lab, nxt, mood, money, _l = c
        self.mood = max(-6, min(6, self.mood + mood))
        if nxt == "!fight":
            self.ended = self.fight = True
            return L.TREES[self.tid]["bye"][0], money
        self._enter(nxt)
        return self.text, money


def _wrap(c, size, w):
    import font
    if c.wrapped is None or c.wrapped[0] != w:
        c.wrapped = (w, font.wrap(c.text, size, w))
    return c.wrapped[1]


def draw(c, sw, sh, money, lang, who, waiting):
    """Картичка со зборот на пешакот и избори. -> индекс на кликнат избор или None."""
    import pyray as rl
    import font
    import hudkit as hk
    pw = min(660, sw - 40)
    lines = _wrap(c, 20, pw - 40)
    rows = c.rows(money, lang)
    h = 66 + 24 * len(lines) + 36 * len(rows) + 14
    x, y = sw // 2 - pw // 2, sh - h - 150
    hk.panel(x, y, pw, h)
    hk.text(who, x + 20, y + 12, 16, hk.GOLD, True)
    f = (c.mood + 6) / 12.0                                   # лента на расположението
    hk.thin_bar(x + pw - 110, y + 18, 90, 6, f, hk.RED if c.mood < 0 else hk.GREEN)
    ty = y + 40
    for ln in lines:
        hk.text(ln, x + 20, ty, 20, hk.TEXT)
        ty += 24
    ty += 8
    m = font.pointer()
    hit = None
    for i, (lab, ok) in enumerate(rows):
        ry = ty + i * 36
        hot = x + 10 <= m.x < x + pw - 10 and ry <= m.y < ry + 32
        if hot and ok and not waiting:
            rl.draw_rectangle_rounded(rl.Rectangle(x + 10, ry, pw - 20, 32), 0.3, 6, hk.INK_HI)
            if font.clicked():
                hit = i
        last = i == len(rows) - 1
        col = hk.DIM if (not ok or waiting) else (hk.BLUE if last else hk.TEXT)
        hk.keycap(str(i + 1), x + 20, ry + 2, 14)
        hk.text(font.fit(lab, 18, pw - 80), x + 60, ry + 5, 18, col)
    return hit
