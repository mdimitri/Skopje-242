"""Rules shared by the four ways of answering a call."""
from collections import Counter
from pathlib import Path
import random
import re

HERE = Path(__file__).parent


def read(name):
    return [s.split('|') for s in (HERE/name).read_text('utf-8-sig').splitlines() if s]


TRACKS = [a+b for a,b in zip(read('bars.txt'),read('encores.txt'),strict=True)]
PARTS = 4
CREWS = read('crews.txt')
HOOKS = read('hooks.txt')
TEMPO = (86, 96, 108)
STYLE = ('Соул', 'Треп', 'Брејк', 'Џез')
MODES = ('Врати стих', 'Врати строфа', 'Сложи стих', 'Сложи строфа')


def words(s):
    return re.findall('[а-яѓќѕљњџјѝѐ]+', s.lower())


def lines(track, part):
    row = TRACKS[track]
    return [row[1+3*i:4+3*i] for i in (part, (part+1)%PARTS)]


class Battle:
    def __init__(self, hood, rival, mode, rng=random, first=None, seen=()):
        self.hood, self.rival, self.mode = hood, rival, mode
        self.rng = rng
        self.bpm = TEMPO[rival]
        self.target = (300, 410, 510)[rival]
        self.score = 0
        self.log = []
        local = list(range(hood*5, hood*5+5))
        lead = local[rival] if first is None else first
        self.deck = [lead] + rng.sample([i for i in local if i != lead], 2)
        others = [i for i in range(len(TRACKS)) if i not in local+[lead]]
        rng.shuffle(others)
        self.deck += sorted(others, key=lambda i: seen.count(i))[:9]
        self.next()

    def next(self):
        track = self.deck[len(self.log)]
        part = self.rng.randrange(PARTS)
        self.title = TRACKS[track][0]
        rows = lines(track, part)
        if self.mode == 3:
            second = self.deck[6+len(self.log)]
            self.title += ' × '+TRACKS[second][0]
            rows += lines(second, self.rng.randrange(PARTS))
        elif self.mode != 1:
            rows = rows[:1]
        self.call, self.best, self.close = ['\n'.join(col) for col in zip(*rows)]
        self.limit = (16-3*self.rival)*(1, 1.65, 1.5+.15*len(words(self.best)), 5)[self.mode]
        self.locked = False
        self.used = []
        pool = [i for i in range(len(TRACKS)) if i//5 != track//5 and i not in self.deck]
        self.rng.shuffle(pool)
        # On harder levels the unrelated bars echo the ending of the target.
        # Rank a shuffled pool so ties still vary between visits.
        if self.rival and self.mode!=2:
            ending = words(self.best)[-1]
            def echo(i):
                word = words(lines(i,part)[1 if self.mode==1 else 0][1])[-1]
                return sum(word[-n:]==ending[-n:] for n in range(1,1+self.rival))
            pool.sort(key=echo,reverse=True)
        if self.mode < 2:
            self.options = [self.best, self.close]
            for i in pool[:2]:
                self.options.append('\n'.join(r[1] for r in lines(i, part)[:len(rows)]))
        elif self.mode == 2:
            good, fair = words(self.best), words(self.close)
            self.options = list((Counter(good) | Counter(fair)).elements())
            spare = [w for i in pool for w in words(TRACKS[i][2]) if w not in self.options]
            self.options += spare[:max(0, round((2+.5*self.rival)*len(good))-len(self.options))]
        else:
            self.options = [s for r in rows for s in r[1:]]
            self.options += [lines(i,part)[0][1] for i in pool[:4+2*self.rival]]
        self.rng.shuffle(self.options)

    def toggle(self, i):
        if self.locked:
            return
        if i in self.used:
            self.used.remove(i)
        elif len(self.used) < (max(len(words(self.best)),len(words(self.close))) if self.mode==2 else 4):
            self.used.append(i)

    def choose(self, index, beats):
        if self.locked:
            return
        self.locked = True
        reply = (' ' if self.mode == 2 else '\n').join(self.options[i] for i in self.used)
        if beats >= self.limit:
            reply, grades = reply or '…', [-1]
        elif self.mode < 2:
            reply = self.options[index]
            grades = [2 if reply == self.best else int(reply == self.close)]
        else:
            chosen = reply.split('\n')+['']*4
            grades = [2 if words(chosen[i]) == words(b) else int(words(chosen[i]) == words(c))
                      for i,(b,c) in enumerate(zip(self.best.split('\n'), self.close.split('\n')))]
        bonus = 40*max(0, 1-beats/self.limit)
        points = round(sum((0, 34+bonus/2, 80+bonus)[max(0,g)] for g in grades)/len(grades))
        quality = min(grades) if len(set(grades)) == 1 else 1
        self.score += points
        comeback = bool(self.log and self.log[-1]['quality'] <= 0 and quality == 2)
        self.log.append(dict(title=self.title, call=self.call, reply=reply, best=self.best,
                             quality=quality, grades=grades, points=points, comeback=comeback))
        return self.log[-1]
