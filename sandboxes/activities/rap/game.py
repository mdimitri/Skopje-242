"""Меѓу блокови • isolated local battle and mixtape shelf."""
import json
import math
from pathlib import Path
import random
import sys
import time

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'src'))
import pyray as r
import font
from battle import Battle, CREWS, HOOKS, TRACKS, TEMPO, MODES, STYLE, words
from stage import Stage
from mix import Mix, speaker

SAVE=ROOT/'output'/'rap'/'tapes.json'
INK=(16,14,25,244)
CARD=(37,33,49,249)
PAPER=(255,247,222,255)
LIME=(205,253,85,255)
PINK=(255,116,132,255)
GREY=(190,186,202,255)
GOLD=(255,194,81,255)
key=r.is_key_pressed


def box(x,y,w,h,color):
    r.draw_rectangle(int(x),int(y),int(w),int(h),color)


def label(s,x,y,size,color=PAPER,width=1240,bold=False):
    for line in s.split('\n'):
        scale=min(size,size*width/max(1,font.measure_text(line,size,bold)))
        font.draw_text(line,x,y+(size-scale)*.5,scale,color,bold)
        y+=size+4


class Game:
    def __init__(self,path=SAVE):
        self.stage=Stage()
        self.audio=Mix()
        self.path=path
        self.tapes=json.loads(path.read_text('utf8')) if path.exists() else []
        self.hood=self.mode=self.rival=self.cursor=0
        self.first=None
        self.state='walk'
        self.x,self.z=-.94,6.
        self.beat=self.age=0.
        self.pause=''
        self.slow=False
        self.moving=self.quit=False
        self.last=None
        self.pick=None
        self.action=None
        self.notice=''
        self.warm=True
        self.prefetched=None
        self.audio.speech.prefetch(HOOKS[0][0],speaker('fitka',self.name(0)))
        self.audio.speech.prefetch(HOOKS[0][1],speaker('fitka',self.name(0)))

    @property
    def crew(self):
        return CREWS[self.hood]

    def name(self,i):
        return self.crew[i+1].split(':')[0]

    def start(self):
        seen=[i for t in self.tapes for i in t['tracks']]
        self.b=Battle(self.hood,self.rival,self.mode,first=self.first,seen=seen)
        self.audio.bpm=self.b.bpm
        self.audio.cue('slap')
        self.hint=False
        self.state='call'
        self.age=0
        self.last=None

    def commit(self,index=0):
        self.last=self.b.choose(index,self.elapsed)
        self.state='reply'
        self.age=0
        self.audio.cue(random.choice(('wow','woo','crowd')) if self.last['quality']==2
                       else 'slap' if self.last['quality']==1 else 'thump')

    def finish(self):
        self.state='result'
        self.age=0
        won=self.b.score>=self.b.target
        self.audio.cue('crowd' if won else 'fist')
        self.tapes.append(dict(hood=self.hood,rival=self.rival,mode=self.mode,style=self.audio.style,
                               score=self.b.score,won=won,log=self.b.log,
                               tracks=self.b.deck[:12 if self.mode==3 else 6]))
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            tmp=self.path.with_suffix('.new')
            tmp.write_text(json.dumps(self.tapes,ensure_ascii=False),'utf8')
            tmp.replace(self.path)
        except OSError:
            self.notice='Снимката останува само во оваа сесија.'

    def tick(self,dt):
        s=self.stage
        if key(r.KEY_H):
            self.pause='' if self.pause else 'help'
        if key(r.KEY_ESCAPE):
            if self.pause:
                self.pause=''
            elif self.state in ('call','answer','reply'):
                self.pause='leave'
            elif self.state=='walk':
                self.quit=True
            elif self.state in ('setup','watch','result','shelf','replay'):
                self.state='walk'
            else:
                self.state='setup'
        if self.pause=='leave' and key(r.KEY_Y):
            self.state='setup'
            self.pause=''
        if key(r.KEY_G) and self.state=='answer':
            self.hint=not self.hint
        if key(r.KEY_V):
            self.audio.vocals=not self.audio.vocals
        if key(r.KEY_M):
            self.audio.mute=not self.audio.mute
        if key(r.KEY_T):
            self.slow=not self.slow
        if key(r.KEY_C):
            s.auto=not s.auto
        if key(r.KEY_L):
            s.low=not s.low
        if key(r.KEY_N):
            s.night=not s.night
        if key(r.KEY_R):
            s.auto=True
            s.distance,s.angle=5.45,0
        if key(r.KEY_B):
            self.audio.style=(self.audio.style+1)%4
        s.distance=max(2.6,min(7,s.distance-r.get_mouse_wheel_move()*.35))
        turn=r.is_key_down(r.KEY_RIGHT)-r.is_key_down(r.KEY_LEFT)
        if turn:
            s.auto=False
            s.angle+=turn*dt
        self.audio.pause=bool(self.pause)
        if self.pause:
            return
        self.beat+=dt*self.audio.bpm/60
        if self.warm and self.state=='walk' and self.audio.stream and not self.audio.mute:
            # Leave room for an instrumental intro during the first voice engine load.
            if self.audio.speech.neural.state=='idle' and self.age<10:
                self.beat=0
            else:
                self.warm=False
                self.beat=0
        else:
            self.warm=False
        self.age+=dt*self.audio.bpm/60
        state=self.state
        self.moving=False
        if state=='walk':
            dx=r.is_key_down(r.KEY_D)-r.is_key_down(r.KEY_A)
            dz=r.is_key_down(r.KEY_S)-r.is_key_down(r.KEY_W)
            self.moving=bool(dx or dz)
            self.x=max(-1.6,min(1.25,self.x+dx*dt*2.7))
            self.z=max(1.7,min(9,self.z+dz*dt*2.7))
            self.audio.gain=.8-.07*self.z
        else:
            self.audio.gain=.79
        if state=='call' and self.age>= (4,6,4,8)[self.mode]:
            self.state='answer'
            self.elapsed=0
        elif state=='answer':
            self.elapsed+=dt*self.b.bpm/60*(.5 if self.slow else 1)
            if self.elapsed>=self.b.limit:
                self.commit()
        elif state=='reply' and self.age>=(4,6,4,10)[self.mode]:
            if len(self.b.log)==6:
                self.finish()
            else:
                self.b.next()
                self.state='call'
                self.age=0
        elif state=='result' and self.age-dt*self.audio.bpm/60<1<=self.age:
            self.audio.cue('fist')
        elif state=='replay' and self.age>=12:
            self.cursor+=1
            self.age=0
            if self.cursor==6:
                self.state='shelf'
                self.cursor=self.pick

    def button(self,x,y,w,height,title,action,hot=None,selected=False,size=21):
        mx,my=self.mouse
        hover=x<=mx<x+w and y<=my<y+height
        color=LIME if selected else GOLD if hover else CARD
        box(x,y,w,height,color)
        if not (hover or selected):
            box(x,y,3,height,(101,93,119,255))
        lines=title.count('\n')+1
        label(title,x+12,y+(height-(size+4)*lines)/2+1,size,INK if selected or hover else PAPER,w-24,True)
        if (hover and self.click or hot and key(hot)) and self.action is None:
            self.action=action

    def act(self,action):
        tag,arg=action
        if tag=='state':
            self.state=arg
            self.age=0
            self.cursor=self.hood if arg=='songs' else len(self.tapes)-1 if arg=='shelf' else 0
        elif tag=='hood':
            self.hood=(self.hood+arg)%len(CREWS)
            self.first=None
            self.audio.style=self.hood%4
        elif tag=='rival':
            self.rival=arg
            self.audio.bpm=TEMPO[arg]
        elif tag=='mode':
            self.mode=arg
        elif tag=='go':
            self.start()
        elif tag=='select':
            self.first=arg
            self.state='setup'
        elif tag=='page':
            self.cursor+=arg
        elif tag=='replay':
            self.pick=arg
            tape=self.tapes[arg]
            self.hood,self.rival,self.mode=tape['hood'],tape['rival'],tape['mode']
            self.audio.style=tape['style']
            self.audio.bpm=TEMPO[self.rival]
            self.first=None
            self.state='replay'
            self.cursor=self.age=0
        elif tag=='tile':
            self.b.toggle(arg)
            self.audio.cue('fist')
        elif tag=='undo' and self.b.used:
            self.b.used.pop()
        elif tag=='commit':
            self.commit(arg)

    def draw(self):
        self.action=None
        self.mouse=(r.get_mouse_x(),r.get_mouse_y())
        self.click=r.is_mouse_button_pressed(0)
        state=self.state
        ambient=state in ('walk','watch')
        turn=int(self.beat//16)
        rival=turn%3 if ambient else self.rival
        player=(self.x,self.z,self.moving) if state=='walk' else (-.94,0,False)
        if state=='watch':
            player=(-2.1,1.3,False)
        speaking=state=='reply' and self.last['quality']>=0 or state=='replay' and self.age>=6
        energy=state=='reply' and self.last['quality']==2 or state=='result' and self.tapes[-1]['won']
        focus=.15 if state=='answer' else .39 if state!='walk' else .56
        self.stage.focus+=.14*(max(focus,1.35-.24*self.stage.distance)-self.stage.focus)
        self.stage.draw(self.hood,self.beat,player,rival,8 if speaking else rival,energy,
                        state=='result' and .6<self.age<2,ambient)
        box(18,16,1244,59,INK)
        box(18,16,7,59,LIME)
        label('МЕЃУ БЛОКОВИ',38,24,33,LIME,252,'cond')
        label(self.crew[0].upper(),310,32,22,PAPER,237,True)
        label(f'{STYLE[self.audio.style]}  /  {self.audio.bpm} BPM',564,33,19,GOLD,205,True)
        label(('ТИШИНА   ' if self.audio.mute or not self.audio.stream else '')+
              ('×2 ВРЕМЕ   ' if self.slow else '')+'H  Помош    B  Бит    ESC  Назад',780,34,17,GREY,461)
        if self.pause:
            self.overlay()
            return
        text=''
        left=0
        if ambient:
            song=self.hood*5+turn%5 if turn%10<5 else (self.hood*5+turn)%len(TRACKS)
            data=TRACKS[song]
            bar=int(self.beat//4)%4
            part=1+(turn//5%3)*3
            setlist=HOOKS[song]+data[part:part+2]
            text='Ај од клупа на микрофон!' if self.warm else setlist[bar]
            if not self.warm and bar<3 and self.prefetched!=(song,bar,turn):
                self.prefetched=(song,bar,turn)
                self.audio.speech.prefetch(setlist[bar+1],speaker(self.stage.keys[rival],self.name(rival)))
            left=4-self.beat%4
        elif state in ('call','reply'):
            text=self.b.call if state=='call' else self.last['reply']
            left=((4,6,4,8) if state=='call' else (4,6,4,10))[self.mode]-self.age
        elif state=='replay':
            text=self.tapes[self.pick]['log'][self.cursor]['reply' if speaking else 'call']
            left=6-self.age%6
        who=speaker(self.stage.keys[8],'player') if speaking else speaker(self.stage.keys[rival],self.name(rival))
        self.audio.mic('' if self.warm else text,who,left*60/self.audio.bpm)
        if state=='call' and self.prefetched!=self.b.best:
            self.prefetched=self.b.best
            self.audio.speech.prefetch(self.b.best,speaker(self.stage.keys[8],'player'))
        if ambient:
            box(18,493,1244,209,INK)
            label(self.name(rival)+'   /   '+data[0],39,505,21,GOLD,770,True)
            label(text,39,536,30,PAPER,1190,True)
            for i in range(16):
                box(968+i*17,511,13,12,LIME if i<=int(self.beat)%16 else CARD)
            if self.z<=2.6 or state=='watch':
                self.button(39,594,291,54,'U   Фати микрофон',('state','setup'),r.KEY_U,True)
                if state=='walk':
                    self.button(342,594,225,54,'E   Гледај',('state','watch'),r.KEY_E)
                else:
                    label('Грамофон  '+self.name(3)+'    Битбокс  '+self.name(4)+'    Брејк  '+self.name(5),347,608,20,GREY,871)
            else:
                label('W A S D    Дојди поблиску  /  Ај од клупа на микрофон!',39,603,23,LIME,680,True)
            if state=='walk':
                self.button(752,594,239,54,'Q   Претходно маало',('hood',-1),r.KEY_Q,size=18)
                self.button(1002,594,238,54,'E   Следно маало' if self.z>2.6 else 'F   Следно маало',
                            ('hood',1),r.KEY_E if self.z>2.6 else r.KEY_F,size=18)
            wins=len({(t['hood'],t['rival'],t['mode']) for t in self.tapes if t['won']})
            label(f'Турнеја   {wins} / 156    •    '+('Клупа   '+self.name(6)+' и '+self.name(7)),39,663,18,GREY,815)
            if self.tapes:
                self.button(1002,657,238,35,'P   Мои снимки',('state','shelf'),r.KEY_P,size=17)
        elif state=='setup':
            self.setup()
        elif state=='songs':
            self.songs()
        elif state in ('answer','call'):
            self.question()
        elif state in ('reply','replay'):
            self.feedback()
        else:
            self.shelf()
        if self.action:
            self.act(self.action)


    def setup(self):
        box(18,373,1244,329,INK)
        label('ИЗБЕРИ ПРОТИВНИК',38,387,20,GOLD,450,True)
        past=[t for t in self.tapes if t['hood']==self.hood and t['rival']==self.rival]
        if past:
            row=max(past[-1]['log'],key=lambda a:a['points'])
            label('Уште ја вртиме „'+row['title']+'“!' if past[-1]['won'] else
                  'Ај пак, овојпат без кочница кај „'+row['title']+'“.',464,387,19,LIME,765)
        for i,level in enumerate(('Лесно','Средно','Тешко')):
            x=38+405*i
            self.button(x,422,393,51,f'{i+1}   {self.name(i)}   /   {level}',('rival',i),49+i,self.rival==i)
            label(self.crew[i+1].split(':')[1],x,481,17,GREY,390)
            for m in range(4):
                if any(t['won'] and (t['hood'],t['rival'],t['mode'])==(self.hood,i,m) for t in self.tapes):
                    box(x+m*98,505,94,4,LIME)
        for i,mode in enumerate(MODES):
            self.button(38+303*i,523,291,48,str(i+4)+'   '+mode,('mode',i),52+i,i==self.mode,19)
        best=max((t['score'] for t in self.tapes if (t['hood'],t['rival'],t['mode'])==
                  (self.hood,self.rival,self.mode)),default=0)
        label(('Еден стих од четири','Една строфа од четири','Од зборови до еден стих',
               'Избери четири стиха по ред')[self.mode]+
              f'     /     Цел  {(300,410,510)[self.rival]}     /     Рекорд  {best}',39,590,19,PAPER)
        self.button(38,630,686,52,'F   Тема  /  '+('Маалски микс' if self.first is None else TRACKS[self.first][0]),
                    ('state','songs'),r.KEY_F)
        self.button(738,630,500,52,'ENTER    Почни  •  6 рунди',('go',0),r.KEY_ENTER,True)

    def songs(self):
        box(18,108,1244,594,INK)
        label('ПРВА ПЕСНА   /   '+CREWS[self.cursor][0],39,130,30,GOLD,1000,True)
        for i in range(5):
            n=self.cursor*5+i
            self.button(38,201+i*77,1200,66,TRACKS[n][0]+'    /    '+TRACKS[n][1],('select',n),49+i,n==self.first,22)
        self.button(38,613,310,61,'Q   Претходни',('page',-1 if self.cursor else 12),r.KEY_Q)
        self.button(360,613,310,61,'E   Следни',('page',1 if self.cursor<12 else -12),r.KEY_E)
        self.button(682,613,556,61,'0   Маалски микс',('select',None),48)

    def question(self):
        b=self.b
        ready=self.state=='answer'
        remaining=1-self.elapsed/b.limit if ready else 1
        color=PINK if remaining<.25 else LIME
        y=(426,384,344,268)[self.mode] if ready else 466
        box(18,y,1244,702-y,INK)
        box(18,y,1244*remaining,6,color)
        label(f'{len(b.log)+1} / 6    {self.name(self.rival)}   •   {b.title}',36,y+15,20,GOLD,680,True)
        seconds=math.ceil(remaining*b.limit*60/b.bpm*(2 if self.slow else 1))
        label((f'{seconds} сек.' if ready else 'Слушај…')+f'      {b.score} / {b.target}',965,y+14,21,color,275,True)
        if not ready:
            label(b.call,36,y+62,30,PAPER,1190,True)
            label(MODES[self.mode]+'   /   '+('Погоди ја поентата и римата.' if self.mode<2 else
                  'Кликни по ред. Повторен клик го враќа изборот.'),36,658,19,LIME)
            return
        if self.mode<2:
            label(b.call,36,y+50,24,PAPER,1180,True)
            h=70 if self.mode==0 else 81
            for i,title in enumerate(b.options):
                x,v=36+i%2*610,686-(2-i//2)*h
                self.button(x,v,598,h-8,'   '+title,('commit',i),49+i,size=20)
                label(str(i+1),x+6,v+1,15,GOLD,17,True)
            return
        if self.mode==2:
            label(b.call,36,y+49,25,PAPER,1190,True)
            built=' '.join(b.options[i] for i in b.used)
            label(built+' _',36,y+92,25,LIME,1180,True)
            x,v=36,y+146
            for i,w in enumerate(b.options):
                width=119
                if x+width>1250:
                    x,v=36,v+45
                self.button(x,v,width-5,40,w,('tile',i),selected=i in b.used,size=18)
                x+=width
        else:
            for i,line in enumerate(b.call.split('\n')):
                label(str(i+1)+'   '+line,36,y+47+i*24,18,PAPER,580,True)
                answer=b.options[b.used[i]] if i<len(b.used) else '…'
                label(answer,642,y+47+i*24,18,LIME,590,True)
            for i,line in enumerate(b.options):
                self.button(36+405*(i%3),y+150+33*(i//3),397,30,line,('tile',i),
                            selected=i in b.used,size=16)
        self.button(36,642,318,44,'BACKSPACE   Врати',('undo',0),r.KEY_BACKSPACE,size=17)
        if b.used and (self.mode==2 or len(b.used)==4):
            self.button(932,642,309,44,'ENTER    Кажи го!',('commit',0),r.KEY_ENTER,True,18)
        if self.mode==2:
            instruction=f'Цел  {len(words(b.best))} збора    G   Помош'
            if self.hint:
                picked=[b.options[i] for i in b.used]
                good=words(b.best)
                instruction=('Следно   '+good[len(picked)] if len(picked)<len(good) else 'Кажи го!') if picked==good[:len(picked)] else 'Врати збор. Провери го редот.'
        else:
            instruction=f'{len(b.used)} од 4    G   Помош'
            if self.hint and len(b.used)<4:
                instruction='Барај крај на  „'+words(b.best.split('\n')[len(b.used)])[-1]+'“'
        label(instruction,380,655,18,GREY,524)

    def feedback(self):
        replay=self.state=='replay'
        row=self.tapes[self.pick]['log'][self.cursor] if replay else self.last
        q=row['quality']
        verdict=('Нема врска со темата','Блиску си','Право во мета!','Ти избега битот')[q]
        if row['comeback']:
            verdict='Се врати побрзо од петка!'
        box(18,462,1244,240,INK)
        label(('СНИМКА   /   ' if replay else '')+row['title']+'    •    '+verdict+f"   +{row['points']}",
              38,476,24,LIME if q==2 else GOLD,1192,True)
        label('ТИ',38,524,17,GREY,540,True)
        label(row['reply'],38,552,21,PAPER,576,True)
        show_call=q==2 or replay
        label(self.name(self.rival) if show_call else 'ПРОБАЈ ВАКА',648,524,17,GREY,565,True)
        label(row['call' if show_call else 'best'],648,552,21,LIME,575,True)
        if self.mode==3:
            label('   '.join(('промашено','блиску','точно','време')[g] for g in row['grades']),38,662,17,GOLD)
        elif q==1:
            label('Темата ја имаш. Фати ја и римата.',38,655,21,GOLD)

    def shelf(self):
        result=self.state=='result'
        i=len(self.tapes)-1 if result else self.cursor
        t=self.tapes[i]
        box(18,377,1244,325,INK)
        crew=CREWS[t['hood']]
        label(('ПОБЕДА' if t['won'] else 'РЕВАНШ?')+f"   /   {t['score']}    •    "+crew[0]+
              '   ×   '+crew[t['rival']+1].split(':')[0]+'    /    '+MODES[t['mode']],38,395,29,LIME,1180,True)
        best=max(t['log'],key=lambda a:a['points'])
        label('Клупата памти   /   '+best['title'],38,448,18,GOLD,1100,True)
        for k,row in enumerate(t['log']):
            x=862+k*63
            box(x,453,54,30,(PINK,GOLD,LIME,GREY)[row['quality']])
            label(str(row['points']),x+8,457,17,INK,40,True)
        label(best['reply'],38,484,22,PAPER,1160,True)
        label(self.notice or f'Снимка   {i+1} / {len(self.tapes)}',38,596,17,GREY)
        self.button(38,635,320,49,'P   Пушти снимка',('replay',i),r.KEY_P)
        if result:
            self.button(372,635,416,49,'U   Друг противник',('state','setup'),r.KEY_U)
            self.button(802,635,436,49,'ENTER    Реванш',('go',0),r.KEY_ENTER,True)
        else:
            if i:
                self.button(376,635,350,49,'Q   Претходна',('page',-1),r.KEY_Q)
            if i+1<len(self.tapes):
                self.button(741,635,493,49,'E   Следна',('page',1),r.KEY_E)

    def overlay(self):
        box(122,139,1036,430,INK)
        if self.pause=='leave':
            label('Остави го микрофонот?',166,221,36,GOLD,950,True)
            label('Y    Прекини без снимка      ESC    Продолжи',166,340,26)
            return
        label('ОД КЛУПА ДО МИКРОФОН',166,176,35,LIME,950,'cond')
        label('Фати ја поентата, па римата. Брз точен одговор носи до 120 поени.\n'
              '1–4 или клик за одговор. Кликни зборови за стих или 4 стиха за строфа.\n'
              'Втор клик го враќа изборот. Потврди со ENTER. Редоследот се брои.\n'
              'T   Двојно време без казна     M   Тишина     V   Глас     B   Бит\n'
              '← →   Камера     Тркалце   Зум     C   Движење     R   Почетен поглед\n'
              'L   Детали     N   Ден и ноќ     H   Продолжи',166,247,23,PAPER,940)
        label('И да згрешиш, следниот стих е твој.',166,477,24,GOLD,950,True)


def main():
    r.set_config_flags(r.FLAG_MSAA_4X_HINT)
    r.init_window(1280,720,'Skopje 242 / Rap sandbox')
    r.set_exit_key(0)
    r.set_target_fps(60)
    font.load()
    game=Game()
    clock=time.perf_counter()
    while not game.quit and not r.window_should_close():
        now=time.perf_counter()
        if not r.is_window_focused():
            game.pause='help'
        game.tick(now-clock)
        clock=now
        r.begin_drawing()
        game.draw()
        r.end_drawing()
    game.audio.close()
    r.close_window()


if __name__=='__main__':
    main()
