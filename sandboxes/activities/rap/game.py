"""Меѓу блокови • isolated local battle and mixtape shelf."""
import json
import math
import os
from pathlib import Path
import random
import re
import sys
import time

ROOT=Path(__file__).resolve().parents[3]
if __name__=='__main__':
    sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
import pyray as r
import font
from sandboxes.activities.rap.battle import Battle, CREWS, PARTS, HOOKS, TRACKS, TEMPO, MODES, STYLE, words, WIDTH, target, GRAMMAR, pickups, verdicts, local_tracks, VOLUMES, PAGE
from sandboxes.activities.rap.stage import Stage, Lens
from sandboxes.activities.rap.breaking import ease
from sandboxes.activities.rap.mix import Mix, speaker
from sandboxes.activities.rap.video import Export, FPS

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
            r.draw_circle(int(x+w-9-k*8),int(y+6+j*8),max(.5,2.4-k*.1), (76,56,112,90))
    for i,ink in enumerate((NEON[1],NEON[0],LIME)):
        r.draw_line_ex((x+15+i*11,y-13),(x+8+i*11,y+2),5,ink)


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
        self.read_hold=False
        self.slow=self.untimed=False
        self.dof=True
        self.detail=1.
        self.all_lines=False
        self.volume=0
        self.format_step=False
        self.heard=0
        self.lead_in=0.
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
        self.return_to_exit=False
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
        self.bar=4*rng.randrange(3*PAGE*VOLUMES)+rng.choice((1,2,3))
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
        self.all_lines=False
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

    def leave(self):
        self.state='setup'
        self.read_hold=False
        self.pause=''

    def call_reaction(self):
        # Give the opponent an occasional whoop or a quiet listening gesture.
        if random.random()<.42:
            self.audio.cue(random.choice(('wow','woo')))
        self.stage.response=(1,self.motion)

    def reading_beats(self,text):
        # The longest verse needs room even when speech is unavailable.
        return max(6,4*len(text.splitlines()),math.ceil(len(words(text))*.52))

    def applause(self,row):
        # Leave a two-beat pocket after the final word.
        if self.break_end is None:
            self.break_end=self.age+2.
            self.audio.reaction(row['quality'],row.get('speed',0),row['comeback'])
            self.stage.response=(row['quality'],self.motion)
        return self.age>=self.break_end

    def tick(self,dt):
        s=self.stage
        if self.export:
            if key(r.KEY_ESCAPE):
                self.end_export(False)
                return
            if self.export.waiting is not None:
                return
            self.update_clock(1/FPS)
            if self.state!='replay':
                self.end_export(True)
            return
        if self.pause=='exit':
            if key(r.KEY_ESCAPE):
                self.pause=''
            elif key(r.KEY_Y):
                self.quit=True
            self.audio.pause=bool(self.pause or self.read_hold)
            return
        if key(r.KEY_SPACE) and not self.pause and self.state in ('call','answer','reply','watch','replay'):
            self.read_hold=not self.read_hold
        if key(r.KEY_H):
            self.pause='' if self.pause else 'help'
        if key(r.KEY_ESCAPE):
            if self.pause:
                self.pause=''
            elif self.read_hold:
                self.read_hold=False
            elif self.state in ('call','answer','reply'):
                self.pause='leave'
            elif self.state=='walk':
                self.pause='exit'
                self.audio.pause=True
                return
            elif self.state=='setup' and self.format_step:
                self.format_step=False
            elif self.state in ('setup','watch','result','shelf','replay'):
                self.state='walk'
            else:
                self.state='setup'
        if self.pause=='leave' and key(r.KEY_Y):
            self.leave()
        if key(r.KEY_G) and self.state=='answer' and not self.read_hold:
            self.audio.ui('help')
            self.hint=not self.hint
        if key(r.KEY_V):
            self.audio.vocals=not self.audio.vocals
        if key(r.KEY_M):
            self.audio.mute=not self.audio.mute
        if key(r.KEY_T):
            self.act(('pace',0))
        if key(r.KEY_TAB) and self.state=='answer' and self.mode==3 and not self.pause and not self.read_hold:
            self.act(('rack',0))
        if key(r.KEY_C):
            s.auto=not s.auto
        if key(r.KEY_O):
            self.dof=not self.dof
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
        self.audio.pause=bool(self.pause or self.read_hold)
        if self.audio.pause:
            return
        self.update_clock(dt)

    def update_clock(self,dt):
        previous=self.beat
        if self.audio.stream and self.audio.stream.active:
            self.beat=self.audio.position/30000
        else:
            self.beat+=dt*self.audio.bpm/60
        if self.state in ('walk','watch') and self.beat>=self.bar_start+6 and not self.audio.busy:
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
        if state=='call' and not self.audio.busy and self.age>=self.reading_beats(self.b.call):
            self.call_reaction()
            self.audio.ui('brake')
            self.state='answer'
            self.elapsed=0
            self.lead_in=1.35
            self.age=0.
        elif state=='answer' and not self.debug and not self.untimed:
            free=min(self.lead_in,dt)
            self.lead_in-=free
            self.elapsed+=(dt-free)*self.b.bpm/60*(.5 if self.slow else 1)
            if self.b.assist(self.elapsed):
                self.audio.ui('auto' if self.b.assisted==1 else 'second')
            if self.elapsed>=self.b.limit:
                self.commit()
        elif state=='reply' and not self.audio.busy and self.age>=self.reading_beats(self.last['reply']):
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
        elif state=='replay' and not self.audio.busy:
            row=self.tapes[self.pick]['log'][self.cursor]
            line=row['reply' if self.replay_answer else 'call']
            if self.export:
                # The last vocal block ends the shot. Silent exports keep a short caption beat.
                if not self.export.voiced and self.age<max(2,len(line.split())*.36):
                    self.advance_scene(max(0,self.beat-previous))
                    return
                if self.replay_answer:
                    self.audio.reaction(row['quality'],row.get('speed',0),row['comeback'])
                    self.stage.response=(row['quality'],self.motion)
                elif row['quality']==2:
                    self.audio.ui('go')
            elif self.age<self.reading_beats(line) or (self.replay_answer and not self.applause(row)):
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
                self.pan_time=u=min(1.,self.pan_time+delta/1.8)
                self.stage.pan=self.from_pan+(direction-self.from_pan)*u*u*(3-2*u)
                self.stage.sweep=4*u*(1-u) if direction else 0.
        focused=self.state=='answer'
        self.focus_mix=max(0.,min(1.,self.focus_mix+delta*(.82 if focused else -.82)))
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
        if self.return_to_exit:
            self.pause='exit'
            self.return_to_exit=False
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
        if tag not in ('tile','undo','commit','replay') and self.export is None:
            self.audio.ui(tag if tag in self.audio.ui_sounds else 'menu')
        if tag=='state':
            if self.approach:
                self.z=2.42
                self.approach=0.
                self.moving=False
            self.state=arg
            self.notice=''
            self.age=0
            self.cursor=self.hood if arg=='songs' else len(self.tapes)-1 if arg=='shelf' else 0
            if arg=='songs':
                self.volume=0
            if arg=='setup':
                self.format_step=False
        elif tag=='volume':
            self.volume=(self.volume+1)%VOLUMES
        elif tag=='pace':
            self.slow,self.untimed=not self.slow and not self.untimed,self.slow
        elif tag=='rack':
            self.all_lines=not self.all_lines
            self.positions.clear()
        elif tag=='hood':
            self.hood=(self.hood+arg)%len(CREWS)
            self.first=None
            self.audio.style=(self.hood*3)%len(STYLE)
        elif tag=='rival':
            self.format_step=True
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
            self.notice=''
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
            self.cursor=self.age=self.heard=0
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

    def draw(self,ui=None,resolve=False):
        self.action=None
        self.mouse=(ui.x,ui.y) if ui else (r.get_mouse_x(),r.get_mouse_y())
        self.click=ui.click if ui else r.is_mouse_button_pressed(0)
        state=self.state
        ambient=state in ('walk','watch')
        turn=self.bar//4
        rival=turn%3 if ambient else self.rival
        mx,my=self.mouse
        preview=next((i for i in range(3) if state=='setup' and not self.format_step and 474<=my<562
                      and 38+405*i<=mx<431+405*i),None)
        if state=='setup' and self.format_step:
            preview=rival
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
        self.stage.cut_fx=0.
        self.stage.shot=None
        if state=='replay':
            row=self.tapes[self.pick]['log'][self.cursor]
            performed=row['reply' if speaking else 'call']
            age=self.age if self.reading_beats(performed)>=12 else min(self.age,7.99)
            if self.export:
                energy=speaking and row['quality']==2
                age=self.age*1.6
                self.stage.cut_fx=math.exp(-self.age*4)+.20*math.exp(-(self.beat%1)*8)
            self.stage.shot=(self.cursor,speaking,age)
        elif state=='watch':
            # Give a handoff room to finish before pushing in on the next MC.
            self.stage.shot=(0 if self.bar%4<2 else 1,False,min(7.99,(self.bar%2)*4+(self.beat-self.bar_start)*2/3))
        focus=.15 if state=='answer' else .39 if state!='walk' else .56
        if self.stage.auto:
            self.stage.focus+=min(1.,r.get_frame_time()*4.6)*(max(focus,1.35-.24*self.stage.distance)-self.stage.focus)
        self.stage.draw(self.hood,self.beat,player,rival,8 if speaking else rival,energy,
                        state=='result' and .6<self.age<2,ambient,turn,
                        self.beat-self.bar_start if self.bar%4==0 else 4,self.audio.level,self.motion,self.focus_mix,preview is not None)
        self.audio.dog=bool(self.stage.dog and self.stage.extras)
        if resolve:
            r.end_texture_mode()
            r.begin_texture_mode(self.target)
            self.lens.resolve(self.stage)
        # 3D fills the whole target. The HUD keeps its 1280 x 720 layout on top.
        r.begin_mode_2d(r.Camera2D((0,0),(0,0),0,self.detail))
        try:
            self.hud(state,ambient,turn,rival,speaking,preview)
        finally:
            r.end_mode_2d()

    def hud(self,state,ambient,turn,rival,speaking,preview):
        if self.focus_mix:
            shade=(14,9,38,round(138*self.focus_mix))
            r.draw_rectangle_gradient_h(0,0,350,720,shade,r.BLANK)
            r.draw_rectangle_gradient_h(930,0,350,720,r.BLANK,shade)
            r.draw_rectangle_gradient_v(0,230,1280,380,r.BLANK,shade)
            for i in range(23 if self.stage.auto else 0):
                phase=self.motion*.61+i*2.39
                x=(i*181+27*math.sin(phase))%1280
                y=81+(i*113-self.motion*(23+i%8))%560
                alpha=round((136+72*math.sin(phase))*self.focus_mix)
                r.draw_circle(int(x),int(y),1.25+i%3,(*NEON[i%4][:3],alpha))
        self.header()
        if not self.pause and (state in ('walk','watch','call','answer','reply','replay') or preview is not None):
            mine=speaking or state=='answer'
            self.callout(8 if mine else rival, 'Ти си на ред' if state=='answer' else 'Ти' if mine else self.name(rival),mine)
        if self.pause:
            self.overlay()
            return
        text=''
        if ambient:
            tracks=local_tracks(self.hood)
            song=tracks[turn%len(tracks)]
            data=TRACKS[song]
            bar=self.bar%4
            part=1+(turn//len(tracks)%PARTS)*3
            # Give banter its own call and answer. Keep it out of the story and tile bank.
            setlist=HOOKS[song]+data[part:part+2]
            if turn%2:
                calls=pickups(self.hood,rival)
                # Each MC gets one warm-up per six turns. Stepping by the
                # raw turn number only reached one sixth of their material.
                setlist[:2]=calls[(turn//6+31*rival+101*self.hood)%len(calls)]
            text=setlist[bar]
            if bar<3 and self.prefetched!=(song,bar,turn):
                self.prefetched=(song,bar,turn)
                self.audio.speech.prefetch(setlist[bar+1],speaker(self.stage.keys[rival],self.name(rival)))
        elif state in ('call','reply'):
            text=self.b.call if state=='call' else self.last['reply']
        elif state=='replay':
            text=self.tapes[self.pick]['log'][self.cursor]['reply' if speaking else 'call']
        who=speaker(self.stage.keys[8],'player') if speaking else speaker(self.stage.keys[rival],self.name(rival))
        if not self.read_hold:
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
        if ambient:
            self.street_hud(text)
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
        if self.read_hold:
            sticker(463,22,354,51,INK,GOLD)
            label('Пауза   •   SPACE  Продолжи',483,33,21,GOLD,318,True)
        elif self.action:
            self.act(self.action)


    def header(self):
        state=self.state
        playing=state in ('answer','call','reply')
        replay=state=='replay'
        if playing:
            b=self.b
            count=min(b.rounds,len(b.log)+(state!='reply'))
            first=f'РУНДА  {count} / {b.rounds}'
            second=b.title
        elif replay:
            first=self.crew[0].upper()
            second=self.tapes[self.pick]['log'][self.cursor]['title']
        else:
            first='МЕЃУ БЛОКОВИ'
            second=self.crew[0]
        if replay:
            box(0,0,1280,25,(7,5,13,255))
            box(0,695,1280,25,(7,5,13,255))
        # A record and its label stay together as the shot changes.
        y=36 if replay else 19
        w=max(256,min(450,95+max(font.measure_text(second,19,True),font.measure_text(first,26,'cond'))))
        sticker(21,y,w,69,INK,NEON[1])
        r.draw_circle(61,y+32,23,(44,38,64,255))
        for radius in (15,18,22):
            r.draw_circle_lines(61,y+32,radius,(100,90,116,255))
        r.draw_circle(61,y+32,10,LIME)
        r.draw_circle(61,y+32,3,INK)
        phase=self.beat*math.pi/2 if self.stage.auto else 0.
        r.draw_circle(61+int(17*math.sin(phase)),y+32-int(17*math.cos(phase)),2,PAPER)
        label(first,94,y+1,26,LIME,w-84,'cond')
        label(second,94,y+33,19,PAPER,w-84,True)
        if replay:
            return
        if playing:
            sticker(959,y,300,69,INK,NEON[0])
            label(f'{b.score} / {b.target}',980,y+6,21,PAPER,143,True)
            box(980,y+46,252,6,CARD)
            box(980,y+46,252*min(1,b.score/b.target),6,LIME)
            if state=='answer':
                seconds=math.ceil((b.limit-self.elapsed)*60/b.bpm*(2 if self.slow else 1))
                clock='Без рок' if self.debug or self.untimed else f'{seconds} с'
                label(clock,1130,y+6,21,GOLD if seconds>5 or self.untimed or self.debug else PINK,110,True)
            else:
                label('Цел',1142,y+7,18,GREY,90,True)
        elif state in ('walk','watch','setup'):
            track='Без звук' if self.audio.mute else f'{STYLE[self.audio.style]}   {self.audio.bpm} BPM'
            sticker(960,20,298,44,INK,NEON[0])
            label(track,979,28,18,PAPER,154,True)
            label('H  Помош',1146,28,18,NEON[0],95,True)

    def callout(self,index,name,mine):
        head=self.stage.heads.get(index)
        if not head or not (4<head.x<1276 and -8<head.y<530):
            return
        accent=NEON[0] if mine else GOLD
        w=max(105,min(256,font.measure_text(name,22,True)+66))
        # Route the pointer to the outside of the face, below the corner HUD.
        side=1 if head.x<110+w or 640<=head.x<1160-w else -1
        left=min(1255-w,max(25,head.x+92 if side>0 else head.x-92-w))
        top=max(116,min(350,head.y-75))
        x=left+10 if side>0 else left+w-10
        end=(head.x+side*22,head.y-28)
        for width,ink in ((6,INK),(3,accent)):
            r.draw_line_ex((x,top+24),end,width,ink)
        r.draw_circle(int(end[0]),int(end[1]),5,accent)
        sticker(left,top,w,39,INK,accent)
        for i,k in enumerate((.5,.9,1,.7)):
            height=4+int((8+10*self.audio.level)*k)
            box(left+13+i*5,top+18-height/2,3,height,accent)
        label(name,left+41,top+4,22,accent,w-53,True)

    def street_hud(self,text):
        walk=self.state=='walk'
        near=self.z<=2.6 or bool(self.approach) or not walk
        # One lyric strip and one clearly separated row of actions.
        sticker(32,561,1216,57,INK,GOLD)
        label(text,57,570,29,PAPER,1164,True)
        if near:
            self.button(30,638,300,56,'U   Фати микрофон',('state','setup'),r.KEY_U,True,23)
            if walk:
                self.button(344,638,188,56,'E   Гледај',('state','watch'),r.KEY_E,size=22)
            else:
                dancers=self.name(5)+(' и '+self.name(6) if self.stage.partner else '')
                sticker(348,638,899,56,INK,NEON[0])
                label('Диџеј  '+self.name(3)+'     Битбокс  '+self.name(4)+'     Брејк  '+dancers,369,650,21,PAPER,851,True)
        if walk and self.approach:
            sticker(949,645,299,45,INK,NEON[0])
            label('W A S D    Движи се',971,654,19,NEON[0],254,True)
        elif walk:
            if not near:
                sticker(30,638,512,56,INK,NEON[0])
                label('W A S D    Пријди до микрофонот',52,651,22,PAPER,462,True)
            if self.city_site is None:
                self.button(589,640,205,51,'Q   ←  Маало',('hood',-1),r.KEY_Q,size=20)
                self.button(804,640,205,51,('F' if near else 'E')+'   Маало  →',('hood',1),r.KEY_F if near else r.KEY_E,size=20)
            if self.tapes:
                self.button(1020,640,227,51,'P   Снимки',('state','shelf'),r.KEY_P,size=20)

    def setup(self):
        if not self.format_step:
            pasteup(24,407,1232,292)
            label('01   ИЗБЕРИ ПРОТИВНИК',45,418,34,GOLD,739,'cond')
            wins={(t['hood'],t['rival'],t['mode']) for t in self.tapes if t['won']}
            label(f'Турнеја   {len(wins)} / {12*len(CREWS)}',967,429,20,GREY,265,True)
            for i,level in enumerate(('Лесно','Средно','Тешко')):
                x=38+405*i
                accent=(LIME,GOLD,PINK)[i]
                self.button(x,474,393,88,f'{i+1}     {self.name(i)}\n       {level}',('rival',i),49+i,self.rival==i,27)
                for k in range(i+1):
                    box(x+315+k*16,532-k*9,10,12+k*9,INK if self.rival==i else accent)
                label(self.crew[i+1].split(':')[1],x+5,573,19,PAPER,379)
                for m in range(4):
                    box(x+6+m*96,609,91,5,accent if (self.hood,i,m) in wins else CARD)
            label('Помини со глувчето за да го видиш противникот.',45,645,20,GREY,742)
            self.button(831,632,405,48,'ENTER   Избери формат  →',('rival',self.rival),r.KEY_ENTER,True)
            return
        pasteup(24,403,1232,296)
        label('02   КАКО ЌЕ ВРАТИШ?',46,410,32,NEON[0],487,'cond')
        self.button(831,410,403,43,'←   Друг противник',('state','setup'),size=20)
        notes=('Избери еден од четири стиха','Избери пар стихови','Нареди ги зборовите','Нареди четири стиха')
        for i,mode in enumerate(MODES):
            x=40+302*i
            self.button(x,468,289,61,str(i+1)+'   '+mode,('mode',i),49+i,i==self.mode,24)
            label(notes[i],x+4,536,19,PAPER,282)
        best=max((t['score'] for t in self.tapes if (t['hood'],t['rival'],t['mode'])==
                  (self.hood,self.rival,self.mode)),default=0)
        rounds=16//WIDTH[self.mode]
        label(f'{rounds} рунди     •     Цел   {target(self.mode,self.rival)}     •     Рекорд   {best}',46,574,21,GREY,773,True)
        speed='Без рок' if self.untimed else 'Двојно време' if self.slow else 'Нормално време'
        self.button(836,564,393,42,'T    '+speed,('pace',0),size=19)
        self.button(40,623,684,55,'F   Тема  /  '+('Маалски микс' if self.first is None else TRACKS[self.first][0]),
                    ('state','songs'),r.KEY_F)
        self.button(738,623,493,55,'ENTER    Почни дуел  →',('go',0),r.KEY_ENTER,True,24)

    def songs(self):
        pasteup(25,112,1230,587)
        label('ПРВА ПЕСНА   /   '+CREWS[self.cursor][0],44,124,32,GOLD,784,'cond')
        self.button(886,126,343,50,f'F   Плоча  {self.volume+1} / {VOLUMES}   →',('volume',1),r.KEY_F)
        tracks=local_tracks(self.cursor)
        for i in range(PAGE):
            n=tracks[PAGE*self.volume+i]
            self.button(42,192+i*79,1191,69,f'{i+1}    '+TRACKS[n][0]+'\n      '+TRACKS[n][1],('select',n),49+i,n==self.first,23)
        self.button(42,608,310,61,'Q   ←  Маало',('page',-1 if self.cursor else len(CREWS)-1),r.KEY_Q)
        self.button(368,608,310,61,'E   Маало  →',('page',1 if self.cursor<len(CREWS)-1 else 1-len(CREWS)),r.KEY_E)
        self.button(694,608,539,61,'0   Маалски микс',('select',None),48)

    def lyrics(self,y):
        b=self.b
        calls=b.call.splitlines()
        active=min(len(calls)-1,len(b.used)) if self.mode==3 else len(calls)-1
        context=[]
        if b.log:
            prev=b.log[-1]
            context=[self.name(self.rival)+'   '+prev['call'].splitlines()[-1],
                     'ТИ   '+(prev['reply'] or '…').splitlines()[-1]]
        # Keep the second line of a couplet as legible as the first.
        if self.mode==1:
            sticker(32,y-95,1216,86,INK,GOLD)
            label(self.name(self.rival),56,y-70,24,GOLD,155,'cond')
            label(b.call,224,y-89,30,PAPER,996,True)
            return
        context=(context+calls[:active])[-2:]
        if self.mode!=3 or not self.all_lines:
            for j,line in enumerate(reversed(context)):
                box(48,y-92-27*j,1174,27,(14,12,24,202))
                label(line,60,y-91-27*j,20,GREY,1150)
        sticker(32,y-64,1216,55,INK,GOLD)
        sticker(32,y-64,180,55,GOLD,NEON[1])
        label(self.name(self.rival),52,y-53,24,INK,143,'cond')
        label(calls[active],232,y-55,29,PAPER,990,True)

    def transcript(self,text,mine=False,replay=False):
        rows=text.splitlines() or ['…']
        active=min(len(rows)-1,int(self.age//4))
        take=self.audio.take
        if take:
            active=min(len(rows)-1,take.index)
        elif self.audio.phrase:
            active=len(rows)-1
        accent=NEON[0] if mine else GOLD
        if replay:
            # One quiet subtitle band, no gameplay controls or score sheet.
            start=max(0,active-1)
            y=610-35*(active-start)
            sticker(44,y,1192,65+35*(active-start),INK,accent)
            if active>start:
                label(rows[start],70,y+4,22,GREY,1140)
            label(rows[active],70,619,31,PAPER,1132,True)
            return
        y=600-42*len(rows)
        pasteup(30,y,1220,695-y)
        label('СЛУШАЈ',52,y+13,20,accent,184,True)
        for i,line in enumerate(rows):
            top=y+9+42*i
            if i==active:
                box(231,top,5,34,accent)
            label(line,251,top,28,PAPER if i==active else GREY,964,i==active)
        label(('Одбери ја најдобрата реплика.','Одбери го парот што му враќа на противникот.',
               'Кликни на збор, па на следниот. Повторен клик го трга зборот.',
               'За секој стих избери реплика. Сложи ги сите четири по ред.')[self.mode],
              52,631,21,NEON[0],1154,True)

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
            t=min(1,(now-start)/.42) if self.stage.auto else 1.
            u=ease(t)
            left,top,width=[a+(b-a)*u for a,b in zip(origin,target)]
            if origin!=target:
                top-=math.sin(math.pi*t)*12
            hover=x<=self.mouse[0]<x+w and y<=self.mouse[1]<y+h
            selected=i in self.b.used
            word=self.b.options[i]
            accent=WORD_INK[GRAMMAR[word]] if self.mode==2 else NEON[i%4]
            tint=accent if self.mode==2 else LIME if selected else PAPER if hover else CARD
            sticker(left,top-2*hover,width,h,tint,PAPER if hover or selected else accent)
            if hover:
                box(left+8,top+h-5,width-17,3,INK)
            face='cond' if self.mode==3 and font.measure_text(word,18,True)>width-15 else True
            offset=max(7,(width-font.measure_text(word,size,face))/2)
            label(word,left+offset,top+(h-size-5)/2-2*hover,size,PAPER if tint==CARD else (7,5,14,255),width-14,face)
            if hover and self.click:
                self.action=('tile',i)

    def finish_line(self,remaining):
        b=self.b
        y=526
        self.lyrics(y-3)
        pasteup(18,y,1244,179)
        box(36,y,1208*remaining,4,LIME if remaining>.25 else PINK)
        prefix=b.best[:list(re.finditer('[а-яѓќѕљњџјѝѐ]+',b.best.lower()))[-3].start()].strip()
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
            if self.debug or self.untimed:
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
        y=695-71-41*len(rows)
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
        elif x<838 and len(built)<len(words(b.best)):
            label('↑   Следен збор',x+8,y+12,18,NEON[0],900-x,True)
        self.erase(914,y+8,129)
        if len(built) in (len(words(b.best)),len(words(b.close))):
            self.button(1051,y+7,185,36,'ENTER   Кажи!',('commit',0),r.KEY_ENTER,True,18)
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
        hint=f'Избери збор   {len(b.used)} / {len(good)}    •    G  Помош' if len(b.used)<len(good) else 'ENTER   Кажи го стихот или тргни збор со клик.'
        if b.rival==1 and not b.used and not b.assisted and not (self.debug or self.untimed):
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
        if self.state=='call':
            self.transcript(b.call)
            return
        remaining=max(0.,1-self.elapsed/b.limit)
        color=PINK if remaining<.25 else NEON[0]
        if self.mode==2:
            self.word_bank(remaining)
            return
        if self.mode<2:
            y=438 if self.mode==0 else 363
            self.lyrics(y)
            pasteup(29,y,1222,699-y)
            box(46,y,1189*remaining,4,color)
            label('ИЗБЕРИ РЕПЛИКА' if not self.mode else 'ИЗБЕРИ ДВА СТИХА',51,y+10,23,NEON[0],574,'cond')
            label('Клик или 1 – 4     •     SPACE   Пауза',790,y+12,19,GREY,424,True)
            h=47 if self.mode==0 else 65
            for i,title in enumerate(b.options):
                self.button(45,y+46+i*(h+6),1190,h,str(i+1)+'   '+title,('commit',i),49+i,size=25)
            return
        self.verse_bank(remaining)

    def verse_bank(self,remaining):
        b=self.b
        filled=len(b.used)
        options=list(range(len(b.options))) if self.all_lines else b.racks[min(3,filled)]
        rows=(len(options)+1)//2
        y=513-rows*38
        self.lyrics(y)
        pasteup(27,y,1226,705-y)
        box(42,y,1196*remaining,4,NEON[0] if remaining>.25 else PINK)
        slots={}
        for i in range(4):
            x,top=44+(i%2)*601,y+13+(i//2)*43
            ink=LIME if i<filled else NEON[0] if i==filled else GREY
            label(str(i+1),x,top+3,23,ink,27,True)
            if i<filled:
                slots[b.used[i]]=(x+30,top,556,38,21)
            else:
                box(x+30,top+33,556,3,ink if i==filled else CARD)
                if i==filled:
                    label('↑    Тука оди следната реплика',x+39,top+4,19,ink,510,True)
        for j,i in enumerate(options):
            x,top=44+601*(j%2),y+109+38*(j//2)
            if i not in slots:
                slots[i]=(x,top,589,34,22)
            else:
                box(x+7,top+6,573,24,CARD)
        # Discard stale hit locations when the guided rack advances.
        self.positions={i:p for i,p in self.positions.items() if i in slots}
        self.bubbles(slots)
        self.erase(45,655,212,True)
        instruction='Избери стих   •   G  Помош'
        if self.hint and filled<4:
            instruction='Барај крај на  „'+words(b.best.splitlines()[filled])[-1]+'“'
        if filled==4:
            self.button(288,651,427,43,'ENTER    Кажи ја строфата!',('commit',0),r.KEY_ENTER,True,21)
        else:
            label(instruction,286 if filled else 49,659,20,NEON[0],588,True)
        switch='Води ме' if self.all_lines else f'Сите {len(b.options)} стиха'
        self.button(924,651,305,43,'TAB   '+switch,('rack',0),size=19)

    def verdict_pop(self,text,color,top,t,speed,grade):
        # Spring open over the circle, settle into the score rail before the next bar.
        text=text.upper()
        if not self.stage.auto:
            t=1.
        u=max(0.,(t-.64)/.36)
        settle=u*u*(3-2*u)
        pop=min(1.,t*3.2)
        scale=.26+.74*(1-(1-pop)**3)+.21*math.sin(math.pi*pop)
        width=font.measure_text(text,80,'cond')
        size=min(84+13*speed,80*980/max(1,width))*scale
        size=round(size+(min(30,80*440/max(1,width))-size)*settle)
        w=font.measure_text(text,size,'cond')
        x=640+(730-640)*settle-w*.5
        y=338+(top+29-338)*settle-size*.5
        if grade<=0:
            x+=5*math.sin(15*t)*(1-t)**3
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
        if replay:
            self.transcript(row['reply' if self.replay_answer else 'call'],self.replay_answer,True)
            return
        q=row['quality']
        verdict=row.get('verdict') or verdicts(row)[0]
        color=(PINK,GOLD,LIME,PINK)[q]
        speed=row.get('speed',0)
        progress=min(1.,self.age/3.2)
        fade=(1-progress)**2
        shake=0 if not self.stage.auto or q>0 else 3*math.sin(15*progress)*fade
        top=483 if self.mode==3 else 486 if self.mode==1 else 542
        if self.stage.auto:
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
        title=('УТКА','БЛИСКУ','ПОГОДОК','ИСТЕЧЕ ВРЕМЕТО')[q]
        label(title,38+shake,top+14,25,PAPER,446,True)
        self.verdict_pop(verdict,color,top,progress,speed,q)
        size=31+int(13*fade) if self.stage.auto else 31
        points=row['points']
        if self.stage.auto:
            points=round(points*min(1,progress*3))
        label(f'+{points}',1110+shake,top+10,size,color,129,True)
        box(990,top+23,103,10,CARD)
        box(990,top+23,103*speed*(1-fade),10,color)
        # The call, then the hit. After a miss, the reply and the line that would have landed.
        pair=((self.name(self.rival),row['call']),('ТИ',row['reply'])) if q==2 else (('ТИ',row['reply'] or '…'),('ПРОБАЈ ВАКА',row['best']))
        if self.mode==3:
            for i,(name,text) in enumerate(pair):
                label(name,38+610*i,top+51,19,GREY,565,True)
                label(text,38+610*i,top+74,22,LIME if i else PAPER,590,True)
        else:
            for i,(name,line) in enumerate(pair):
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
        step=min(74,1202/len(t['log']))
        for k,row in enumerate(t['log']):
            x=38+k*step
            box(x,436,step-5,25,(PINK,GOLD,LIME,GREY)[row['quality']])
            label(str(row['points']),x+(step-5-font.measure_text(str(row['points']),17,True))/2,438,17,INK,step-9,True)
        label('Клупата памти   /   '+best['title'],38,469,18,GOLD,1180,True)
        label(best['reply'],38,493,21,PAPER,860,True)
        label(self.notice or f'Снимка   {i+1} / {len(self.tapes)}',38,601,17,GREY,860)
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
        if self.pause=='exit':
            label('Да излезеш од рап дуелите?',200,192,37,GOLD,880,True)
            live=self.state in ('call','answer','reply')
            if live:
                label('Тековниот дуел ќе се прекине без снимка.',200,254,22,PAPER)
            self.button(200,302,420,60,'ESC   Продолжи',('resume',0),selected=True,size=25)
            self.button(660,302,420,60,'Y   Излези',('quit',0),size=25)
            if not live:
                if self.tapes:
                    index=self.cursor if self.state=='shelf' else self.pick if self.state=='replay' else len(self.tapes)-1
                    self.button(200,413,362,44,'X   Зачувај демо клип',('export',index),r.KEY_X,size=20)
                    label(f'Снимка {index+1}  /  MP4',590,423,19,GREY)
                    label(self.notice,200,481,18,PAPER,880)
                else:
                    label('Заврши дуел за да зачуваш демо клип.',200,423,20,GREY)
            if self.action:
                if self.action[0]=='export':
                    self.act(self.action)
                    self.return_to_exit=bool(self.export)
                    if self.export:
                        self.read_hold=self.audio.pause=False
                elif self.action[0]=='quit':
                    self.quit=True
                else:
                    self.pause=''
            return
        if self.pause=='leave':
            label('Остави го микрофонот?',200,192,37,GOLD,880,True)
            label('Тековниот дуел ќе се прекине без снимка.',200,254,22,PAPER)
            self.button(200,302,420,60,'ESC   Продолжи',('resume',0),selected=True,size=25)
            self.button(660,302,420,60,'Y   Прекини',('leave',0),size=25)
            if self.action:
                if self.action[0]=='leave':
                    self.leave()
                self.pause=''
            return
        label('ОД КЛУПА ДО МИКРОФОН',166,160,35,LIME,950,'cond')
        label('Фати ја поентата, па римата. Брз точен одговор носи до 120 поени.\n'
              'Кликни ги зборовите по ред, или четири стиха за строфа.\n'
              'Клик врз избран збор или стих го враќа назад.',166,213,22,PAPER,940)
        for i,(code,what) in enumerate((('1 – 4','Одговор'),('ENTER','Потврди'),('SPACE','Пауза'),('G','Помош'),('TAB','Сите стихови'),
                                        ('T','Време'),('M','Без звук'),('V','Глас'),('B','Бит'),('N','Ден и ноќ'),
                                        ('← →','Камера'),('Тркалце','Зум'),('C','Движење'),('R','Почетен поглед'),('O / L','Фокус / детали'))):
            x,y=166+322*(i//5),311+38*(i%5)
            sticker(x,y,92,31,CARD,NEON[i//5])
            label(code,x+(92-font.measure_text(code,17,True))/2,y+4,17,PAPER,88,True)
            label(what,x+104,y+3,20,GREY,205)
        label('H   Продолжи',166,521,22,GOLD,950,True)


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
        self.lens=self.target=None
        self.resize(1.)

    def resize(self,detail):
        if self.target:
            self.lens.close()
            r.unload_render_texture(self.target)
        self.detail=detail
        w,h=round(1280*detail),round(720*detail)
        self.lens=Lens(w,h)
        self.target=r.load_render_texture(w,h)
        r.set_texture_filter(self.target.texture,r.TEXTURE_FILTER_BILINEAR)

    def prepare(self,volume):
        self.audio.master=volume

    def frame(self,ui,dt):
        if not dt and not self.export and not self.pause:
            self.pause='help'
        self.tick(dt)
        if self.quit:
            return False
        exporting=self.export
        # Draw at window resolution with spare pixels for smooth edges. Clips use 4K, halved to 1080p.
        detail=3. if exporting else min(3.,max(1.,ui.scale)*(1. if self.stage.low else 1.5))
        r.end_mode_2d()
        try:
            if abs(detail-self.detail)>.01:
                self.resize(detail)
            # Loading a crew renders the mural into its own texture first.
            self.stage.load(self.hood)
            resolve=self.lens.ready and self.dof and not self.stage.low
            r.begin_texture_mode(self.lens.frame if resolve else self.target)
            try:
                self.draw(ui,resolve)
            finally:
                r.end_texture_mode()
            if exporting and exporting.ready(self.audio):
                self.capture(self.target.texture)
        finally:
            r.begin_mode_2d(ui.camera)
        w,h=self.target.texture.width,self.target.texture.height
        r.draw_texture_pro(self.target.texture,(0,0,w,-h),(0,0,1280,720),(0,0),0,r.WHITE)
        self.progress()
        return True

    def close(self):
        if self.export:
            self.end_export(False)
        self.audio.close()
        self.stage.close()
        self.lens.close()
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
        while not game.quit:
            if r.window_should_close():
                if game.export:
                    game.end_export(False)
                game.pause='exit'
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
