"""Меѓу блокови • isolated local battle and mixtape shelf."""
import json
import math
import os
from pathlib import Path
import random
import sys
import time

ROOT=Path(__file__).resolve().parents[3]
if __name__=='__main__':
    sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
import pyray as r
import font
from sandboxes.activities.rap.battle import Battle, CREWS, PARTS, HOOKS, TRACKS, TEMPO, MODES, STYLE, words, WIDTH, target, GRAMMAR, pickups, verdicts
from sandboxes.activities.rap.stage import Stage
from sandboxes.activities.rap.breaking import ease
from sandboxes.activities.rap.mix import Mix, speaker

SAVE=ROOT/'output'/'rap'/'tapes.json'
INK=(16,14,25,244)
CARD=(37,33,49,249)
PAPER=(255,247,222,255)
LIME=(205,253,85,255)
PINK=(255,116,132,255)
GREY=(190,186,202,255)
GOLD=(255,194,81,255)
NEON=((38,238,244,255),(255,95,205,255),(183,138,255,255),(255,175,59,255))
WORD_INK=((81,234,255,255),(255,123,185,255),(197,163,255,255),(255,203,79,255),(185,246,112,255))


def alt_down():
    return r.is_key_down(r.KEY_LEFT_ALT) or r.is_key_down(r.KEY_RIGHT_ALT)


def key(code):
    return r.is_key_pressed(code) and not (code==r.KEY_ENTER and alt_down())


def box(x,y,w,h,color):
    r.draw_rectangle(int(x),int(y),int(w),int(h),color)


def label(s,x,y,size,color=PAPER,width=1240,bold=False):
    for line in s.split('\n'):
        scale=min(size,size*width/max(1,font.measure_text(line,size,bold)))
        font.draw_text(line,x,y+(size-scale)*.5,scale,color,bold)
        y+=size+4


def sticker(x,y,w,h,fill,edge):
    # Offset screen-printed edge, slanted ends and two dry brush marks.
    cut=min(9,h*.19,w*.12)
    for dy,color in ((3,edge),(0,fill)):
        r.draw_triangle_strip([(x+cut,y+dy),(x,y+h-3+dy),
                               (x+w,y+dy),(x+w-cut,y+h-3+dy)],4,color)
    # Dry ink along the cut. Anchor the chips to the print so they never shimmer.
    seed=fill[0]+edge[1]*3
    for j in range(min(17,2+int(w/53))):
        u=((seed+37*j)%101)/101
        lx=x+cut+u*(w-2*cut)
        ly=y+h-3 if j%2 else y
        d=(1 if j%2==0 else -1)*(1+j%3)
        r.draw_line_ex((lx,ly),(lx+min(11,w*.06),ly+d),1.8,INK)
        box(lx-3,ly+d,2,1,PAPER)
    if w>=46:
        fold=min(13 if w>150 else 8,h*.29)
        tip=x+w
        r.draw_triangle_strip([(tip-fold,y),(tip-fold-2,y+fold),(tip,y),(tip-2,y+fold)],4,(14,9,24,64))
        r.draw_triangle_strip([(tip-fold,y),(tip-2,y+fold),(tip,y)],3,INK)
        r.draw_triangle_strip([(tip-fold,y),(tip-fold-2,y+fold-1),(tip-2,y+fold)],3,(255,239,197,245))
        r.draw_line_ex((tip-fold,y),(tip-2,y+fold),1.4,edge)


def pasteup(x,y,w,h):
    box(x,y,w,h,(19,17,32,252))
    for k in range(31):
        u=x+(k*139+3)%int(w-16)
        n=1+(k*7)%5
        box(u,y-n,7+k%9,n+1,(19,17,32,241))
        box(u+5,y+h-2,9,n,(56,38,77,226))
    for side,ink in ((0,NEON[1]),(1,NEON[0])):
        px=x+side*w
        for k in range(30):
            d=(k*43%17)-8
            py=y+(k*67+19)%int(h)
            r.draw_circle(int(px+d),int(py),1+k%3,(*ink[:3],55+5*(8-abs(d))))
        for j in range(3):
            off=px+(2*side-1)*(4+j*3)
            length=(.57,.32,.19)[j]*h
            r.draw_line_ex((off,y+4),(off,y+length),3,ink)
            r.draw_circle(int(off),int(y+length),2.2,ink)
    for j in range(7):
        for k in range(19):
            r.draw_circle(int(x+w-9-k*8),int(y+6+j*8),max(.5,2.4-k*.1), (76,56,112,160))
    for i,ink in enumerate((NEON[1],NEON[0],LIME)):
        r.draw_line_ex((x+13+i*11,y-3),(x+3+i*11,y+17),5,ink)


def tile_rows(options):
    """Measure once at the normal size. Selection never reflows the bank."""
    rows=[[]]
    used=0
    for i,word in enumerate(options):
        width=max(51,font.measure_text(word,24,True)+21)
        if used+width>1198:
            rows.append([])
            used=0
        rows[-1].append((i,width))
        used+=width+7
    return rows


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
        self.motion=self.focus_mix=0.
        self.pause=''
        self.slow=False
        self.debug=os.environ.get('SK242_INSPECT')=='1'
        self.moving=self.quit=False
        self.approach=self.stride=0.
        self.heading=180
        self.last=None
        self.pick=None
        self.action=None
        self.notice=''
        self.bar=0
        self.bar_start=0
        self.city_site=None
        self.export=None
        self.break_end=None
        self.direction=0
        self.replay_answer=False
        self.prefetched=None

    def opening(self,rng=random):
        # Walk into a set that's already going. City visitors have already done the walk.
        self.hood=rng.randrange(len(CREWS))
        self.audio.style=rng.randrange(len(STYLE))
        self.x,self.z=-1.52,7.36
        self.approach=4.2
        self.stride=0.
        self.heading=180
        self.moving=True
        self.audio.gain=.8-.07*self.z
        self.stage.angle=rng.uniform(-.48,.46)
        self.stage.distance=rng.uniform(5.1,5.75)
        self.stage.night=rng.random()<.30
        self.bar=4*(10*rng.randrange(3)+rng.randrange(5))+rng.choice((1,2,3))
        self.motion=rng.randrange(1,11)
        self.stage.load(self.hood)
        self.stage.routine(0,rng)
        self.beat=self.bar_start=self.audio.position/30000

    @property
    def crew(self):
        return CREWS[self.hood]

    def name(self,i):
        return self.crew[i+1].split(':')[0]

    def start(self):
        seen=[i for t in self.tapes for i in t['tracks']]
        self.positions={}
        self.b=Battle(self.hood,self.rival,self.mode,first=self.first,seen=seen)
        self.audio.bpm=self.b.bpm
        self.audio.ui('start')
        self.hint=self.rival==0
        self.state='call'
        self.age=0
        self.last=None

    def commit(self,index=0):
        self.last=self.b.choose(index,self.elapsed)
        self.audio.ui('release')
        self.state='reply'
        self.age=0
        self.break_end=None
        self.heard=0

    def finish(self):
        self.state='result'
        self.age=0
        won=self.b.score>=self.b.target
        self.audio.ui('win' if won else 'miss')
        self.audio.cue('crowd' if won else 'fist')
        self.tapes.append(dict(hood=self.hood,rival=self.rival,mode=self.mode,style=self.audio.style,
                               score=self.b.score,won=won,log=self.b.log,
                               tracks=self.b.deck))
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            tmp=self.path.with_suffix('.new')
            tmp.write_text(json.dumps(self.tapes,ensure_ascii=False),'utf8')
            tmp.replace(self.path)
        except OSError:
            self.notice='Снимката останува само во оваа сесија.'

    def call_reaction(self):
        # Give the opponent an occasional whoop or a quiet listening gesture.
        if random.random()<.42:
            self.audio.cue(random.choice(('wow','woo')))
        self.stage.response=(1,self.motion)

    def applause(self,row):
        # Give the last word room, then leave a single count for the bench.
        if self.break_end is None:
            self.break_end=self.age+.92
            self.audio.reaction(row['quality'],row.get('speed',0),row['comeback'])
            self.stage.response=(row['quality'],self.motion)
        return self.age>=self.break_end

    def tick(self,dt):
        s=self.stage
        if self.export:
            if key(r.KEY_ESCAPE):
                self.end_export(False)
                return
            self.update_clock(1/24)
            if self.state!='replay':
                self.end_export(True)
            return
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
            self.audio.ui('help')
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
            self.audio.ui('beat')
            self.audio.style=(self.audio.style+1)%len(STYLE)
        s.distance=max(2.6,min(7,s.distance-r.get_mouse_wheel_move()*.35))
        turn=r.is_key_down(r.KEY_RIGHT)-r.is_key_down(r.KEY_LEFT)
        if turn:
            s.auto=False
            s.angle+=turn*dt
        self.audio.pause=bool(self.pause)
        if self.pause:
            return
        self.update_clock(dt)

    def update_clock(self,dt):
        previous=self.beat
        if self.audio.stream and self.audio.stream.active:
            self.beat=self.audio.position/30000
        else:
            self.beat+=dt*self.audio.bpm/60
        if self.state in ('walk','watch') and self.beat>=self.bar_start+4 and not self.audio.busy:
            self.bar+=1
            if self.bar%4==0:
                self.audio.ui('handoff')
            self.bar_start=int(self.beat)
        self.age+=dt*self.audio.bpm/60
        state=self.state
        self.moving=False
        if state!='walk':
            self.approach=0.
        if state=='walk':
            dx=r.is_key_down(r.KEY_D)-r.is_key_down(r.KEY_A)
            dz=r.is_key_down(r.KEY_S)-r.is_key_down(r.KEY_W)
            x,z=self.x,self.z
            if dx or dz:
                self.approach=0.
                self.heading=math.degrees(math.atan2(dx,dz))
                step=dt*2.7/math.hypot(dx,dz)
                self.x=max(-1.6,min(1.25,x+dx*step))
                self.z=max(2.35,min(9,z+dz*step))
            elif self.approach:
                self.approach=max(0.,self.approach-dt)
                # Five strides, braking into a two-foot plant over the last half second.
                t=self.approach
                self.z=2.42+4.94*(t-.25 if t>.5 else t*t)/3.95
            distance=math.hypot(self.x-x,self.z-z)
            self.moving=distance>0 and (self.approach>0 or bool(dx or dz))
            self.stride=(self.stride+distance/.988)%1
            self.audio.gain=.8-.07*self.z
        else:
            self.audio.gain=.79
        if state in ('call','answer','reply','replay'):
            self.audio.quiet_until=self.audio.position+30000
        if state=='call' and not self.audio.busy and self.age>= (4,6,4,8)[self.mode]:
            self.call_reaction()
            self.audio.ui('brake')
            self.state='answer'
            self.elapsed=0
        elif state=='answer' and not self.debug:
            self.elapsed+=dt*self.b.bpm/60*(.5 if self.slow else 1)
            if self.b.assist(self.elapsed):
                self.audio.ui('auto' if self.b.assisted==1 else 'second')
            if self.elapsed>=self.b.limit:
                self.commit()
        elif state=='reply' and not self.audio.busy and self.age>=(4,6,4,10)[self.mode]:
            if not self.applause(self.last):
                self.advance_scene(max(0,self.beat-previous))
                return
            if len(self.b.log)==self.b.rounds:
                self.finish()
            else:
                self.positions.clear()
                self.b.next()
                self.state='call'
                self.age=0
        elif state=='result' and self.age-dt*self.audio.bpm/60<1<=self.age:
            self.audio.ui('bump')
        elif state=='replay' and not self.audio.busy and self.age>=6:
            if self.replay_answer and not self.applause(self.tapes[self.pick]['log'][self.cursor]):
                self.advance_scene(max(0,self.beat-previous))
                return
            self.break_end=None
            self.heard=0
            if not self.replay_answer:
                self.call_reaction()
            self.replay_answer=not self.replay_answer
            self.age=0
            if not self.replay_answer:
                self.cursor+=1
                if self.cursor==len(self.tapes[self.pick]['log']):
                    self.state='shelf'
                    self.cursor=self.pick

        if self.city_site is not None and self.state=='walk' and self.hood!=self.city_site:
            self.hood=self.city_site
            self.audio.style=self.hood*3%len(STYLE)
        self.advance_scene(max(0,self.beat-previous))

    def advance_scene(self,delta):
        if hasattr(self,'stage'):
            direction=1 if self.state=='call' else -1 if self.state in ('answer','reply') else 0
            if self.state=='replay':
                direction=-1 if self.replay_answer else 1
            if direction!=self.direction:
                self.direction=direction
                self.from_pan=self.stage.pan
                self.pan_time=0.
                if direction and self.stage.auto:
                    self.audio.ui('handoff')
            if hasattr(self,'pan_time'):
                self.pan_time=u=min(1.,self.pan_time+delta/.86)
                self.stage.pan=self.from_pan+(direction-self.from_pan)*u*u*(3-2*u)
                self.stage.sweep=4*u*(1-u) if direction else 0.
        focused=self.state=='answer'
        self.focus_mix=max(0.,min(1.,self.focus_mix+delta*(2 if focused else -2)))
        if focused:
            self.motion+=delta/10
        else:
            # Keep the dance continuous. Repay only the fractional beat, never
            # fast-forward through the whole choreography after a long answer.
            self.motion+=delta
            lag=(self.beat-self.motion)%1
            if 1e-6<lag<1-1e-6:
                self.motion+=min(lag,delta*.55)

    def button(self,x,y,w,height,title,action,hot=None,selected=False,size=21):
        mx,my=self.mouse
        hover=x<=mx<x+w and y<=my<y+height
        color=LIME if selected else GOLD if hover else CARD
        accent=NEON[(int(x//49)+int(y//40))%4]
        sticker(x,y,w,height,color,accent if not hover else PAPER)
        if action[0]=='commit' and hot and 49<=hot<=52:
            sticker(x+7,y+4,45,height-8,accent,INK)
            label(str(hot-48),x+21,y+(height-29)/2,25,INK,25,True)
            title=title[4:]
            x,w=x+49,w-49
        lines=title.count('\n')+1
        label(title,x+12,y+(height-(size+4)*lines)/2+1,size,INK if selected or hover else PAPER,w-24,True)
        if (hover and self.click or hot and key(hot)) and self.action is None:
            self.action=action

    def end_export(self,success):
        job=self.export
        self.export=None
        self.state='shelf'
        self.cursor=self.pick
        self.notice='Извозот е откажан.'
        try:
            job.finish(self.audio,success)
            if success:
                self.notice='Зачувано во rap battles / '+job.path.name
        except OSError as exc:
            print(exc)
            self.notice='Не успеа снимањето на видеото.'

    def capture(self,texture):
        if not self.export:
            return
        try:
            self.export.frame(self.audio,texture)
        except OSError as exc:
            print(exc)
            self.end_export(False)
            self.notice='Не успеа снимањето на видеото.'

    def progress(self):
        if self.export:
            box(390,15,500,60,INK)
            label(f'Извоз на видео   {self.cursor+1} / {len(self.tapes[self.pick]["log"])}     ESC   Откажи',
                  418,32,22,LIME,451,True)

    def act(self,action):
        tag,arg=action
        if tag=='export':
            from sandboxes.activities.rap.video import Export
            try:
                self.export=Export(ROOT/'rap battles',self.audio)
            except (OSError,AttributeError) as exc:
                print(exc)
                self.notice='Провери ги Media Foundation и просторот за видеото.'
                return
            self.pause=''
            self.beat=self.motion=self.focus_mix=0.
            self.stage.pan=self.stage.sweep=self.direction=0
            tag='replay'
        if tag not in ('tile','undo','commit'):
            self.audio.ui(tag if tag in self.audio.ui_sounds else 'menu')
        if tag=='state':
            if self.approach:
                self.z=2.42
                self.approach=0.
                self.moving=False
            self.state=arg
            self.age=0
            self.cursor=self.hood if arg=='songs' else len(self.tapes)-1 if arg=='shelf' else 0
        elif tag=='hood':
            self.hood=(self.hood+arg)%len(CREWS)
            self.first=None
            self.audio.style=(self.hood*3)%len(STYLE)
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
            self.break_end=None
            self.pick=arg
            tape=self.tapes[arg]
            self.hood,self.rival,self.mode=tape['hood'],tape['rival'],tape['mode']
            self.audio.style=tape['style']
            self.audio.bpm=TEMPO[self.rival]
            self.first=None
            self.replay_answer=False
            self.state='replay'
            self.cursor=self.age=0
        elif tag=='tile':
            before=len(self.b.used)
            self.b.toggle(arg)
            if before!=len(self.b.used):
                self.audio.ui('undo' if before>len(self.b.used) else 'pick')
        elif tag=='undo' and self.b.used:
            self.b.used.pop()
            self.audio.ui('undo')
        elif tag=='commit':
            self.commit(arg)

    def draw(self,ui=None):
        self.action=None
        self.mouse=(ui.x,ui.y) if ui else (r.get_mouse_x(),r.get_mouse_y())
        self.click=ui.click if ui else r.is_mouse_button_pressed(0)
        state=self.state
        ambient=state in ('walk','watch')
        turn=self.bar//4
        rival=turn%3 if ambient else self.rival
        mx,my=self.mouse
        preview=next((i for i in range(3) if state=='setup' and 474<=my<514
                      and 38+405*i<=mx<431+405*i),None)
        if preview is not None:
            rival=preview
        if state=='walk':
            brake=ease(1-self.approach/.56) if self.approach else 0.
            heading=self.heading-40*brake if self.moving else 140
            player=(self.x,self.z,self.stride if self.moving else None,heading,brake)
        else:
            player=(-.94,0,None,87 if state=='watch' else 115,0.)
        speaking=state=='reply' and self.last['quality']>=0 or state=='replay' and self.replay_answer
        energy=state=='reply' and self.last['quality']==2 or state=='result' and self.tapes[-1]['won']
        focus=.15 if state=='answer' else .39 if state!='walk' else .56
        self.stage.focus+=.14*(max(focus,1.35-.24*self.stage.distance)-self.stage.focus)
        self.stage.draw(self.hood,self.beat,player,rival,8 if speaking else rival,energy,
                        state=='result' and .6<self.age<2,ambient,turn,
                        self.beat-self.bar_start if self.bar%4==0 else 4,self.audio.level,self.motion,self.focus_mix,preview is not None)
        if preview is not None and not self.pause:
            x=max(100,min(1180,int(self.stage.mark.x)))
            y=max(159,min(344,int(self.stage.mark.y)))
            for side in (-1,1):
                edge=x+side*83
                box(edge,y-48,4,96,GOLD)
                for dy in (-48,44):
                    box(min(edge,edge-15*side),y+dy,19,4,GOLD)
            box(x-81,y-78,166,28,INK)
            label(self.name(rival),x-71,y-75,17,GOLD,145,True)
        if state=='answer' and self.mode==2:
            box(18,85,486,33,INK)
            label(self.b.title,32,89,20,GOLD,450,True)
        if self.focus_mix:
            shade=(14,9,38,round(138*self.focus_mix))
            r.draw_rectangle_gradient_h(0,0,350,720,shade,r.BLANK)
            r.draw_rectangle_gradient_h(930,0,350,720,r.BLANK,shade)
            r.draw_rectangle_gradient_v(0,230,1280,380,r.BLANK,shade)
            for i in range(46):
                phase=self.motion*.61+i*2.39
                x=(i*181+27*math.sin(phase))%1280
                y=81+(i*113-self.motion*(23+i%8))%560
                alpha=round((136+72*math.sin(phase))*self.focus_mix)
                r.draw_circle(int(x),int(y),1.25+i%3,(*NEON[i%4][:3],alpha))
            if state=='answer':
                box(1059,85,202,34,INK)
                label('ФОКУС   1/10',1074,89,22,NEON[0],176,True)
        sticker(18,16,1244,59,INK,NEON[1])
        # Spray crown on the left margin, with two overshot strokes.
        pts=((8,38),(11,18),(20,28),(26,10),(30,28),(39,19),(31,39),(8,42))
        for a,b in zip(pts,pts[1:]):
            r.draw_line_ex(a,b,3,LIME)
        for j in range(13):
            r.draw_circle(9+j*31%19,45+j*13%27,1+j%2,NEON[j%4])
        label('МЕЃУ БЛОКОВИ',38,24,33,LIME,252,'cond')
        label(self.crew[0].upper(),310,32,22,PAPER,237,True)
        label(f'{STYLE[self.audio.style]}  /  {self.audio.bpm} BPM',564,33,19,GOLD,205,True)
        if state=='answer' and self.mode==2:
            b=self.b
            seconds=math.ceil((b.limit-self.elapsed)*60/b.bpm*(2 if self.slow else 1))
            clock='БЕЗ РОК' if self.debug else f'{seconds} с'
            label(f'{len(b.log)+1}/{b.rounds}     {clock}     {b.score} / {b.target}',806,31,22,PAPER,415,True)
        else:
            label(('ТИШИНА   ' if self.audio.mute or not self.audio.stream else '')+
                  ('×2 ВРЕМЕ   ' if self.slow else '')+'H  Помош    B  Бит    ESC  Назад',780,34,17,GREY,461)
        # The two markers meet on the downbeat. Keep all hit regions still.
        cue=LIME if state=='answer' or speaking else GOLD
        pos=round(109*(1-self.beat%1))
        box(528,66,224,2,CARD)
        for side in (-1,1):
            box(638+side*pos,63,5,8,cue)
        for i in range(4):
            box(391+16*i,65,12,4,cue if int(self.beat)%4==i else CARD)
        box(638,61,5,12,cue if self.beat%1<.14 else PAPER)
        if self.pause:
            self.overlay()
            return
        text=''
        if ambient:
            song=self.hood*5+turn%5 if turn%10<5 else (self.hood*5+turn)%len(TRACKS)
            data=TRACKS[song]
            bar=self.bar%4
            part=1+(turn//5%PARTS)*3
            # Give banter its own call and answer. Keep it out of the story and tile bank.
            setlist=HOOKS[song]+data[part:part+2]
            if turn%2:
                calls=pickups(self.hood,rival)
                setlist[:2]=calls[(turn+101*self.hood)%len(calls)]
            text=setlist[bar]
            if bar<3 and self.prefetched!=(song,bar,turn):
                self.prefetched=(song,bar,turn)
                self.audio.speech.prefetch(setlist[bar+1],speaker(self.stage.keys[rival],self.name(rival)))
        elif state in ('call','reply'):
            text=self.b.call if state=='call' else self.last['reply']
        elif state=='replay':
            text=self.tapes[self.pick]['log'][self.cursor]['reply' if speaking else 'call']
        who=speaker(self.stage.keys[8],'player') if speaking else speaker(self.stage.keys[rival],self.name(rival))
        self.audio.mic(text,who)
        if speaking and self.mode in (1,3) and self.audio.take:
            row=self.tapes[self.pick]['log'][self.cursor] if state=='replay' else self.last
            done=self.audio.take.index
            if self.heard<done<len(row['reply'].splitlines()):
                self.heard=done
                grade=row['grades'][done-1] if self.mode==3 else row['quality']
                self.audio.reaction(grade)
                self.stage.response=(grade,self.motion)
        if state=='call' and self.prefetched!=self.b.best:
            self.prefetched=self.b.best
            player_voice=speaker(self.stage.keys[8],'player')
            for line in (self.b.best+'\n'+self.b.close).splitlines():
                self.audio.speech.prefetch(line,player_voice)
        if state=='reply' and self.prefetched!=self.b.call:
            self.prefetched=self.b.call
            start=len(self.b.log)*WIDTH[self.mode]
            opponent=speaker(self.stage.keys[rival],self.name(rival))
            for line,_,_ in self.b.script[start:start+WIDTH[self.mode]]:
                self.audio.speech.prefetch(line,opponent)
        if ambient and self.approach:
            pasteup(18,608,1244,94)
            label(self.name(rival)+'   /   '+text,39,613,25,PAPER,1190,True)
            label('W A S D   Движи се',39,655,21,LIME,466,True)
            self.button(687,650,240,40,'E   Гледај',('state','watch'),r.KEY_E)
            self.button(942,650,298,40,'U   Фати микрофон',('state','setup'),r.KEY_U,True)
        elif ambient:
            pasteup(18,532,1244,170)
            label(self.name(rival)+'   /   '+data[0],39,542,21,GOLD,770,True)
            label(text,39,566,30,PAPER,1190,True)
            for i in range(16):
                box(968+i*17,548,13,12,LIME if i<=bar*4+min(3,int(self.beat-self.bar_start)) else CARD)
            if self.z<=2.6 or state=='watch':
                self.button(39,607,291,40,'U   Фати микрофон',('state','setup'),r.KEY_U,True)
                if state=='walk':
                    self.button(342,607,225,40,'E   Гледај',('state','watch'),r.KEY_E)
                else:
                    dancers=self.name(5)+(' и '+self.name(6) if self.stage.partner else '')
                    label('Грамофон  '+self.name(3)+'    Битбокс  '+self.name(4)+'    Брејк  '+dancers,347,615,20,GREY,871)
            else:
                label('W A S D    Дојди поблиску  /  Ај од клупа на микрофон!',39,613,23,LIME,680,True)
            if state=='walk' and self.city_site is None:
                self.button(752,607,239,40,'Q   Претходно маало',('hood',-1),r.KEY_Q,size=18)
                self.button(1002,607,238,40,'E   Следно маало' if self.z>2.6 else 'F   Следно маало',
                            ('hood',1),r.KEY_E if self.z>2.6 else r.KEY_F,size=18)
            wins=len({(t['hood'],t['rival'],t['mode']) for t in self.tapes if t['won']})
            bench=self.name(7) if self.stage.partner else self.name(6)+' и '+self.name(7)
            label(f'Турнеја   {wins} / {12*len(CREWS)}    •    Клупа   '+bench,39,663,18,GREY,815)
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
        pasteup(18,433,1244,269)
        label('ИЗБЕРИ ПРОТИВНИК',53,438,27,GOLD,450,'cond')
        past=[t for t in self.tapes if t['hood']==self.hood and t['rival']==self.rival]
        if past:
            row=max(past[-1]['log'],key=lambda a:a['points'])
            label('Уште ја вртиме „'+row['title']+'“!' if past[-1]['won'] else
                  'Ај пак, овојпат без кочница кај „'+row['title']+'“.',464,444,19,LIME,765)
        for i,level in enumerate(('Лесно','Средно','Тешко')):
            x=38+405*i
            self.button(x,474,393,40,f'{i+1}   {self.name(i)}   /   {level}',('rival',i),49+i,self.rival==i)
            label(self.crew[i+1].split(':')[1],x,517,17,GREY,390)
            for m in range(4):
                if any(t['won'] and (t['hood'],t['rival'],t['mode'])==(self.hood,i,m) for t in self.tapes):
                    box(x+m*98,539,94,4,LIME)
        for i,mode in enumerate(MODES):
            self.button(38+303*i,550,291,40,str(i+4)+'   '+mode,('mode',i),52+i,i==self.mode,19)
        best=max((t['score'] for t in self.tapes if (t['hood'],t['rival'],t['mode'])==
                  (self.hood,self.rival,self.mode)),default=0)
        label(('Еден стих од четири','Една строфа од четири','Од зборови до еден стих',
               'Избери четири стиха по ред')[self.mode]+
              f'     /     Цел  {target(self.mode,self.rival)}     /     Рекорд  {best}',39,598,19,PAPER)
        self.button(38,634,686,46,'F   Тема  /  '+('Маалски микс' if self.first is None else TRACKS[self.first][0]),
                    ('state','songs'),r.KEY_F)
        self.button(738,634,500,46,f'ENTER    Почни  •  {16//WIDTH[self.mode]} рунди',('go',0),r.KEY_ENTER,True)

    def songs(self):
        box(18,108,1244,607,INK)
        label('ПРВА ПЕСНА   /   '+CREWS[self.cursor][0],39,130,30,GOLD,1000,True)
        for i in range(5):
            n=self.cursor*5+i
            self.button(38,201+i*77,1200,66,TRACKS[n][0]+'    /    '+TRACKS[n][1],('select',n),49+i,n==self.first,22)
        self.button(38,613,310,61,'Q   Претходни',('page',-1 if self.cursor else len(CREWS)-1),r.KEY_Q)
        self.button(360,613,310,61,'E   Следни',('page',1 if self.cursor<len(CREWS)-1 else 1-len(CREWS)),r.KEY_E)
        self.button(682,613,556,61,'0   Маалски микс',('select',None),48)

    def lyrics(self,y):
        b=self.b
        calls=b.call.splitlines()
        active=min(len(calls)-1,len(b.used)) if self.mode==3 else len(calls)-1
        context=[]
        if b.log:
            prev=b.log[-1]
            context=[self.name(self.rival)+'   '+prev['call'].splitlines()[-1],
                     'ТИ   '+prev['reply'].splitlines()[-1]]
        context=(context+calls[:active])[-2:]
        for j,line in enumerate(reversed(context)):
            box(46,y-73-25*j,1080,25,(14,12,24,179))
            label(line,60,y-73-25*j,20,GREY,1050)
        sticker(33,y-49,1215,46,INK,NEON[1])
        sticker(35,y-49,179,46,GOLD,NEON[1])
        label(self.name(self.rival),53,y-41,22,INK,142,'cond')
        label(calls[active],222,y-42,27,PAPER,995,True)

    def bubbles(self,slots):
        # Keep each physical tile's identity, including repeated words.
        now=time.perf_counter()
        for i in sorted(slots,key=lambda i:i in self.b.used):
            x,y,w,h,size=slots[i]
            target=(x,y,w)
            last,origin,start=self.positions.get(i,(target,target,now))
            if last!=target:
                origin,start=last,now
            self.positions[i]=(target,origin,start)
            t=min(1,(now-start)/.20)
            u=1-(1-t)**3
            left,top,width=[a+(b-a)*u for a,b in zip(origin,target)]
            if origin!=target:
                top-=math.sin(math.pi*t)*12
            hover=x<=self.mouse[0]<x+w and y<=self.mouse[1]<y+h
            selected=i in self.b.used
            word=self.b.options[i]
            accent=WORD_INK[GRAMMAR[word]] if self.mode==2 else NEON[i%4]
            tint=accent if self.mode==2 else PAPER if hover else LIME if selected else accent
            sticker(left,top-2*hover,width,h,tint,PAPER if hover or selected else (74,40,107,255))
            face='cond' if self.mode==3 and font.measure_text(word,18,True)>width-15 else True
            offset=max(7,(width-font.measure_text(word,size,face))/2)
            label(word,left+offset,top+(h-size-5)/2-2*hover,size,(7,5,14,255),width-14,face)
            if hover and self.click:
                self.action=('tile',i)

    def finish_line(self,remaining):
        b=self.b
        y=526
        self.lyrics(y-3)
        pasteup(18,y,1244,179)
        box(36,y,1208*remaining,4,LIME if remaining>.25 else PINK)
        prefix=b.best.rsplit(' ',3)[0]
        label(prefix,46,545,29,PAPER,506,True)
        slots={}
        for j in range(3):
            x=565+224*j
            if j<len(b.used):
                slots[b.used[j]]=(x,541,216,43,29)
            else:
                box(x,542,215,42,CARD)
                box(x,581,215,3,GOLD if j==len(b.used) else GREY)
                label(str(j+1),x+99,549,22,GREY,32,True)
        for i in range(4):
            x=107+269*i
            if i not in slots:
                slots[i]=(x,596,258,47,33)
            else:
                box(x,596,258,44,CARD)
        self.bubbles(slots)
        picked=[b.options[i] for i in b.used]
        goal=words(b.best)[-3:]
        hint='Последниот збор е твој. Кликни за да го додадеш.'
        if picked!=goal[:len(picked)]:
            hint='Провери го редот. Кликни на зборот за да го вратиш.'
        elif len(picked)==3:
            hint='Го имаш стихот! Притисни ENTER.'
        elif len(picked)<2:
            hint='Првите два збора ќе се наредат сами ако почекаш.'
            if self.debug:
                hint='Проба без време. Избери три збора по ред.'
            if self.hint:
                hint='Следно  „'+goal[len(picked)]+'“    •    '+hint
        label(hint,40,663,20,PAPER,842,True)
        self.erase(883,660,139)
        if len(picked)==3:
            self.button(1030,658,205,39,'ENTER   Кажи!',('commit',0),r.KEY_ENTER,True,20)

    def erase(self,x,y,w,verse=False):
        if not self.b.used:
            return
        mx,my=self.mouse
        hot=x<=mx<x+w and y<=my<y+34
        color=PINK if hot else NEON[0]
        sticker(x,y,w,34,color if hot else CARD,PAPER if hot else color)
        ink=INK if hot else color
        # Backspace keycap, with an X inside.
        for a,b in (((8,17),(15,9)),((15,9),(31,9)),((31,9),(31,25)),
                    ((31,25),(15,25)),((15,25),(8,17)),((19,14),(25,20)),((19,20),(25,14))):
            r.draw_line_ex((x+a[0],y+a[1]),(x+b[0],y+b[1]),2,ink)
        label('Тргни последен стих' if verse else 'Тргни збор',x+38,y+6,18,ink,w-45,True)
        if (hot and self.click or key(r.KEY_BACKSPACE)) and self.action is None:
            self.action=('undo',0)

    def word_bank(self,remaining):
        b=self.b
        if b.prefix:
            self.finish_line(remaining)
            return
        rows=tile_rows(b.options)
        y=702-71-41*len(rows)
        self.lyrics(y-3)
        pasteup(18,y,1244,710-y)
        color=PINK if remaining<.25 else LIME
        box(38,y,1204,4,CARD)
        box(38,y,1204*remaining,4,color)
        built=b.used
        slots={}
        widths=[font.measure_text(b.options[i],21,True)+22 for i in built]
        scale=min(1,864/max(1,sum(widths)))
        x=40
        for i,w in zip(built,widths):
            slots[i]=(x,y+8,w*scale-3,35,23)
            x+=w*scale
        if not built:
            for i in range(len(words(b.best))):
                step=875/len(words(b.best))
                box(43+i*step,y+39,step-7,3,NEON[0] if not i else GREY)
        self.erase(914,y+8,129)
        if built:
            self.button(1051,y+7,185,36,'ENTER   Кажи!',('commit',0),r.KEY_ENTER,True,16)
        else:
            label('ENTER   Кажи!',1063,y+14,16,GREY,145,True)
        for j,row in enumerate(rows):
            extra=min(42,(1200-sum(w+7 for _,w in row))/len(row))
            x=640-(sum(w+7+extra for _,w in row)-7)//2
            top=y+49+41*j
            for i,w in row:
                w+=extra
                if i not in slots:
                    slots[i]=(x,top,w,36,24)
                else:
                    r.draw_rectangle_rounded((x,top,w,30),.75,6,CARD)
                x+=w+7
        self.bubbles(slots)
        good=words(b.best)
        hint=f'{len(b.used)} / {len(good)}    •    G  Помош'
        if b.rival==1 and not b.used and not b.assisted and not self.debug:
            hint+='    •    Првиот збор ќе се додаде сам.'
        if self.hint:
            picked=[b.options[i] for i in b.used]
            if picked!=good[:len(picked)]:
                hint='Тргни збор. Провери го редот.'
            else:
                hint='Следно   '+good[len(picked)] if len(picked)<len(good) else 'Кажи го!'
        label(hint,40,678,19,PAPER,1190)

    def question(self):
        b=self.b
        ready=self.state=='answer'
        remaining=1-self.elapsed/b.limit if ready else 1
        color=PINK if remaining<.25 else LIME
        if ready and self.mode==2:
            self.word_bank(remaining)
            return
        seconds=math.ceil(remaining*b.limit*60/b.bpm*(2 if self.slow else 1))
        clock='БЕЗ РОК' if self.debug else f'{seconds} с'
        if not ready:
            y=616-31*len(b.call.split('\n'))
        else:
            y=(468,398,0,510-33*(len(b.options)//2))[self.mode]
            self.lyrics(y)
        pasteup(18,y,1244,708-y)
        box(44,y,1192*remaining,4,color)
        label(f'{len(b.log)+1} / {b.rounds}    {self.name(self.rival)}   •   {b.title}',46,y+10,18,GOLD,875,True)
        label((f'ТИ   {clock}' if ready else 'Слушај…')+f'      {b.score} / {b.target}',985,y+10,18,color,247,True)
        if not ready:
            label(b.call,46,y+39,26,PAPER,1180,True)
            label(MODES[self.mode]+'   /   '+('Погоди ја поентата и римата.' if self.mode<2 else
                  'Кликни по ред. Повторен клик го враќа изборот.'),46,665,18,LIME)
            return
        if self.mode<2:
            for i,title in enumerate(b.options):
                if self.mode==0:
                    x,v,w,h=44,y+36+i*49,1192,44
                else:
                    x,v,w,h=44,y+36+i*67,1192,62
                self.button(x,v,w,h,str(i+1)+'   '+title,('commit',i),49+i,size=26)
            return
        slots={}
        for i,line in enumerate(b.call.splitlines()):
            label(str(i+1)+'   '+line,40,y+35+i*28,21,GOLD if i==len(b.used) else GREY,590,True)
            if i<len(b.used):
                slots[b.used[i]]=(641,y+34+i*28,598,27,21)
            else:
                box(650,y+57+i*28,580,1,CARD)
        for i,line in enumerate(b.options):
            x,top=39+603*(i%2),y+150+33*(i//2)
            if i not in slots:
                slots[i]=(x,top,596,31,23)
            else:
                r.draw_rectangle_rounded((x,top,596,29),.65,6,CARD)
        self.bubbles(slots)
        self.erase(46,662,216,True)
        if len(b.used)==4:
            self.button(1026,662,208,32,'ENTER    Кажи го!',('commit',0),r.KEY_ENTER,True,16)
        instruction=f'{len(b.used)} од 4    G   Помош'
        if self.hint and len(b.used)<4:
            instruction='Барај крај на  „'+words(b.best.split('\n')[len(b.used)])[-1]+'“'
        label(instruction,290,668,17,GREY,715)

    def verdict_pop(self,text,color,top,t,speed,grade):
        # Spring open over the circle, settle into the score rail before the next bar.
        text=text.upper()
        if not self.stage.auto:
            t=1.
        u=max(0.,(t-.64)/.36)
        settle=u*u*(3-2*u)
        pop=min(1.,t*5)
        scale=.26+.74*(1-(1-pop)**3)+.21*math.sin(math.pi*pop)
        width=font.measure_text(text,80,'cond')
        size=min(84+13*speed,80*980/max(1,width))*scale
        size=round(size+(min(30,80*440/max(1,width))-size)*settle)
        w=font.measure_text(text,size,'cond')
        x=640+(730-640)*settle-w*.5
        y=338+(top+29-338)*settle-size*.5
        if grade<=0:
            x+=13*math.sin(32*t)*(1-t)**3
        if t<1:
            pad=24*(1-settle)
            sticker(x-pad,y-pad*.55,w+2*pad,size+1.15*pad,INK,color)
            for i in range(16):
                a=i*math.pi/8
                radius=(.7+.48*pop)*(1-settle)
                dx,dy=(w*.58+44)*math.cos(a),116*math.sin(a)
                r.draw_line_ex((640+dx*radius,338+dy*radius),
                               (640+dx*radius*1.14,338+dy*radius*1.14),
                               2+i%4,(*color[:3],round(243*(1-t))))
        for dx,dy,ink in ((3,4,(61,26,80,255)),(-2,-2,INK),(0,0,color)):
            font.draw_text(text,x+dx,y+dy,size,ink,'cond')

    def feedback(self):
        replay=self.state=='replay'
        row=self.tapes[self.pick]['log'][self.cursor] if replay else self.last
        if replay and not self.replay_answer:
            top=495 if self.mode==3 else 550
            box(18,top,1244,710-top,INK)
            box(18,top,1244,5,GOLD)
            label(self.name(self.rival)+'   /   '+row['title'],38,top+14,25,GOLD,1180,True)
            label(row['call'],38,top+54,29,PAPER,1180,True)
            return
        q=row['quality']
        verdict=row.get('verdict') or verdicts(row)[0]
        color=(PINK,GOLD,LIME,PINK)[q]
        speed=row.get('speed',0)
        progress=min(1.,self.age/1.35)
        fade=(1-progress)**2
        shake=0 if not self.stage.auto or q>0 else 10*math.sin(29*progress)*fade
        top=483 if self.mode==3 else 486 if self.mode==1 else 542
        if not replay and self.stage.auto:
            top+=int(fade*5*math.cos(progress*15))
            # Burst, short arc, or falling fragments, graded by speed and accuracy.
            if progress<1:
                for i in range(10+int(11*speed)+6*max(q,0)):
                    a=i*2.4
                    spread=(80+110*speed+i%5*20)*progress
                    x=640+math.cos(a)*spread
                    y=top-58+(math.sin(a)*spread*.57 if q==2 else
                              -80*math.sin(progress*math.pi) if q==1 else 120*progress-85)
                    box(x,y,5+i%9,4+i%4,(*color[:3],round(245*(1-progress))))
                if q==2:
                    r.draw_circle_lines(640,top-58,spread,(*color[:3],int(200*fade)))
        pasteup(18+shake,top,1244,710-top)
        box(18+shake,top,1244,5,color)
        title=('СНИМКА   /   ' if replay else '')+row['title']
        label(title,38+shake,top+14,25,PAPER,446,True)
        self.verdict_pop(verdict,color,top,progress,speed,q)
        size=31+int(13*fade) if self.stage.auto else 31
        points=row['points']
        if not replay and self.stage.auto:
            points=round(points*min(1,progress*3))
        label(f'+{points}',1110+shake,top+10,size,color,129,True)
        box(990,top+23,103,10,CARD)
        box(990,top+23,103*speed*(1-fade),10,color)
        show_call=q==2 or replay
        other=self.name(self.rival) if show_call else 'ПРОБАЈ ВАКА'
        reference=row['call' if show_call else 'best']
        if self.mode==3:
            label('ТИ',38,top+51,19,GREY,540,True)
            label(other,648,top+51,19,GREY,565,True)
            label(row['reply'],38,top+74,22,PAPER,590,True)
            label(reference,648,top+74,22,LIME,590,True)
        else:
            for i,(name,line) in enumerate((('ТИ',row['reply']),(other,reference))):
                y=top+55+i*(64 if self.mode==1 else 36)
                label(name,38,y+3,19,GREY,169,True)
                label(line,218,y,25,LIME if i else PAPER,1010,True)
        if self.mode==3:
            for i,g in enumerate(row['grades']):
                tint=(PINK,GOLD,LIME,GREY)[g]
                box(38+295*i,692,280*max(0,min(1,progress*6-i)),4,tint)
                label(('Промашено','Блиску','Точно','Време')[g],38+295*i,670,18,tint,272,True)
        elif q==1:
            label('Два од три збора се на место.' if self.mode==2 and self.rival==0 else 'Блиску си. Провери ја поентата.',38,676,21,GOLD)
        elif q==2:
            label(f'Брзина   +{max(0,row["points"]-80)}   /   40',38,676,20,color)
        else:
            label('Следниот стих ти е шанса за пресврт.',38,676,20,color)

    def shelf(self):
        result=self.state=='result'
        i=len(self.tapes)-1 if result else self.cursor
        t=self.tapes[i]
        pasteup(18,377,1244,325)
        crew=CREWS[t['hood']]
        label(('ПОБЕДА' if t['won'] else 'РЕВАНШ?')+f"   /   {t['score']}    •    "+crew[0]+
              '   ×   '+crew[t['rival']+1].split(':')[0]+'    /    '+MODES[t['mode']],38,395,29,LIME,1180,True)
        best=max(t['log'],key=lambda a:a['points'])
        label('Клупата памти   /   '+best['title'],38,448,18,GOLD,387,True)
        for k,row in enumerate(t['log']):
            x=435+k*50
            box(x,453,46,30,(PINK,GOLD,LIME,GREY)[row['quality']])
            label(str(row['points']),x+6,457,17,INK,35,True)
        label(best['reply'],38,484,22,PAPER,1160,True)
        label(self.notice or f'Снимка   {i+1} / {len(self.tapes)}',38,596,17,GREY)
        self.button(911,584,327,41,'X    Извези видео   •   MP4',('export',i),r.KEY_X,size=20)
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
        pasteup(122,139,1036,430)
        if self.pause=='leave':
            label('Остави го микрофонот?',166,221,36,GOLD,950,True)
            label('Y    Прекини без снимка      ESC    Продолжи',166,340,26)
            return
        label('ОД КЛУПА ДО МИКРОФОН',166,176,35,LIME,950,'cond')
        label('Фати ја поентата, па римата. Брз точен одговор носи до 120 поени.\n'
              '1–4 или клик за одговор. Кликни зборови за стих или 4 стиха за строфа.\n'
              'Клик врз избран збор или стих го враќа назад. ENTER за потврда.\n'
              'T   Двојно време без казна     M   Тишина     V   Глас     B   Бит\n'
              '← →   Камера     Тркалце   Зум     C   Движење     R   Почетен поглед\n'
              'L   Детали     N   Ден и ноќ     H   Продолжи',166,247,23,PAPER,940)
        label('Во фокус дворот забавува десетпати. Битот и времето си течат.',166,477,24,GOLD,950,True)


class Scene(Game):
    """Use the host window, audio level and letterboxed pointer coordinates."""
    def __init__(self,sim,data,site,seed):
        super().__init__()
        if sim is not None:
            self.city_site=self.hood=site
            self.audio.style=site*3%len(STYLE)
            self.stage.night=sim.clock.dark>.5
            self.z=2.3
            self.state='watch'
        else:
            self.opening()
        self.target=r.load_render_texture(1280,720)
        r.set_texture_filter(self.target.texture,r.TEXTURE_FILTER_BILINEAR)

    def prepare(self,volume):
        self.audio.master=volume

    def frame(self,ui,dt):
        if not dt and not self.export:
            self.pause='help'
        self.tick(dt)
        if self.quit:
            return False
        exporting=self.export
        r.end_mode_2d()
        try:
            # Loading a crew renders the mural into its own texture first.
            self.stage.load(self.hood)
            r.begin_texture_mode(self.target)
            try:
                self.draw(ui)
            finally:
                r.end_texture_mode()
            if exporting:
                self.capture(self.target.texture)
        finally:
            r.begin_mode_2d(ui.camera)
        r.draw_texture_rec(self.target.texture,(0,0,1280,-720),(0,0),r.WHITE)
        self.progress()
        return True

    def close(self):
        if self.export:
            self.end_export(False)
        self.audio.close()
        self.stage.close()
        r.unload_render_texture(self.target)


def main():
    from sandboxes.runtime.manager import Canvas
    r.set_config_flags(r.FLAG_MSAA_4X_HINT|r.FLAG_WINDOW_RESIZABLE)
    r.init_window(1280,720,'Skopje 242 / Rap sandbox   •   F11 Fullscreen')
    r.set_window_min_size(800,450)
    r.set_exit_key(0)
    r.set_target_fps(60)
    font.load()
    game=Scene(None,None,'',1)
    clock=time.perf_counter()
    try:
        while not game.quit and not r.window_should_close():
            if key(r.KEY_F11) or (alt_down() and r.is_key_pressed(r.KEY_ENTER)):
                r.toggle_borderless_windowed()
            now=time.perf_counter()
            dt=min(.075,now-clock) if r.is_window_focused() else 0
            clock=now
            ui=Canvas()
            r.begin_drawing()
            r.clear_background((10,8,16,255))
            r.begin_mode_2d(ui.camera)
            game.frame(ui,dt)
            r.end_mode_2d()
            r.end_drawing()
    finally:
        game.close()
        r.close_window()


if __name__=='__main__':
    main()
