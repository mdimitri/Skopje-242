"""Close-up ajvar workbench. Input, presentation and stage transitions."""
import math
import pyray as rl
import font

from sandboxes.runtime.manager import box, settings_button, text, INK, MILK, GOLD, PAPER, RED, GREEN
from .batch import Batch, Spread, COUNT, STAGES, TARGET, PEEL, TURNS, BITES, JAR
from . import art, shelf, table, yard
from .sounds import Sounds
from .roast_lines import Banter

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
        self.time = self.rotation = self.regrip = 0.
        self.confirm = self.debug = self.guide = False
        self.speed = 1.
        self.index = -1
        self.restart(seed,0)
        if data.get("gifts",{}).get(site):
            self.say("Баба", "Уште зборуваат за твојата тегла. Пак ќе правиме?")
        elif data.get("spoiled"):
            self.say("Баба","Денес јас го чувам маслото. Знам што беше лани!")

    def prepare(self, volume):
        self.sounds.prepare(volume)

    def restart(self, seed, stage):
        self.stage = stage
        self.batch = Batch.fixture(seed,stage)
        self.snaps={}
        self.orbit = table.Orbit()
        if stage==4:
            self.orbit.move(13,0)
        self.watchers=(yard.Watcher("Баба",-1),yard.Watcher("Тетка",1))
        self.design = ["Домашен ајвар", "Од нашето маало", (seed*7)%(16*len(art.THEMES)), 0, 0]
        self.tip = (.15,.45)
        self.oilspot = (-.43,-.37)
        self.tap = self.wood = self.kick = self.bite = -1.
        self.door = self.swing = 0
        self.tending=stage in (0,3)
        self.fired=False
        self.logs=0
        self.log_age=0.
        self.roast_view=None
        self.banter=Banter(seed)
        self.embers=0.
        self.match=-1.
        self.rest=float(stage==3)
        self.spin = 0.
        self.feed=list(table.FEED)
        self.fallen=set()
        self.landing=None
        self.pattern=0
        self.trace=0
        self.wipe_prev=None
        self.rubs=[0]*24
        self.hot = -1
        self.drop = self.hover = None
        self.eating = self.held = self.oiling = self.album = False
        self.scraps = []
        self.spray=[]
        self.wiping=False
        self.rim=set(range(24))
        self.spread = Spread()
        self.carrying = self.mixing = False
        self.bites = 0
        self.saved = None
        self.crackle = 0.
        self.last_sizzle = -1
        self.focus = self.lift = -1
        self.last = self.drag = None
        self.rotation = self.elapsed = self.tilt = self.spin_jar = 0.
        self.grab=None
        self.confirm = self.guide = False
        self.say("Баба","Отвори ја вратничката на ќумбето. Ќе запалиме оган!")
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

    def comment(self,event):
        if self.time-self.spoken>=8.:
            self.say(*self.banter.next(event))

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
        if stage==4:
            self.orbit.move(13,0)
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
            path=folder/(jar["id"]+".jpg")
            self.kitchen.export(self,path)
            self.saved=(path,self.time)
            return True
        except OSError:
            self.saved=None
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
                if self.bite<0 and not self.bites:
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
            settings_button(u,514,484,245,54)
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
            previous=self.rotation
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
            motion=min(1.,abs(self.rotation-previous)/max(.001,dt))
            self.regrip+=(motion-self.regrip)*(1-math.exp(-dt*13))
        self.cursor = table.local(7 if self.eating else step,max(5,min(795,u.x-X)),max(5,min(495,u.y-Y)))
        if self.time-self.spoken > 26 and not self.album:
            if step==0:
                if not self.tending:
                    self.comment("idle")
            elif step<=3:
                self.comment(("idle","peel","grind","cook")[step])
            else:
                self.comment("idle")
        age=self.time-self.spoken
        if step in (1,2,3):
            self.embers=90. if b.fuel>0 else max(0.,self.embers-dt)
        flame=step in (0,3) and self.fire>0
        self.sounds.update(flame and not b.ruined and dt>0, (self.who,self.msg) if age<3.7 and dt>0 and not self.album else None)
        for watcher in self.watchers:
            watcher.update(dt,self)
        if step in (0,3) and not self.tending:
            self.orbit.move(dt*26*(rl.is_key_down(rl.KEY_W)-rl.is_key_down(rl.KEY_S)),
                            dt*36*(rl.is_key_down(rl.KEY_D)-rl.is_key_down(rl.KEY_A)),roasting=True)
            if key(rl.KEY_R):
                self.orbit=table.Orbit()
        if step==3 and not self.tending:
            self.orbit.move(min(0,35-self.orbit.pitch),max(-21,min(21,self.orbit.yaw))-self.orbit.yaw)
        if step==0 and not self.tending:
            self.move_pepper(u,dt)
        if step==4 and not (self.wiping or b.ruined):
            self.held=u.down and not b.pouring
            before,lost=b.fill,b.spill
            sx,sy=table.screen(4,*self.cursor)
            sx,sy=max(78,min(724,sx)),max(167,min(430,sy))
            height=table.landing_height(sx,b)
            target=self.orbit.plane(sx,sy,height)
            b.transfer(dt,target,u.down,self.time)
            if b.spill>lost:
                self.watchers[0].react("facepalm",self.time)
            elif before==0<b.fill or before<.90<=b.fill:
                self.watchers[1].react("clap",self.time)
        self.kitchen.draw_frame(self)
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
        speaking=self.time-self.spoken<3.7
        box(40,638,800,54,PAPER if speaking else INK)
        if speaking:
            box(40,638,109,54,RED)
            x=96 if self.who=="Баба" else 774
            rl.draw_triangle((x-17,640),(x+17,640),(x,622),RED if self.who=="Баба" else PAPER)
        text(self.who,56,653,20,MILK if speaking else GOLD,True,92)
        text(self.msg,163,653,19,INK if speaking else PAPER,speaking,655)
        text("Esc   Назад",1120,655,17,PAPER,True)
        text("QC    F1–F8" if self.qc else "Домашна зимница",870,655,17,GOLD,True,228)
        if self.saved and step==6 and not self.eating and self.time-self.saved[1]<8:
            box(56,135,768,63,DARK)
            text("Зачувана фотографија   •   JPEG",71,142,17,GOLD,True)
            text(str(self.saved[0]),71,167,16,MILK,False,737)
        if self.debug:
            text(f"F9   ×{self.speed:g}     F10   Повтори",865,690,14,GOLD)
            box(40,119,800,36,DARK)
            text(f"QC   seed {b.seed}    {rl.get_fps()} FPS    x {u.x-X:.0f}   y {u.y-Y:.0f}    "
                 f"{self.elapsed:.1f} s    {b.temp:.1f} °C    {b.consistency:.3f}    Q {b.quality}",
                 55,127,17,GOLD,True,765)
        return True

    @property
    def fire(self):
        if self.stage==0:
            if self.door==3 or self.swing and self.time-self.kick<.68:
                return .56
            if not self.logs:
                return 0.
            progress=max(0.,2*self.batch.roasted-(self.logs-1))
            return min(.56+.44*min(1.,self.log_age/16),1.-.75*min(1.,progress)**2)
        if self.door==3 or self.time-self.kick<.68:
            return 1.
        return min(1.,self.batch.fuel*.6+.22*min(1.,self.embers/9))

    def stoke(self,u,dt):
        cooking=self.stage==3
        scale=.83 if cooking else 1.
        base=table.POT_Y-122 if cooking else 0
        door=self.orbit.screen(0,245*scale,base-97*scale)
        logs=self.orbit.screen(-365,95,-185)
        target=logs if self.door==1 and not self.carrying else door
        if self.door==3:
            target=self.orbit.screen(-133*scale,288*scale,base-97*scale)
        hit=u.hit(X,Y,800,500) and math.dist(self.cursor,target)<(94 if target==logs else 75)
        ready=self.time-max(self.wood,self.kick,self.match)>.68 and (not self.door or self.swing>=1.)
        if ready and (self.tending or not self.batch.fuel or hit):
            label=("Отвори","Стави внатре" if self.carrying else "Земи дрво","Запали","Затвори со нога")[self.door]
            x,y=X+target[0],Y+target[1]
            colour=GOLD if hit else MILK
            rl.draw_ring((x,y),33,36+2*math.sin(5*self.time),0,360,48,colour)
            xx,yy=max(X+80,min(X+720,x)),y-53 if y>Y+449 else y+50
            box(xx-78,yy-15,156,30,DARK)
            text(label,xx,yy-11,16,colour,True,150,True)
        if ready and hit and u.click:
            if self.door==0:
                if not self.started:
                    self.started=True
                    self.elapsed=0.
                self.door=1
            elif self.door==1 and not self.carrying:
                self.carrying=True
            elif self.door==1:
                self.carrying=False
                self.wood=self.time
                hot=(self.embers or self.batch.fuel) if cooking else self.logs
                self.door=3 if hot else 2
            elif self.door==2:
                self.match=self.time
                self.door=3
            else:
                self.kick=self.time
                self.door=0
                self.watchers[1].react("thumbs",self.time)
            self.sounds.play("turn",.7)
        if cooking and self.door and self.roast_view is None:
            self.roast_view,self.orbit=self.orbit,table.Orbit()
        if self.door:
            self.swing=min(1.,self.swing+dt*3)
        elif self.swing and self.time-self.kick>.24:
            self.swing=max(0.,self.swing-dt*9)
            if not self.swing:
                if cooking:
                    self.batch.fuel+=13.5
                else:
                    self.logs+=1
                    self.log_age=0.
                self.fired=True
                self.sounds.play("turn",.52)
        self.tending=not self.fired or self.door!=0 or self.time-self.kick<.68
        if not self.tending and self.roast_view is not None:
            self.orbit=self.roast_view
            self.roast_view=None

    def move_pepper(self,u,dt):
        b=self.batch
        for p in b.peppers:
            if p.fall:
                p.fall=max(0.,p.fall-dt/.38)
                if not p.fall:
                    self.sounds.play("turn",.62)
        inside=u.hit(X,Y,800,500)
        i=table.pepper_pick(b,*self.orbit.plane(*self.cursor)) if inside else -1
        if u.down and self.lift<0 and i>=0:
            self.comment("inspect")
            self.lift=i
            self.anchor=self.cursor
        self.hot=i
        if self.lift>=0:
            i=self.lift
            x,z,_=table.ROAST[b.peppers[i].slot]
            bx,bz,rim=table.BASIN
            sx,sy=self.orbit.screen(bx,bz,rim)
            # Aim at the rim with the pointer while the tongs stay above the stove.
            self.over_pan=inside and math.dist(self.cursor,(sx,sy))<=43
            self.swap=None
            if inside and not self.over_pan and math.dist(self.cursor,self.anchor)>15:
                spot=self.orbit.plane(*self.cursor)
                other=min(b.peppers,key=lambda p:math.dist(spot,table.ROAST[p.slot][:2]))
                if other is not b.peppers[i] and math.dist(spot,table.ROAST[other.slot][:2])<66:
                    self.swap=other
            if self.over_pan:
                self.carried=bx,bz
            elif self.swap:
                self.carried=table.ROAST[self.swap.slot][:2]
            else:
                dx,dy=self.cursor[0]-self.anchor[0],self.cursor[1]-self.anchor[1]
                vx,vy=sx-self.anchor[0],sy-self.anchor[1]
                f=max(0.,min(1.,(dx*vx+dy*vy)/max(1.,vx*vx+vy*vy)))
                # Follow sideways motion in the camera's horizontal and depth directions.
                yaw=math.radians(self.orbit.yaw)
                rx,rz=dx-vx*f,dy-vy*f
                self.carried=(x+(bx-x)*f+rx*math.cos(yaw)+rz*math.sin(yaw),
                              z+(bz-z)*f+rz*math.cos(yaw)-rx*math.sin(yaw))
            self.hot=i
            if not u.down:
                if self.over_pan:
                    if b.take(i):
                        b.peppers[i].fall=1.
                        self.comment("done")
                        self.hot=-1
                    else:
                        self.comment("early")
                elif self.swap:
                    p=b.peppers[i]
                    p.slot,self.swap.slot=self.swap.slot,p.slot
                    self.sounds.roast(0,self.fire*.55)
                self.lift=-1
        self.log_age+=dt
        b.roast(dt,self.lift,self.fire)

    def roast(self,u,dt):
        b=self.batch
        if not self.tending and self.logs==1 and b.roasted>=.5-1e-9:
            self.fired=False
            self.tending=True
            self.lift=self.hot=-1
            for p in b.peppers:
                p.lift=p.turn=0.
            self.roast_view,self.orbit=self.orbit,table.Orbit()
            self.say(*self.banter.next("wood"))
        if self.tending:
            if self.roast_view is not None:
                paragraph("На половина сме! Отвори ја вратничката, додај уште едно дрво и затвори со нога. Има жар, не треба кибрит.",199)
                text("Печењето е запрено додека додадеш дрво.",895,331,17,RED,True,318)
            else:
                paragraph("Кликни на вратничката. Земи дрво од купот и кликни во ќумбето. Запали го дрвото и затвори со нога.",199)
                text("Цел   /   70–90% од двете страни",895,331,19,GREEN,True)
            text("Држи лев клик за да видиш одоздола.",895,383,18,INK,True,318)
            text("Влечи за поместување. Десен клик врти.",895,411,18,INK,True,318)
            self.stoke(u,dt)
            if not self.started and u.button(895,500,318,57,f"Остава   ({len(self.data.get('jars',[]))})"):
                self.show_jar(-1)
            return
        text("Држи лев клик",895,195,18,RED,True,132)
        text("Види одоздола",1042,195,18,INK,True,172)
        text("Десен клик",895,221,15,RED,True)
        text("Преврти ја",1042,221,18,INK,True)
        text("Влечи и пушти",895,247,17,RED,True)
        text("Замени / во тава",1042,247,18,INK,True,172)
        text("W/S  Наклон    A/D  Врти    R  Врати",895,280,16,INK,True,321)
        heat=self.fire
        text(f"Оган  {round(100*heat)}%",895,306,16,RED,True)
        box(1006,311,207,9,(211,181,141,255))
        box(1006,311,207*heat,9,RED)
        i=self.hot
        for k,p in enumerate(b.peppers):
            if p.off or k==self.lift or min(p.heat)<TARGET:
                continue
            sx,sy=self.orbit.screen(*table.ROAST[p.slot][:2],57)
            box(X+sx-34,Y+sy-11,68,22,GREEN)
            text("Готова",X+sx,Y+sy-10,15,MILK,True,66,True)
        if self.lift>=0:
            p=b.peppers[i]
            ready=min(p.heat)>=TARGET
            bx,bz,rim=table.BASIN
            sx,sy=self.orbit.screen(bx,bz,rim)
            px,py=X+sx,Y+sy
            colour=GREEN if ready and self.over_pan else GOLD if ready else RED
            rl.draw_ring((px,py),37,41,0,360,48,colour)
            ax,ay=self.orbit.screen(*self.carried,27+72*p.lift)
            tx,tz=self.orbit.screen(*self.carried,rim if self.over_pan else 1)
            for j in range(1,10):
                disc(X+ax+(tx-ax)*j/10,Y+ay+(tz-ay)*j/10,2.4,MILK)
            disc(X+tx,Y+tz,6,colour)
            if self.swap:
                rl.draw_ring((X+tx,Y+tz),28,32,0,360,40,GOLD)
                text("Премести" if self.swap.off else "Замени",X+tx,Y+tz+30,17,MILK,True,116,True)
            label=("Пушти" if self.over_pan else "Во тавата") if ready else "Недопечена"
            ly=min(Y+471,py+42)
            box(px-59,ly,118,26,DARK)
            text(label,px,ly+2,16,MILK,True,114,True)
        if dt and not self.tending and self.fire and self.time>=self.crackle:
            hot=sum(not p.off and k!=self.lift and max(p.heat)>.035 for k,p in enumerate(b.peppers))
            if hot:
                self.last_sizzle=(self.last_sizzle+1+int(self.time*37)%5)%6
                self.sounds.roast(self.last_sizzle,self.fire*math.sqrt(hot/5))
                self.crackle=self.time+(1.75+.39*math.sin(7*self.time))*math.sqrt(5/hot)/max(.5,self.fire)
        if i>=0:
            p=b.peppers[i]
            if rl.is_mouse_button_pressed(1) and self.lift<0 and not p.turn:
                p.side ^= 1
                p.turn=math.pi
                self.sounds.roast(i%2,self.fire*.65)
                done=p.heat[1-p.side]
                if done>.90:
                    self.comment("burnt")
                elif done>=TARGET:
                    self.comment("turn")
            if self.lift<0 and (key(rl.KEY_SPACE) or rl.get_mouse_wheel_move()):
                if b.take(i):
                    self.lift=-1
                    self.comment("done")
                else:
                    self.comment("early")
            bar(338,"Одозгора",int(100*p.heat[1-p.side])/100,TARGET,.90)
            if self.lift==i or rl.is_key_down(rl.KEY_H):
                bar(404,"Долна страна",int(100*p.heat[p.side])/100,TARGET,.90)
                px,pz=self.carried if self.lift==i else table.ROAST[p.slot][:2]
                sx,sy=self.orbit.screen(px,pz,27+72*p.lift)
                x,y=X+sx,Y+max(41,sy-54)
                heat=p.heat[p.side]
                colour=RED if heat>.90 else GREEN if heat>=TARGET else GOLD
                disc(x,y,36,DARK)
                rl.draw_ring((x,y),28,33,0,360,52,IRON)
                rl.draw_ring((x,y),28,33,-90,-90+360*min(1.,heat),52,colour)
                a=self.time*3
                disc(x+31*math.cos(a),y+31*math.sin(a),3,MILK)
                text(f"{int(100*heat)}%",x,y-10,16,MILK,True,52,True)
            else:
                text("Држи лев клик за проверка",895,406,19,RED,True)
        else:
            text("Покажи кон пиперка",895,377,20,RED,True)
        text("За ајвар: 70–90% од двете страни",895,471,16,GREEN,True)
        text("На средина се пече најбрзо.",895,494,16,RED,True)
        n=sum(p.off for p in b.peppers)
        if u.button(895,521,318,55,f"Излупи   {n} / 5",GREEN,n==COUNT and not any(p.fall for p in b.peppers)):
            self.go(1,"Држи ја за рачката. Лушпите на едно место!")

    def peel(self,u,dt):
        b=self.batch
        p=b.peppers[b.pepper]
        paragraph("W/S за вртење. Излупи барем 50% и извади ја срцевината. Лушпите и семките што ќе ги оставиш одат во теглата. H за помош.",200)
        self.guide=rl.is_key_down(rl.KEY_H)
        up=rl.is_key_down(rl.KEY_W) or rl.is_key_down(rl.KEY_D)
        down=rl.is_key_down(rl.KEY_S) or rl.is_key_down(rl.KEY_A)
        p.rotation += dt*3.1*(up-down)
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
                self.comment("peel")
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
        bar(355,"Излупено",math.floor(p.clean*100)/100,PEEL,1.)
        text("Срцевината е извадена" if p.core else "Извади ја срцевината",895,412,17,GREEN if p.core else RED,True)
        if u.button(895,521,318,55,"Во мелница" if b.pepper==4 else "Следна пиперка",GREEN,p.ready):
            if b.advance_pepper():
                self.go(2,"Врти рамномерно. И мене да ми оставиш малку!")
            else:
                self.comment("peel")

    def grind(self,u,dt):
        b=self.batch
        x,y=self.cursor
        paragraph("Повлечи до зелениот круг и пушти. Ако падне на масата, земи ја пак. Држи лев клик и врти околу оската.",196)
        self.spin=max(0.,self.spin-dt)
        if u.click and u.hit(X,Y,800,500):
            hits=[(math.hypot((x-px)/90,(y-py)/20),i) for i,(px,py) in enumerate(self.feed)
                  if not b.peppers[i].fed]
            if hits and min(hits)[0]<1.1:
                self.drag=min(hits)[1]
                self.last=None
        if self.drag is not None:
            i=self.drag
            sx,sy=table.screen(2,x,y)
            mx,my=self.orbit.screen(-38,53,154)
            over=u.hit(X,Y,800,500) and math.hypot((sx-mx)/76,(sy-my)/29)<1.
            colour=(86,255,158,255) if over else GOLD
            rim=[self.orbit.screen(-38+96*math.sin(a*.15708),53+96*math.cos(a*.15708),154) for a in range(41)]
            for a,d in zip(rim,rim[1:]):
                line((X+a[0],Y+a[1]),(X+d[0],Y+d[1]),3,colour)
            # Keep missed peppers on the visible part of the worktop.
            px=max(87,min(714,x))
            py=max(361,min(464,y+64))
            if 176<px<439:
                px=172 if px<290 else 444
            self.landing=(mx,my) if over else table.screen(2,px,py)
            tx,ty=self.landing
            for j in range(1,11):
                disc(X+sx+(tx-sx)*j/10,Y+sy-36+(ty-sy+36)*j/10,2.4,MILK)
            rl.draw_ring((X+tx,Y+ty),8,12,0,360,32,colour)
            box(X+tx-53,Y+ty+16,106,26,DARK)
            text("Пушти" if over else "На маса",X+tx,Y+ty+19,16,colour,True,100,True)
            if not u.down:
                if over:
                    b.peppers[i].fed=True
                    b.fed+=1
                    self.drop=(i,self.time)
                    self.watchers[0].react("peer",self.time)
                    self.sounds.play("pop",.67)
                else:
                    self.feed[i]=(px,py)
                    self.fallen.add(i)
                    self.drop=(i,self.time,x,y)
                    self.sounds.play("turn",.52)
                self.drag=None
                self.comment("grind")
        elif b.fed>b.turns:
            cx,cy=table.screen(2,*table.CRANK)
            dx,dy=u.x-X-cx,u.y-Y-cy
            a=math.atan2(dy,dx)
            hub=(X+cx,Y+cy)
            rl.draw_ring(hub,80,84,0,360,72,(255,239,181,125))
            rl.draw_ring(hub,78,86,-90,-90+360*((b.turns*TURNS)%1),72,GOLD)
            for k in range(6):
                theta=self.time*2.7-k*.115
                disc(hub[0]+82*math.cos(theta),hub[1]+82*math.sin(theta),6-k*.8,GOLD)
            disc(hub[0]+82*math.cos(a),hub[1]+82*math.sin(a),7,MILK)
            if u.down and (self.last is not None or u.hit(X,Y,800,500)) and math.hypot(dx,dy)>16:
                delta=math.remainder(a-self.last,math.tau) if self.last is not None else 0.
                if self.last is not None and abs(delta)<1.65:
                    before=int(b.turns*TURNS*4)
                    b.angle+=delta
                    b.sweep(delta)
                    count=int(b.turns*28)
                    self.spray.extend([self.time]*(count-len(self.spray)))
                    self.spin=.18
                    if int(b.turns)>before//(4*TURNS):
                        self.watchers[1].react("clap",self.time)
                        self.comment("grind")
                    if int(b.turns*TURNS*4)!=before:
                        self.sounds.play('grind',.91+.045*b.fed)
                self.last=a
            else:
                self.last=None
        else:
            self.last=None
        text(f"Во инка   {b.fed} / 5",895,339,21,GREEN,True)
        bar(402,"Сомелено",b.turns/5,.98,1)
        text(f"Кругови   {int(b.turns*TURNS)} / {COUNT*TURNS}",895,466,18,RED,True)
        if u.button(895,523,318,57,"Стави во тенџере",GREEN,b.turns>=5):
            self.go(3,"Стави дрво, не цела шума. Огнот доцни!")

    def stir_guide(self):
        names=("Осумка","Оро","Детелинка","Бранови")
        def point(i):
            a=math.tau*i/32
            s,c=math.sin(a),math.cos(a)
            if self.pattern==0:
                return .72*s,.48*math.sin(2*a)
            if self.pattern==1:
                return .72*c,.72*s
            if self.pattern==2:
                return .79*c*math.cos(3*a),.79*s*math.cos(3*a)
            return .71*c,.46*math.sin(3*a)
        text(f"По желба   •   {names[self.pattern]}   {self.trace}/32",895,255,17,GREEN,True,318)
        for i in range(32):
            a,b=point(i)
            x,y=self.orbit.screen(a*169,b*169,table.POT_Y-17)
            disc(X+x,Y+y,5 if i==self.trace else 2,GOLD if i>=self.trace else MILK)
        if self.mixing and math.dist(self.tip,point(self.trace))<.28:
            self.trace+=1
            if self.trace==32:
                self.trace=0
                self.pattern=(self.pattern+1)%len(names)
                self.comment("pattern")
                self.watchers[1].react("clap",self.time)
                self.sounds.play("pop")

    def cook(self,u,dt):
        b=self.batch
        self.stoke(u,dt)
        if not self.fired:
            paragraph("Има жар! Додај дрво и затвори со нога." if self.embers else
                      "Отвори го ќумбето, стави дрво, запали и затвори со нога.",194)
            text("Пржењето уште не почна.",895,377,19,GREEN,True)
            return
        paragraph("Лев клик меша, десен додава масло. WASD поглед, R ресет.",190)
        warning="ГОРИ! Тргни со мешалката!" if b.temp>88 or (b.temp>60 and not b.stir) else "Прежешко! Без дрва!" if b.temp>82 else ""
        if warning:
            box(895,247,318,38,RED)
            text(warning,1054,255,18,MILK,True,303,True)
        elif not self.tending:
            self.stir_guide()
        x,y=self.cursor
        oil_button=not self.mixing and u.down and u.hit(1057,300,156,47)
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
        self.mixing=u.down and not (self.oiling or self.tending) and (u.hit(X,Y,800,500) or self.mixing)
        if self.mixing:
            radius=max(1.,math.hypot(dx,dz))
            dx,dz=dx/radius,dz/radius
            follow=1.-math.exp(-dt*(16.-7*b.cooked))
            self.tip=tuple(a+(b0-a)*follow for a,b0 in zip(self.tip,(dx,dz)))
        b.cook(dt,self.tip if self.mixing else None,self.oilspot if self.oiling else None)
        bar(352,"Температура",b.temp/100,.58,.82," °C")
        bar(411,"Густина",b.consistency,.39,.73)
        bar(470,"Измешано",b.pot.uniformity,.78,1.)
        bar(529,"Испржено",b.cooked,.97,1)
        text(f"Оган {b.fuel:.0f} с    Загорено {b.brown}%",895,587,16,RED,True)
        if self.time-self.spoken>9.:
            if b.temp>82:
                self.comment("hot")
            elif not b.stir and b.temp>58:
                self.comment("hot")
            elif b.consistency>.73:
                self.say("Баба","Без масло! Мешај на тивко да се сврзе.")
            elif b.pot.amount>.39 and b.pot.uniformity<.78:
                self.say("Тетка","Езерце масло гледам таму. Мешај насекаде!")
        if b.ruined:
            self.watchers[0].react("facepalm",self.time)
            self.data["spoiled"]=self.data.get("spoiled",0)+1
        elif b.cooked>=1 and not self.tending:
            self.go(4,"Малку загоре, ама ќе го јадеме!" if b.brown>=30 else "До вратот, а не до капачето!")

    def aim(self,b):
        x,z=b.centre
        ready=b.on_jar and b.ladle>0
        mint=(96,255,161,255)
        colour=mint if ready else GOLD if b.in_pot else RED
        rim=[self.orbit.screen(JAR[0]+60*math.cos(i*math.pi/24),JAR[1]+60*math.sin(i*math.pi/24),88) for i in range(49)]
        for a,d in zip(rim,rim[1:]):
            line((X+a[0],Y+a[1]),(X+d[0],Y+d[1]),4,mint if ready else GOLD)
        sx,sy=self.orbit.screen(x,z,table.landing_height(self.orbit.screen(x,z,88)[0],b))
        if not (10<sx<790 and 12<sy<488):
            return
        px,py=X+sx,Y+sy
        if b.ladle and not b.pouring:
            ax,ay=self.orbit.screen(x,z,table.bowl_height(b,self.held))
            for i in range(1,10):
                disc(px+(ax-sx)*i/10,py+(ay-sy)*i/10,2.4,MILK)
        disc(px,py,12,DARK)
        rl.draw_ring((px,py),9,12,0,360,32,colour)
        disc(px,py,4,colour)
        if b.pouring:
            label="Се полни" if ready else "Се истура"
        elif not b.ladle:
            label="Црпни" if b.in_pot else "До тенџерето"
        else:
            label="Пушти" if ready else "Носи полека"
        tx,ty=max(X+70,min(X+730,px)),min(Y+480,py+33)
        box(tx-66,ty-14,132,28,DARK)
        text(label,tx,ty-10,16,MILK,True,128,True)

    def pour(self,u,dt):
        b=self.batch
        if self.wiping:
            paragraph("Држи лев клик и триј го работ со крпата. Помини два круга. За прелеан ајвар треба уште еден.",200)
            passes=3 if b.overflow else 2
            pos=(u.x-X,u.y-Y)
            if u.down and u.hit(X,Y,800,500):
                if self.wipe_prev is not None:
                    travel=math.dist(pos,self.wipe_prev)
                    if 0<travel<84:
                        mid=tuple((a+b)*.5 for a,b in zip(pos,self.wipe_prev))
                        for i,(x,y,z) in table.rim_spots():
                            centre=self.orbit.screen(x,z,y)
                            if i in self.rim and min(math.dist(centre,pos), math.dist(centre,mid))<25:
                                self.rubs[i]+=min(15,travel)
                                if self.rubs[i]>=passes*15:
                                    self.rim.remove(i)
                                    if not self.rim:
                                        self.watchers[0].react("thumbs",self.time)
                self.wipe_prev=pos
            else:
                self.wipe_prev=None
            progress=sum(min(n,passes*15) for n in self.rubs)/(24*passes*15)
            if progress>.65:
                for i,(x,y,z) in table.rim_spots():
                    if i in self.rim:
                        sx,sy=self.orbit.screen(x,z,y)
                        rl.draw_circle_lines(int(X+sx),int(Y+sy),9,GOLD)
            bar(350,"Избришано",progress,.99,1.)
            if u.button(895,523,318,57,"Затвори ја теглата",GREEN,not self.rim):
                self.go(5,"А сега потпиши ја. Да се знае кој ја направи!")
            return
        paragraph("Држи лев клик во тенџерето. Носи ја црпалката полека. Пушти кога кругот ќе позелени.",200)
        self.aim(b)
        bar(320,"Во црпалката",b.ladle/.29,.85,1.)
        bar(386,"Во теглата",b.fill,.9,.98)
        text(f"Истурено  {round(b.spill*100)}%",895,448,18,RED,True)
        free=max(0.,1.-b.fill)
        caution=b.ladle>free+.001
        msg="Се прелеа! Земи ја крпата." if b.overflow else "Ќе се прелее! Врати ја и црпни помалку." if caution else "Цел 90–98%. Не полни до капачето."
        text(msg,895,481,17,RED if caution or b.overflow else INK,True,319)
        if u.button(895,523,318,57,"Избриши го работ",GREEN,b.fill>=.9):
            self.orbit=table.Orbit()
            self.wiping=True
            self.say("Баба","Прво крпчето, па капачето!")

    def editor(self,u,dt):
        b=self.batch
        if u.click:
            self.focus=-1
        if self.album:
            self.album_view(u)
            return
        pulse=math.sin(self.time*2.7)
        for i in range(2):
            y=199+i*49
            if u.click and u.hit(895,y,318,43):
                self.focus=i
            box(895,y,318,43,MILK if self.focus!=i else GOLD)
            text(self.design[i]+("|" if self.focus==i and pulse>0 else ""),905,y+9,20,INK,True,266)
            pen=1186+2*pulse
            line((pen,y+27),(pen+12,y+15),4,RED)
            line((pen-3,y+30),(pen+15,y+30),2,INK)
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
                disc(1136,y+11,3.8+pulse,GOLD)
            else:
                text(art.FONTS[idx].stem.upper(),1054,y+12,17,INK,True,190,True)
        for i,colors in enumerate(art.PALETTES):
            x=912+31*i
            if u.click and u.hit(x-14,418,29,33):
                self.design[4]=i
            disc(x,434,14 if i==self.design[4] else 12,INK)
            disc(x,434,10,rl.get_color(int(colors[0][1:]+"ff",16)))
        text("Пиши на двата реда. Кликни за налепници.",895,464,16,INK,False,317)
        text("Влечи за вртење и навалување",895,488,16,INK,False,317)
        if u.button(895,523,318,58,"Зачувај ја теглата",RED,bool(self.design[0].strip())):
            self.watchers[0].react("clap",self.time)
            jar=shelf.seal(self.data,self.design,b.quality,b.seed,getattr(self.sim,"lik",0),self.site)
            jar.update(flakes=b.flakes,pits=b.pits,brown=b.brown)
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
                if u.down and not self.bites and self.bite<0 and u.hit(X,Y,800,500):
                    x,y=self.cursor
                    dx=(x-389+34*math.sin(.09))/math.cos(.09)
                    dz=(y-246+self.kitchen.c*(34*math.cos(.09)+dx*math.sin(.09)))/self.kitchen.s
                    point=dx,dz
                self.spread.stroke(point)
                progress=self.spread.coverage
                bar(344,"Намачкано",progress,.70,1.)
                text(f"Залаци   {self.bites} / {BITES}",895,429,20,GREEN,True)
                if self.bite<0 and u.button(895,510,318,58,"Касни!",RED,progress>=.70):
                    self.bite=self.time
                    self.watchers[0].react("belly",self.time)
                    self.watchers[1].react("thumbs",self.time)
                    self.sounds.play("bite")
                if self.bite>=0 and self.time-self.bite>=.75:
                    self.bites+=1
                    self.bite=-1.
                    if self.bites<BITES:
                        return
                    msg=shelf.use(self.data,jar["id"],"eat",self.sim,self.site)
                    self.show_jar(self.index)
                    self.say("Баба",msg)
                return
            for j,i in enumerate(self.page()):
                if u.click and 80+133*j<self.cursor[0]<186+133*j and 115<self.cursor[1]<268:
                    self.watchers[0].react("peer",self.time)
                    self.show_jar(i)
                    self.sounds.play("jar")
                    return
            text(f"Квалитет   {jar['quality']} / 100",895,185,21,RED,True)
            text(f"Лушпи {jar.get('flakes',0)}%   Семки {jar.get('pits',0)}   Загорено {jar.get('brown',0)}%",895,214,15,INK,True,318)
            for x,sign in [(895,-1),(1156,1)]:
                if u.button(x,242,57,42,"←" if sign<0 else "→"):
                    self.show_jar(self.index+sign)
                    return
            text(f"{self.index+1} / {len(jars)}",1054,250,20,INK,True,180,True)
            if u.button(895,303,318,44,"Намачкај лепче"):
                self.eating=True
                self.bites=0
                self.watchers[0].react("offer",self.time)
                self.spread=Spread()
                self.say("Баба","Не штеди, лебот е дебел, а ти си ми ослабел нешто!")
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
