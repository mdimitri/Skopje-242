"""Close-up ajvar workbench. Input, presentation and stage transitions."""
import math
import pyray as rl
import font

from sandboxes.runtime.manager import box, text, INK, MILK, GOLD, PAPER, RED, GREEN
from .batch import Batch, Spread, COUNT, STAGES, TARGET
from . import art, shelf, table, yard
from .sounds import Sounds

X, Y = 40, 119
CREAM = (244, 224, 184, 255)
DARK = (29, 22, 21, 255)
WOOD = (149, 76, 35, 255)
IRON = (67, 74, 74, 255)
key = rl.is_key_pressed


def line(a, b, width, colour):
    rl.draw_line_ex(a,b,width,colour)


def disc(x,y,r,c):
    rl.draw_circle_v((x,y),r,c)


def bar(y, label, value, low, high, unit="%"):
    text(label,895,y,18,INK,True,226)
    text(f"{round(value*100)}{unit}",1164,y,18,RED,True)
    box(895,y+30,318,13,(194,170,133,255))
    box(895+318*low,y+30,318*(high-low),13,GREEN)
    x = 895+318*min(1,max(0,value))
    line((x,y+24),(x,y+49),5,INK)


def paragraph(msg, y, color=INK):
    for row in font.wrap(msg,18,322):
        text(row,895,y,18,color)
        y += 24


class Scene:
    def __init__(self, sim, data, site, seed):
        self.sim, self.data, self.site = sim, data, site
        self.qc = sim is None
        self.kitchen = table.Table(getattr(sim,"lik",1),yard.Court(sim,site) if sim else None)
        self.sounds = Sounds()
        self.time = self.rotation = 0.
        self.confirm = self.debug = self.guide = False
        self.speed = 1.
        self.index = -1
        self.restart(seed,0)
        if data.get("gifts",{}).get(site):
            self.say("Баба", "Уште зборуваат за твојата тегла. Пак ќе правиме?")
        elif data.get("spoiled"):
            self.say("Баба","Денес јас го чувам маслото. Знам што беше лани!")

    def restart(self, seed, stage):
        self.stage = stage
        self.batch = Batch.fixture(seed,stage)
        self.orbit = table.Orbit()
        self.watchers=(yard.Watcher("Баба",-1),yard.Watcher("Тетка",1))
        self.design = ["Домашен ајвар", "Од нашето маало", (seed*7)%(16*len(art.THEMES)), 0, 0]
        self.tip = (.15,.45)
        self.oilspot = (-.43,-.37)
        self.tap = self.wood = self.kick = self.bite = -1.
        self.door = self.swing = 0
        self.tending=stage==3
        self.fired=False
        self.embers=0.
        self.match=-1.
        self.rest=float(self.tending)
        self.spin = 0.
        self.hot = -1
        self.drop = self.hover = None
        self.eating = self.held = self.oiling = self.album = False
        self.scraps = []
        self.spray=[]
        self.wiping=False
        self.rim=set(range(24))
        self.spread = Spread()
        self.guest = 0.
        self.quip = 0
        self.focus = self.lift = -1
        self.last = self.drag = None
        self.rotation = self.elapsed = self.tilt = self.spin_jar = 0.
        self.grab=None
        self.confirm = self.guide = False
        self.say("Баба","Не ги оставај на една страна. Јас те гледам!")
        self.started = stage > 0
        if stage:
            self.say("Баба","Ајде, покажи што знаеш!")

    def close(self):
        if hasattr(self,"album_tex"):
            rl.unload_texture(self.album_tex)
        self.sounds.close()
        self.kitchen.close()

    def say(self, who, msg):
        self.who, self.msg = who, msg
        self.spoken = self.time

    def go(self, stage, msg):
        self.sounds.play("jar" if stage==6 else "turn")
        if stage==1:
            self.embers=90.
        if stage==3:
            self.fired=False
            self.tending=True
            self.rest=1.
        self.stage = stage
        self.tilt=self.spin_jar=0.
        self.grab=None
        self.orbit = table.Orbit()
        self.guide = self.eating = False
        self.bite = -1.
        self.last = self.drag = None
        self.focus = -1
        self.elapsed = 0.
        self.say("Баба" if stage%2 else "Тетка",msg)

    def photograph(self, jar):
        folder = art.ROOT/"ajvari"/("qc" if self.qc else "user")
        rl.end_mode_2d()
        try:
            self.kitchen.export(self,folder/(jar["id"]+".png"))
            return True
        except OSError:
            return False
        finally:
            rl.begin_mode_2d(self.camera)

    def show_jar(self, n):
        jars = self.data.get("jars",[])
        if jars:
            self.index = n%len(jars)
            self.design = list(jars[self.index]["design"])
            self.rotation = 0.
            self.batch.fill = .95
        self.go(6,"Земи леб, да пробаме!" if jars else "Оставата е празна. Ајде од почеток.")

    def frame(self, u, dt):
        self.camera = u.camera
        if not self.confirm:
            self.time += dt
        if key(rl.KEY_ESCAPE):
            if self.album:
                self.album=False
            elif self.eating:
                if self.bite<0:
                    self.eating=False
            elif self.focus >= 0:
                self.focus = -1
            elif self.stage==6 or not self.started or self.batch.ruined:
                return False
            else:
                self.confirm = not self.confirm
        if self.qc:
            for i in range(6):
                if key(rl.KEY_F1+i):
                    self.restart(self.batch.seed,i)
            if key(rl.KEY_F7):
                self.restart(self.batch.seed+1,0)
            if key(rl.KEY_F8):
                self.debug = not self.debug
            if self.debug:
                if key(rl.KEY_F9):
                    self.speed = {1.:.25,.25:2.,2.:1.}[self.speed]
                if key(rl.KEY_F10):
                    self.restart(self.batch.seed,self.stage if self.stage<6 else 0)
                dt *= self.speed
            else:
                self.speed = 1.
        if self.confirm:
            self.sounds.update(False,None)
            text("Да ја оставиш турата?",640,245,48,PAPER,"cond",0,True)
            text("Незавршениот ајвар ќе се изгуби. Теглите во оставата остануваат.",640,322,21,PAPER,False,0,True)
            if u.button(379,408,245,54,"Продолжи") or key(rl.KEY_N):
                self.confirm = False
            return not (u.button(648,408,245,54,"Излези",RED) or key(rl.KEY_Y))
        self.elapsed += dt
        step = self.stage
        rl.draw_rectangle_gradient_v(0,0,1280,720,(33,60,48,255),DARK)
        text("АЈВАР",40,16,51,GOLD,"cond")
        text("СКОПЈЕ   /   242",42,78,14,PAPER,True)
        for i,name in enumerate(STAGES):
            x = 212+i*147
            text(f"{i+1:02}",x,24,16,GOLD if i==step else CREAM,True)
            text(name,x,49,21,MILK if i==step else CREAM,i==step)
            line((x,88),(x+131,88),5 if i==step else 2,GOLD if i==step else IRON)
        box(865,119,380,500,PAPER)
        line((880,123),(1230,123),7,GOLD)
        text(STAGES[step],895,144,36,RED,"cond")
        b = self.batch
        if step>=5 and not (self.eating or self.album):
            if u.click and u.hit(X,Y,800,500):
                self.grab=(u.x,u.y)
                self.spin_jar=0.
            if u.down and self.grab:
                dx,dy=u.x-self.grab[0],u.y-self.grab[1]
                self.rotation+=dx/119
                self.tilt=max(-.54,min(.62,self.tilt+dy/174))
                self.spin_jar=max(-3.,min(3.,dx/(119*max(dt,.01))))
                self.grab=(u.x,u.y)
            else:
                self.grab=None
                self.rotation+=dt*self.spin_jar
                self.spin_jar*=math.exp(-dt*11)
                self.tilt*=math.exp(-dt*5)
            if self.focus<0:
                self.rotation+=2*dt*(rl.is_key_down(rl.KEY_D)-rl.is_key_down(rl.KEY_A))
        self.cursor = table.local(7 if self.eating else step,max(5,min(795,u.x-X)),max(5,min(495,u.y-Y)))
        if self.time-self.spoken > 13 and not self.album:
            quips = [
                ("Мали","Првото лепче е мое! Јас го чував лебот."),
                ("Студент","Само една тегла за во Гоце. За цел семестар!"),
                ("Тетка","Затвори прозор, кај мене се сушат чаршафи!"),
                ("Баба","Не е ова петка за до Рекорд. Полека!"),
                ("Мали","А може и едно за другар ми од маало?"),
                ("Студент","Ќе ти ја вратам теглата. Имам уште две од лани!")]
            self.say(*quips[self.quip%len(quips)])
            self.quip += 1
        age=self.time-self.spoken
        on_site=self.who in ("Баба","Тетка")
        self.guest=max(0.,min(1.,age*5,(3.7-age)*5)) if not (on_site or self.album) else 0.
        if self.started and u.hit(X,Y,800,500):
            edge=u.x-X if self.who in ("Баба","Студент") else X+800-u.x
            self.guest*=max(0.,min(1.,(edge-140)/54))
        if step in (1,2,3):
            self.embers=90. if b.fuel>0 else max(0.,self.embers-dt)
        flame=step in (0,3) and self.fire>0
        self.sounds.update(flame and not b.ruined and dt>0, (self.who,self.msg) if age<3.7 and dt>0 and not self.album else None)
        for watcher in self.watchers:
            watcher.update(dt,self)
        if step==0:
            self.orbit.move(dt*26*(rl.is_key_down(rl.KEY_W)-rl.is_key_down(rl.KEY_S)),
                            dt*36*(rl.is_key_down(rl.KEY_D)-rl.is_key_down(rl.KEY_A)))
            if key(rl.KEY_R):
                self.orbit=table.Orbit()
        self.kitchen.draw_frame(self)
        if self.guest and not (self.started and u.hit(X,Y,800,121)):
            self.bubble()
        if b.ruined:
            box(137,292,606,156,DARK)
            text(b.ruined,440,312,34,GOLD,True,570,True)
            text("Оваа тура не се поправа.",440,378,23,MILK,False,0,True)
            paragraph("Пренесувај полека и пушти над теглата." if step==4 else "Мешај почесто и проверувај ја густината пред секое долевање.",212)
            if u.button(895,523,318,60,"Нова тура",RED):
                self.restart(b.seed+1,0)
        else:
            handler = (self.roast,self.peel,self.grind,self.cook,self.pour,self.editor,self.pantry)[step]
            if handler(u,dt) is False:
                return False
        speaking=on_site and age<3.7
        box(40,638,800,54,PAPER if speaking else INK)
        if speaking:
            box(40,638,109,54,RED)
            x=96 if self.who=="Баба" else 774
            rl.draw_triangle((x-17,640),(x+17,640),(x,622),RED if self.who=="Баба" else PAPER)
        text(self.who,56,653,20,MILK if speaking else GOLD,True,92)
        text(self.msg,163,653,19,INK if speaking else PAPER,speaking,655)
        text("Esc   Назад",1120,655,17,PAPER,True)
        text("QC    F1–F8" if self.qc else "Домашна зимница",870,655,17,GOLD,True,228)
        if self.debug:
            text(f"F9   ×{self.speed:g}     F10   Повтори",865,690,14,GOLD)
            box(40,119,800,36,DARK)
            text(f"QC   seed {b.seed}    {rl.get_fps()} FPS    x {u.x-X:.0f}   y {u.y-Y:.0f}    "
                 f"{self.elapsed:.1f} s    {b.temp:.1f} °C    {b.consistency:.3f}    Q {b.quality}",
                 55,127,17,GOLD,True,765)
        return True

    def bubble(self):
        left=self.who in ("Баба","Студент")
        x=53 if left else 500
        y=int(151-12*self.guest)
        box(x+3,y+5,328,93,DARK)
        box(x,y,328,93,PAPER)
        a=x+50 if left else x+278
        rl.draw_triangle((a-17,y+88),(a,y+110),(a+15,y+88),PAPER)
        box(x+10,y-14,135,32,RED)
        text(self.who.upper(),x+19,y-10,19,MILK,True)
        rows=font.wrap(self.msg,18,299,True)
        for j,row in enumerate(rows[:3]):
            text(row,x+14,y+20+j*22,18,INK,True,300)

    @property
    def fire(self):
        if self.door==3 or self.time-self.kick<.68:
            return 1.
        if self.stage==0:
            return float(self.fired)
        return min(1.,self.batch.fuel*.6+.22*min(1.,self.embers/9))

    def stoke(self,u,dt):
        cooking=self.stage==3
        scale=.83 if cooking else 1.
        base=table.POT_Y-122 if cooking else 0
        door=self.orbit.screen(0,245*scale,base-97*scale)
        logs=self.orbit.screen(-365,95,-185)
        target=logs if self.door==1 else door
        hit=math.dist(self.cursor,target)<82
        if self.door==3:
            hit|=math.dist(self.cursor,self.orbit.screen(-150*scale,316*scale,base-97*scale))<78
        ready=self.time-max(self.wood,self.kick,self.match)>.68 and (not self.door or self.swing>=1.)
        label=("Отвори","Стави дрво","Запали","Со нога")[self.door]
        if u.button(895,300 if cooking else 422,151 if cooking else 318,47,label,RED,ready) or (ready and hit and u.click):
            if self.door==0:
                self.door=1
            elif self.door==1:
                self.wood=self.time
                self.door=3 if self.embers or self.batch.fuel else 2
            elif self.door==2:
                self.match=self.time
                self.door=3
            else:
                self.kick=self.time
                self.door=0
                self.watchers[1].react("thumbs",self.time)
            self.sounds.play("turn",.7)
        if self.door:
            self.swing=min(1.,self.swing+dt*3)
        elif self.swing and self.time-self.kick>.24:
            self.swing=max(0.,self.swing-dt*9)
            if not self.swing:
                if cooking:
                    self.batch.fuel+=13.5
                self.fired=True
                self.sounds.play("turn",.52)
        self.tending=not self.fired or self.door!=0 or self.time-self.kick<.68

    def roast(self,u,dt):
        b=self.batch
        text("W/S  Наклон    A/D  Врти    R  Врати",895,305,16,INK,True,321)
        if not self.started:
            paragraph("Испечи пет пиперки до 80% од двете страни. Ѕирни одоздола пред да ги тргнеш.",206)
            text("5 пиперки   /   Без наплата",895,352,19,GREEN,True)
            if u.button(895,421,318,57,"Отвори го ќумбето",RED) or key(rl.KEY_ENTER):
                self.started=True
                self.door=1
                self.tending=True
                self.elapsed=0.
            if u.button(895,500,318,57,f"Остава   ({len(self.data.get('jars',[]))})"):
                self.show_jar(-1)
            return
        if self.tending:
            paragraph("Стави цепеница во ќумбето, запали ја и затвори ја вратничката со нога. Дури тогаш почнува печењето.",199)
            self.stoke(u,dt)
            return
        paragraph("Клик за вртење. Држи десен клик за проверка. Space ја трга кога двете страни се барем 80%.",199)
        i=table.pepper_pick(b,*self.orbit.plane(*self.cursor))
        if rl.is_mouse_button_down(1) and self.lift>=0:
            i=self.lift
        self.hot=i
        self.lift=i if rl.is_mouse_button_down(1) else -1
        b.roast(dt,self.lift)
        if i>=0:
            p=b.peppers[i]
            if u.click and self.lift<0 and not p.turn:
                p.side ^= 1
                p.turn=math.pi
                self.sounds.play("turn",.75+i*.045)
                if p.heat[1-p.side]>1.20:
                    self.say("Тетка","Малку чад реков, не цел Аеродром да го зачадиш!")
            if key(rl.KEY_SPACE) or rl.get_mouse_wheel_move():
                if b.take(i):
                    self.lift=-1
                    self.say("Баба","Така! Една по една, да не ни изгорат.")
                else:
                    self.say("Баба","Уште е жива. Ѕирни и одоздола!")
            bar(338,"Одозгора",p.heat[1-p.side],TARGET,1.)
            if self.lift==i or rl.is_key_down(rl.KEY_H):
                bar(404,"На плотната",p.heat[p.side],TARGET,1.)
            else:
                text("Десен клик   /   Провери",895,406,19,RED,True)
        else:
            text("Покажи кон пиперка",895,377,20,RED,True)
        text("Зелено од 80%    /    H за помош",895,471,16,GREEN,True)
        n=sum(p.off for p in b.peppers)
        if u.button(895,521,318,55,f"Излупи   {n} / 5",GREEN,n==COUNT):
            self.go(1,"Држи ја за рачката. Лушпите на едно место!")

    def peel(self,u,dt):
        b=self.batch
        p=b.peppers[b.pepper]
        paragraph("A и D ја вртат пиперката. Кликни на лушпа, семка или срцевина. Држи H за да ги видиш преостанатите парчиња.",200)
        self.guide=rl.is_key_down(rl.KEY_H)
        p.rotation += dt*3.1*(rl.is_key_down(rl.KEY_D)-rl.is_key_down(rl.KEY_A))
        if rl.is_mouse_button_pressed(1) or u.button(895,447,318,48,"Види ја другата страна",INK):
            p.rotation += math.pi
        p.angle += (p.rotation-p.angle)*min(1.,dt*14)
        self.hover=table.pick_piece(p,*self.cursor)
        if self.hover and u.hit(X,Y,800,500):
            kind,i,x,y=self.hover
            sx,sy=table.screen(1,x,y)
            rl.draw_circle_lines(int(X+sx),int(Y+sy),14 if kind=='seed' else 24,GOLD)
            if u.click:
                self.tap=self.time
                self.scraps.append((kind,i,x,y,self.time))
                if kind=='seed':
                    p.picked.add(i)
                elif kind=='core':
                    p.core=True
                else:
                    p.removed.add(i)
                if kind=="core":
                    self.watchers[0].react("thumbs",self.time)
                if p.ready:
                    self.watchers[1].react("clap",self.time)
                self.sounds.play('pop',.76+.06*(i%9))
        if self.scraps:
            _,_,x,y,t=self.scraps[-1]
            x,y=table.screen(1,x,y)
            f=(self.time-t)*3
            if f<1:
                for j in range(7):
                    disc(X+x+42*f*math.cos(j*.898),Y+y+42*f*math.sin(j*.898),4*(1-f),GOLD)
        text(f"Пиперка {b.pepper+1}/5    Семки {len(p.picked)}/{len(p.seeds)}",895,316,19,GREEN,True)
        bar(355,"Излупено",p.clean,.9,1.)
        text("Срцевината е извадена" if p.core else "Извади ја срцевината",895,412,17,GREEN if p.core else RED,True)
        if u.button(895,521,318,55,"Во мелница" if b.pepper==4 else "Следна пиперка",GREEN,p.ready):
            if b.advance_pepper():
                self.go(2,"Врти рамномерно. И мене да ми оставиш малку!")
            else:
                self.say("Мали" if b.pepper%2 else "Тетка","Оваа е крива како Јужен булевар!" if b.pepper%2 else "Не ги оставај семките за мене!")

    def grind(self,u,dt):
        b=self.batch
        x,y=self.cursor
        paragraph("Повлечи пиперка во инката. Фати ја дрвената рачка и врти во круг. По еден цел круг за секоја пиперка.",200)
        self.spin=max(0.,self.spin-dt)
        if u.click:
            for i,(px,py) in enumerate(table.FEED):
                if not b.peppers[i].fed and abs(x-px)<95 and abs(y-py)<17:
                    self.drag=i
        if self.drag is not None:
            if not u.down:
                if math.dist((x,y),table.MOUTH)<96:
                    b.peppers[self.drag].fed=True
                    b.fed+=1
                    self.drop=(self.drag,self.time)
                    self.watchers[0].react("peer",self.time)
                    self.sounds.play('pop',.67)
                self.drag=None
        elif b.fed>b.turns and u.down:
            dx,dy=x-table.CRANK[0],y-table.CRANK[1]
            a=math.atan2(dy,dx)
            if 49<math.hypot(dx,dy)<167:
                delta=math.remainder(a-b.angle,math.tau)
                if self.last is not None and abs(delta)<1.4:
                    before=int(b.turns*4)
                    b.sweep(delta)
                    count=int(b.turns*28)
                    self.spray.extend([self.time]*(count-len(self.spray)))
                    self.spin=.18
                    if int(b.turns)>before//4:
                        self.watchers[1].react("clap",self.time)
                    if int(b.turns*4)!=before:
                        self.sounds.play('grind',.91+.045*b.fed)
                self.last=b.angle=a
        else:
            self.last=None
        text(f"Во инка   {b.fed} / 5",895,339,21,GREEN,True)
        bar(402,"Сомелено",b.turns/5,.98,1)
        if u.button(895,523,318,57,"Стави во тенџере",GREEN,b.turns>=5):
            self.go(3,"Стави дрво, не цела шума. Огнот доцни!")

    def cook(self,u,dt):
        b=self.batch
        self.stoke(u,dt)
        if not self.fired:
            paragraph("Има жар! Додај дрво и затвори со нога." if self.embers else
                      "Отвори го ќумбето, стави дрво, запали и затвори со нога.",194)
            text("Пржењето уште не почна.",895,377,19,GREEN,True)
            return
        paragraph("Јачина на огнот со дрва. Држи десен клик за масло. Мешај со лев клик додека сите ленти зазеленат.",194)
        x,y=self.cursor
        oil_button=u.down and u.hit(1057,300,156,47)
        if u.button(1057,300,156,47,"Масло"):
            self.sounds.play("pour",1.3)
        tip=self.orbit.plane(x,y,table.POT_Y-19)
        dx,dz=tip[0]/169,tip[1]/169
        inside=math.hypot(dx,dz)<1.
        self.oiling=not self.tending and (oil_button or (inside and rl.is_mouse_button_down(1)))
        goal=float(self.tending or self.oiling)
        self.rest+=max(-dt*4,min(dt*4,goal-self.rest))
        if self.oiling and inside:
            self.oilspot=(dx,dz)
        mixing=inside and u.down and not (self.oiling or self.tending)
        if mixing:
            follow=1.-math.exp(-dt*(16.-7*b.cooked))
            self.tip=tuple(a+(b0-a)*follow for a,b0 in zip(self.tip,(dx,dz)))
        b.cook(dt,self.tip if mixing else None,self.oilspot if self.oiling else None)
        bar(352,"Температура",b.temp/100,.58,.82," °C")
        bar(411,"Густина",b.consistency,.39,.73)
        bar(470,"Измешано",b.pot.uniformity,.78,1.)
        bar(529,"Испржено",b.cooked,.97,1)
        text(f"Оган {b.fuel:.0f} с    Загорено {round(b.burn*20)}%",895,587,16,RED,True)
        if self.time-self.spoken>4.5:
            if b.temp>82:
                self.say("Тетка","Доста дрва, да не викнеме пожарна!")
            elif not b.stir and b.temp>58:
                self.say("Баба","Мешај! Ќе фати на дното!")
            elif b.consistency>.73:
                self.say("Баба","Без масло! Мешај на тивко да се сврзе.")
            elif b.pot.amount>.39 and b.pot.uniformity<.78:
                self.say("Тетка","Езерце масло гледам таму. Мешај насекаде!")
        if b.ruined:
            self.watchers[0].react("facepalm",self.time)
            self.data["spoiled"]=self.data.get("spoiled",0)+1
        elif b.cooked>=1 and not self.tending:
            self.go(4,"До вратот, а не до капачето!")

    def pour(self,u,dt):
        b=self.batch
        if self.wiping:
            paragraph("Со крпчето избриши го работ на теглата. Држи лев клик и помини преку сите црвени траги.",200)
            if u.down and u.hit(X,Y,800,500):
                for i,pos in table.rim_spots():
                    x,y,z=pos
                    if i in self.rim and math.dist(self.orbit.screen(x,z,y),(u.x-X,u.y-Y))<37:
                        self.rim.remove(i)
                if not self.rim:
                    self.watchers[0].react("thumbs",self.time)
            bar(350,"Избришано",1.-len(self.rim)/24,.99,1.)
            if u.button(895,523,318,57,"Затвори ја теглата",GREEN,not self.rim):
                self.go(5,"А сега потпиши ја. Да се знае кој ја направи!")
            return
        paragraph("Држи лев клик во тенџерето. Носи ја црпалката полека. Пушти над отворот на теглата. Брзо движење истура ајвар.",200)
        self.held=u.down
        before,lost=b.fill,b.spill
        b.transfer(dt,self.cursor,u.down,self.time)
        if b.spill>lost:
            self.watchers[0].react("facepalm",self.time)
        elif before==0<b.fill or before<.90<=b.fill:
            self.watchers[1].react("clap",self.time)
        bar(320,"Во црпалката",b.ladle/.29,.85,1.)
        bar(386,"Во теглата",b.fill,.9,.98)
        text(f"Истурено  {round(b.spill*100)}%",895,460,18,RED,True)
        if u.button(895,523,318,57,"Избриши го работ",GREEN,b.fill>=.9):
            self.wiping=True
            self.say("Баба","Прво крпчето, па капачето!")

    def editor(self,u,dt):
        b=self.batch
        if u.click:
            self.focus=-1
        if self.album:
            self.album_view(u)
            return
        for i in range(2):
            y=199+i*49
            if u.click and u.hit(895,y,318,43):
                self.focus=i
            box(895,y,318,43,MILK if self.focus!=i else GOLD)
            text(self.design[i]+("|" if self.focus==i else ""),905,y+9,20,INK,True,300)
        if self.focus>=0:
            i=self.focus
            if key(rl.KEY_BACKSPACE) or rl.is_key_pressed_repeat(rl.KEY_BACKSPACE):
                self.design[i]=self.design[i][:-1]
            if key(rl.KEY_DELETE):
                self.design[i]=""
            while (c:=rl.get_char_pressed()):
                if (32<=c<127 or 1024<=c<1280) and len(self.design[i])<30:
                    self.design[i]+=chr(c)
            if key(rl.KEY_ENTER):
                self.focus=-1
        for row,count in enumerate((16*len(art.THEMES),len(art.FONTS))):
            y=306+row*55
            step=int(u.button(1156,y,57,44,"+"))-int(u.button(895,y,57,44,"–"))
            if u.hit(895,y,318,48):
                step+=int(rl.get_mouse_wheel_move())
            self.design[row+2]=(self.design[row+2]+step)%count
            idx=self.design[row+2]
            if not row:
                if u.button(959,y,190,44,"Налепници  "+str(idx+1),RED):
                    self.album=True
                    self.book=idx//16
            else:
                text(art.FONTS[idx].stem.upper(),1054,y+12,17,INK,True,190,True)
        for i,colors in enumerate(art.PALETTES):
            x=912+31*i
            if u.click and u.hit(x-14,418,29,33):
                self.design[4]=i
            disc(x,434,14 if i==self.design[4] else 12,INK)
            disc(x,434,10,rl.get_color(int(colors[0][1:]+"ff",16)))
        text("Кликни на „Налепници“ за албумот.",895,464,16,INK,False,317)
        text("Влечи за вртење и навалување",895,488,16,INK,False,317)
        if u.button(895,523,318,58,"Зачувај ја теглата",RED,bool(self.design[0].strip())):
            self.watchers[0].react("clap",self.time)
            jar=shelf.seal(self.data,self.design,b.quality,b.seed,getattr(self.sim,"lik",0),self.site)
            jar['flakes']=b.flakes
            self.rotation=0.
            ok=self.photograph(jar)
            self.show_jar(-1)
            self.say("Тетка","Теглата и фотографијата се зачувани." if ok else "Теглата е во остава. Фотографијата не се зачува.")

    def album_view(self,u):
        from .table import texture
        n=len(art.THEMES)
        if u.button(897,318,137,52,"Претходна") or key(rl.KEY_LEFT):
            self.book=(self.book-1)%n
        if u.button(1059,318,152,52,"Следна") or key(rl.KEY_RIGHT):
            self.book=(self.book+1)%n
        text(art.THEMES[self.book],895,227,29,INK,True,318)
        text(f"Албум  {self.book+1} / {n}",895,269,18,GREEN,True)
        paragraph("Кликни на налепница за да ја видиш на теглата.",403)
        if u.button(895,522,318,58,"Назад",RED):
            self.album=False
        if getattr(self,"loaded",None)!=self.book:
            if hasattr(self,"album_tex"):
                rl.unload_texture(self.album_tex)
            self.album_tex=texture(art.sheet(self.book).convert('RGBA'))
            self.loaded=self.book
        box(X,Y,800,500,DARK)
        tex=self.album_tex
        rl.draw_texture_pro(tex,(0,0,tex.width,tex.height),(200,129,480,480),(0,0),0,rl.WHITE)
        for i in range(16):
            x,y=200+120*(i%4),129+120*(i//4)
            if u.hit(x,y,120,120):
                rl.draw_rectangle_lines_ex((x,y,120,120),4,RED)
                if u.click:
                    self.design[2]=16*self.book+i
                    self.watchers[1].react("heart",self.time)
                    self.album=False
                    self.sounds.play("pop")

    def page(self):
        first=max(0,self.index//5)*5
        return range(first,min(first+5,len(self.data.get("jars",[]))))

    def pantry(self,u,dt):
        jars=self.data.get("jars",[])
        if jars:
            jar=jars[self.index]
            if self.eating:
                paragraph("Држи лев клик и влечи го ножот по лепчето. Намачкај барем 70% па касни!",220)
                point=None
                if u.down and self.bite<0 and u.hit(X,Y,800,500):
                    x,y=self.cursor
                    dx=(x-389+34*math.sin(.09))/math.cos(.09)
                    dz=(y-246+self.kitchen.c*(34*math.cos(.09)+dx*math.sin(.09)))/self.kitchen.s
                    point=dx,dz
                self.spread.stroke(point)
                progress=self.spread.coverage
                bar(344,"Намачкано",progress,.70,1.)
                if self.bite<0 and u.button(895,510,318,58,"Касни!",RED,progress>=.70):
                    self.bite=self.time
                    self.watchers[0].react("belly",self.time)
                    self.watchers[1].react("thumbs",self.time)
                    self.sounds.play("bite")
                if self.bite>=0 and self.time-self.bite>=.75:
                    msg=shelf.use(self.data,jar["id"],"eat",self.sim,self.site)
                    self.show_jar(self.index)
                    self.say("Мали",msg)
                return
            for j,i in enumerate(self.page()):
                if u.click and 80+133*j<self.cursor[0]<186+133*j and 115<self.cursor[1]<268:
                    self.watchers[0].react("peer",self.time)
                    self.show_jar(i)
                    self.sounds.play("jar")
                    return
            text(f"Квалитет   {jar['quality']} / 100",895,198,21,RED,True)
            for x,sign in [(895,-1),(1156,1)]:
                if u.button(x,242,57,42,"←" if sign<0 else "→"):
                    self.show_jar(self.index+sign)
                    return
            text(f"{self.index+1} / {len(jars)}",1054,250,20,INK,True,180,True)
            if u.button(895,303,318,44,"Намачкај лепче"):
                self.eating=True
                self.watchers[1].react("offer",self.time)
                self.spread=Spread()
                self.say("Мали","Не штеди, лебот е дебел!")
                return
            for i,(act,label) in enumerate([("gift","Подари ѝ на баба"),("sell","Продади на пазар")]):
                if u.button(895,354+i*51,318,44,label):
                    self.watchers[0].react("heart" if act=="gift" else "count",self.time)
                    msg=shelf.use(self.data,jar["id"],act,self.sim,self.site)
                    self.show_jar(self.index)
                    self.say("Баба",msg)
                    return
        else:
            box(190,245,500,118,DARK)
            text("Нема тегли",440,278,39,GOLD,True,0,True)
        if u.button(895,480,318,46,"Нова тура",RED):
            self.restart(self.batch.seed+1,0)
        if u.button(895,540,318,46,"Назад",INK):
            return False
