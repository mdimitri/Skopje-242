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
# The first 90 track IDs also occur in saved tapes. Each volume adds five
# songs per courtyard, in crew order, without renumbering the earlier ones.
PAGE = 5
VOLUME = PAGE*len(CREWS)
VOLUMES = len(TRACKS)//VOLUME


def local_tracks(hood):
    return [v*VOLUME+hood*PAGE+i for v in range(VOLUMES) for i in range(PAGE)]


def owner(track):
    return track%VOLUME//PAGE


TEMPO = (86, 96, 108)
STYLE = ('Соул', 'Треп', 'Брејк', 'Џез',
         'Труба','Уд','Лимени','Хармоника','Тапан','Канон',
         'Контрабас','Вах','Родс','Блуз','Оргули','Вибрафон',
         'Ѕвоно','Дрил','Стакло','Бран','Обоа','Гудачи',
         'Ѕвонец','Електро','Биг бит','Конги','Џангл','Футворк',
         'Дожд','Кларинет','Табла','Даб','Флејта','Полноќ',
         'Индустрија','Дембоу','Афро','Клаве','Дисторзија','Аркада')
MODES = ('Врати стих', 'Врати строфа', 'Сложи стих', 'Сложи строфа')


def words(s):
    return re.findall('[а-яѓќѕљњџјѝѐ]+', s.lower())


def lines(track, part):
    row = TRACKS[track]
    return [row[1+3*i:4+3*i] for i in (part, (part+1)%PARTS)]


ENDINGS = [[words(line)[-1] for line in row[2::3]] for row in TRACKS]
STORIES = read('stories.txt')
# In the story sections the displayed song is only a backing track.
TOPICS = [set(tags.split()) for name,tags in read('topics.txt')]
PLOTS = [name for name,_ in read('topics.txt')[len(TRACKS):]]


def distractors(hood, track, start, plot=None):
    subject = track if 4 <= start < 12 else len(TRACKS)+(hood*VOLUMES if plot is None else plot)
    return [i for i in range(len(TRACKS))
            if owner(i) != hood and TOPICS[subject].isdisjoint(TOPICS[i])]

# Nouns, verbs, pronouns, modifiers and function words, in the game corpus.
GRAMMAR = {word:index for index,row in enumerate(read('grammar.txt')) for word in row[0].split()}
SIGNATURES = read('signatures.txt')
PICKUPS = read('pickups.txt')
CORNERS = read('corners.txt')
WIDTH = (1, 2, 1, 4)


def target(mode, rival):
    return round((240, 410, 510)[rival]*(16//WIDTH[mode])/6)


def pickups(hood, rival):
    row = SIGNATURES[hood*3+rival]
    count=len(CORNERS)//len(CREWS)
    return list(zip(row[::2], row[1::2])) + CORNERS[hood*count:(hood+1)*count] + PICKUPS


VERDICTS={
    'miss':('Нема врска, дебил!','Утна тема!','Абе утна цел албум!','Кај ти е мозокот?','Кај залута, овцо?',
            'Си го утнал бусот!','Од кај го извади тоа?','Шо тресна бе?!','Кај тераш бе?!',
            'Се избламира, батка!','Затни ја таа уста!','Ја утна адресата!'),
    'near':('Блиску си!','За влакно!','Еј, за збор!','Тука некаде!','Уште малку!',
            'До пола, кутар!','Тука си, стегни!','Удри појако!','Уште збор ти фали!',
            'Римата да, ама финтата?','Ај уште малце!','Ех, за малку!'),
    'hit':('У чело!','Го расклопи!','Го закова!','Го закопа жив!','Под ребра!',
           'Ауу, го спакува!','Се тресе клупата!','Му ги изби забите!','Му затна уста!',
           'Го прегази!','Го сомле!','Цело маало стана!'),
    'late':('Ти избега битот!','Те изеде саатот!','Заспа ли, мафто?!','Помина петката!','Те претрка битот!',
            'Касниш еден такт!','Отиде возот!','Закасни, џабе!','Битот не чека!',
            'Ѕвонеше, батка!','Ти кидна тактот!','Ти пројде редот!'),
    'fast':('Брз ко муња!','Ко од пушка!','Пред да трепнам!','Кога стигна бе?',
            'Уште ечи прашањето!','Ко од топ!','Побрзо од ехо!','Не стигнав да трепнам!',
            'Не му даде да допее!','Одма у контра!','Дај ми воздух бе!','Пукаш рафално!'),
    'back':('Еј, пак си у форма!','Пак си во игра!','Ете те назад!','Каков пресврт!',
            'Ја крена клупата пак!','Падна, па стана!','Назад во ритам!','Од кал до врв!',
            'Прво статива, па гол!','Пак газиш!','Така се враќа удар!','Го сврте муабетот!'),
}


def verdicts(row):
    group=('miss','near','hit','late')[row['quality']]
    if row['comeback']:
        group='back'
    elif group=='hit' and row.get('speed',0)>.75:
        group='fast'
    return VERDICTS[group]


class Battle:
    def __init__(self, hood, rival, mode, rng=random, first=None, seen=()):
        self.hood, self.rival, self.mode = hood, rival, mode
        self.rng = rng
        self.bpm = TEMPO[rival]
        self.rounds = 16//WIDTH[mode]
        self.target = target(mode, rival)
        self.score = 0
        self.log = []
        local = local_tracks(hood)
        # The local plot frames two complete four-exchange episodes.
        rng.shuffle(local)
        local.sort(key=seen.count)
        lead = local[0] if first is None else first
        follow = next(i for i in local if i != lead)
        self.deck = [lead, follow]
        played=sum(owner(i)==hood for i in seen)
        self.plot = hood*VOLUMES+(played//2)%VOLUMES
        story = STORIES[self.plot*8:self.plot*8+8]
        self.script = (story[:4]+lines(lead,0)+lines(lead,2)
                       +lines(follow,0)+lines(follow,2)+story[4:])
        self.next()

    def next(self):
        width = WIDTH[self.mode]
        start = len(self.log)*width
        part = start%4
        track = self.deck[int(start>=8)]
        subject = TRACKS[track][0] if 4<=start<12 else PLOTS[self.plot]
        self.title = ('Вовед','Прва','Втора','Расплет')[start//4]+' · '+subject
        rows = self.script[start:start+width]
        self.call, self.best, self.close = ['\n'.join(col) for col in zip(*rows)]
        self.prefix = []
        self.limit = (40, 26, 18)[self.rival]*(1, 1.8, 1.6+.16*len(words(self.best)), 5)[self.mode]
        self.locked = False
        self.used = []
        self.assisted = 0
        pool = distractors(self.hood,track,start,self.plot)
        self.rng.shuffle(pool)
        # On harder levels the unrelated bars echo the ending of the target.
        # Rank a shuffled pool so ties still vary between visits.
        if self.rival and self.mode!=2:
            ending = words(self.best)[-1]
            def echo(i):
                word = ENDINGS[i][part+(self.mode==1)]
                return sum(word[-n:]==ending[-n:] for n in range(1,1+self.rival))
            pool.sort(key=echo,reverse=True)
        if self.mode < 2:
            self.options = [self.best, self.close]
            for i in pool[:2]:
                self.options.append('\n'.join(r[1] for r in lines(i,part)[:width]))
        elif self.mode == 2:
            good, fair = words(self.best), words(self.close)
            if self.rival==0:
                self.prefix = good[:-3]
                # An extra tile from this exchange, never a manufactured model answer.
                alternatives=[w for w in fair if w not in good]
                extra=next((w for w in alternatives if GRAMMAR[w]==GRAMMAR[good[-1]]),
                           (alternatives or fair)[-1])
                self.options = good[-3:]+[extra]
                self.limit = 60
            else:
                self.options = list((Counter(good) | Counter(fair)).elements())
                count=(1+self.rival)*len(good)
                for i in pool:
                    if len(self.options)>=count:
                        break
                    spare=dict.fromkeys(w for w in words(TRACKS[i][2]) if w not in self.options)
                    self.options+=list(spare)[:count-len(self.options)]
        else:
            self.options = [s for r in rows for s in r[1:]]
            self.options += [lines(i,part)[0][1] for i in pool[:(0,6,8)[self.rival]]]
        self.rng.shuffle(self.options)
        if self.mode==3:
            # The guided rack deals only the current exchange, plus unrelated
            # answers. The entire verse bank is still available with Tab.
            self.racks=[]
            related=set(self.best.splitlines()+self.close.splitlines())
            extras=[i for i,s in enumerate(self.options) if s not in related]
            for _,best,near in rows:
                self.rng.shuffle(extras)
                rack=[self.options.index(best),self.options.index(near)]+extras[:2*self.rival]
                self.rng.shuffle(rack)
                self.racks.append(rack)

    def assist(self, beats):
        """One pass per checkpoint. Never submit, replay an undo or place the final tile."""
        if self.locked or self.mode!=2 or self.rival==2 or beats>=self.limit:
            return False
        due = min(2-self.rival,int(3*beats/self.limit))
        if due<=self.assisted:
            return False
        self.assisted = due
        goal = words(self.best)[len(self.prefix):]
        if len(self.used)>=len(goal):
            return False
        before = self.used[:]
        for j,word in enumerate(goal[:due]):
            if j<len(self.used) and self.options[self.used[j]]==word:
                continue
            idx = next(i for i,s in enumerate(self.options) if s==word and i not in self.used[:j])
            if idx in self.used:
                self.used.remove(idx)
            self.used[j:j+1] = [idx]
        return before!=self.used

    def toggle(self, i):
        if self.locked:
            return
        if i in self.used:
            self.used.remove(i)
        elif len(self.used) < (max(len(words(self.best)),len(words(self.close)))-len(self.prefix) if self.mode==2 else 4):
            self.used.append(i)

    def choose(self, index, beats):
        if self.locked:
            return
        self.locked = True
        reply = (' ' if self.mode == 2 else '\n').join(self.options[i] for i in self.used)
        if self.prefix and reply:
            reply = ' '.join(self.prefix+[reply])
        if self.mode==2:
            # Put the original breaths back into an exact tile answer for speech and replay.
            if words(reply)==words(self.best):
                reply=self.best
            elif words(reply)==words(self.close):
                reply=self.close
        if beats >= self.limit:
            reply, grades = reply or '…', [-1]
        elif self.prefix:
            placed = [self.options[i] for i in self.used]
            matched = sum(a==b for a,b in zip(placed,words(self.best)[-3:]))
            grades = [2 if matched==3 else int(matched==2)]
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
                             quality=quality, speed=bonus/40, grades=grades, points=points, comeback=comeback))
        previous=self.log[-2].get('verdict') if len(self.log)>1 else None
        self.log[-1]['verdict']=self.rng.choice([v for v in verdicts(self.log[-1]) if v!=previous])
        return self.log[-1]
