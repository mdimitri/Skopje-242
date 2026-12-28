"""06 • Вулканизер. All units, torque and pressures are game job-card values."""
import cmath
import math
import random

import numpy as np
import pyray as rl
import gl3d
import vehicles as cars
from .workbench import Activity, V, UP, DARK, BLUE, STEEL, GOLD, MILK, ICE, RED, LIME, INK
from .workbench import box, text, near, hint, line, dot, ring, cylinder, cube, ball

STEPS = ("Дигалка","Клуч","Во вода","Газиште","Притисок","Баланс","Монтажа","Пробно возење","Сервисна книшка")
SUMMER, WINTER = "Летна", "Зимска"
CX,CY = 480,362
RUBBER = (31,35,39,255)
RIM = (185,192,195,255)
ORDER = (0,2,4,1,3)
FACES = ("Надвор","Внатре")


def polar(i,r=1.):
    return cmath.rect(r,i*math.tau/24)


def point(i,r):
    a = polar(i,r)
    return CX+a.real,CY+a.imag


class Wheel:
    def __init__(self,seed,kind):
        rng = random.Random(seed)
        self.diameter = 17 if cars.STYLE[kind] in ("suv","pickup","van") else 13 if kind in (0,1,7) else 15
        self.width = {13:165,15:195,17:225}[self.diameter]
        self.season = rng.choice((SUMMER,WINTER))
        self.pressure = 1.15
        self.goal = {13:2.1,15:2.3,17:2.5}[self.diameter]
        self.socket = rng.choice((17,19,21))
        self.holes = set(rng.sample(range(24),2))
        self.patches = set()
        self.required = (self.diameter,self.width,self.season)
        self.stock = [self.required,(self.diameter+1,self.width,self.season),
                      (self.diameter,self.width+20,self.season),
                      (self.diameter,self.width,WINTER if self.season==SUMMER else SUMMER)]
        rng.shuffle(self.stock)
        self.tyre = None
        self.heavy = [polar(rng.randrange(24),rng.randrange(3,10)*5) for _ in FACES]
        self.clips = [{},{}]
        self.measurement = None
        self.strikes = 0

    def residual(self,face):
        return self.heavy[face]+sum(polar(i,g) for i,g in self.clips[face].items())

    def spin(self):
        self.measurement = [self.residual(i) for i in range(2)]
        return self.measurement

    def clip(self,face,index,grams):
        if grams:
            self.clips[face][index] = grams
        else:
            self.clips[face].pop(index,None)
        self.measurement = None

    def faults(self):
        issues = []
        if self.tyre!=self.required:
            issues.append("Погрешно газиште или ширина")
        if abs(self.pressure-self.goal)>.105:
            issues.append("Провери го притисокот")
        if max(abs(self.residual(i)) for i in range(2))>4:
            issues.append("Тркалото тресе")
        return issues


class Scene(Activity):
    title = "ВУЛКАНИЗЕР"
    loops = ("room","bubbles","air","motor")
    cues = ("ratchet","impact","rubber","weight")

    def __init__(self,sim,data,site,seed):
        super().__init__(sim,data,site,seed)
        car = sim.car if sim else None
        self.kind = car.kind if car else 0
        self.car = self.model(gl3d.car_scene_arrays(self.kind,car.color if car else 1,
                              car.dents if car else (),player=bool(car and car.color<0)))
        self.wheels = []
        with gl3d.carmesh.detail("high"):
            for hub,p,col in gl3d.carmesh.load(cars.IDS[self.kind])[1]:
                a = np.full((len(col),4),255,np.uint8)
                a[:,:3] = np.clip(col[:,:3]*255,0,255)
                self.wheels.append((hub,self.model((p,np.zeros((len(p),2)),a))))
        self.sidewall = self.model(self.tyre_mesh())
        self.mechanic = self.model(gl3d.ped_visual(0,2,12,0,1)[0],True)
        self.scale = 722/gl3d.visual_dims(self.kind)[0]
        self.restart()
        self.say(self.rng.choice(("Чука само над шеесет, мајсторе!",
                                  "На Партизанска ми заигра воланот. Види што му е.",
                                  "До Водно и назад, двапати пумпав. Ѕирни ја гумата.",
                                  "Ако е пак шајка, ќе отворам железарија.")))

    @staticmethod
    def tyre_mesh():
        # Lathe the bead, moulding rings, flex zone, shoulder and tread.
        section = [(151,12),(155,18),(161,19),(165,27),(171,31),(172,29),
                   (174,32),(191,36),(198,34),(199,36),(201,34),(206,33),
                   (214,28),(220,18),(224,7),(226,-10),(226,-42)]
        radius,z = np.array(section).T[:,:,None]
        angle = np.linspace(0,math.tau,145)[None,:]
        p = np.stack((radius*np.cos(angle),radius*np.sin(angle),z+0*angle),axis=-1)
        cells = np.stack((p[:-1,:-1],p[1:,:-1],p[1:,1:],p[:-1,1:]),axis=2)
        pos = cells[:,:,[0,1,2,0,2,3]].reshape(-1,3)
        return pos,np.zeros((len(pos),2)),np.tile((46,48,51,255),(len(pos),1))

    def restart(self):
        self.job = Wheel(self.seed,self.kind)
        self.stage = 0
        self.done = False
        self.face = self.angle = self.lift = self.spin = self.driven = self.lane = 0.
        self.face = 0
        self.grams = 10
        self.socket = 17
        self.bolts = [0.]*5
        self.active = self.last = None
        self.road_result = None
        self.pump = 0.
        self.torque = 0.
        self.change(0)

    def change(self,stage):
        self.stage = stage
        self.delay = .15
        self.active = self.last = None
        self.spin = 0.
        self.angle = 0
        if stage in (1,6):
            self.bolts = [0.]*5
        if stage==7:
            self.road_result = None
            self.lane = self.driven = self.worst = 0.

    def finish(self):
        if self.done:
            return
        self.done = True
        self.change(8)
        j = self.job
        self.record = f"{cars.NAMES[self.kind]}    {j.width}  R{j.diameter}    {j.pressure:.2f} bar"
        rec = dict(vehicle=self.kind,site=self.site,tyre=list(j.tyre),pressure=round(j.pressure,2),
                   residual=[round(abs(j.residual(i)),1) for i in range(2)],mistakes=j.strikes)
        self.data["tyre_slips"] = (self.data.get("tyre_slips",[])+[rec])[-20:]
        if self.sim:
            self.sim.car.flat_tires = max(0,self.sim.car.flat_tires-1)
        self.play("weight")
        self.say("Мирна како Вардар во шест сабајле!" if not j.strikes else "Е, ова веќе е за автопат!")

    def tick(self,ui,dt):
        j = self.job
        key = rl.is_key_pressed
        click = ui.click and self.delay<=0
        right = rl.is_mouse_button_down(1)
        wheel = round(rl.get_mouse_wheel_move())
        v = complex(ui.x-CX,ui.y-CY)
        tick = round(cmath.phase(v)*12/math.pi)%24
        self.air = 0.
        if self.stage==0:
            # One full downstroke lifts a quarter. Return the handle to re-grip.
            if click and near(ui,735,508+self.pump*95,62):
                self.active = True
            if self.active and ui.down:
                y = min(1.,max(0.,(ui.y-508)/95))
                travel = max(0.,y-self.pump)
                self.lift = min(1.,self.lift+travel*.30)
                self.pump = y
                if travel and self.time>self.torque:
                    self.torque = self.time+.19
                    self.play("ratchet")
            else:
                self.pump = max(0,self.pump-dt*4)
                self.active = None
            if self.lift>=1 and not ui.down:
                self.change(1)
        elif self.stage in (1,6):
            if all(x>=1 for x in self.bolts):
                if self.stage==6:
                    self.change(7)
                elif click and abs(v)<190:
                    self.play("rubber")
                    self.change(2)
                self.mix(room=.15)
                return
            if wheel:
                self.socket = (17,19,21)[((self.socket-17)//2+wheel)%3]
            if click:
                for i in range(5):
                    if near(ui,*point(i*4.8,87),37) and self.bolts[i]<1:
                        if self.socket!=j.socket:
                            self.say("Клучот лизга. Прочитај ја мерката на завртката.")
                            j.strikes += 1
                        elif self.stage==6 and i!=next(k for k in ORDER if self.bolts[k]<1):
                            self.say("Затегај вкрстено, да легне рамно.")
                        else:
                            self.active = i
                            self.play("impact")
            if self.active is not None:
                i = self.active
                a,b = point(i*4.8,87)
                w = complex(ui.x-a,ui.y-b)
                if not ui.down:
                    self.active = self.last = None
                elif abs(w)>20:
                    if self.last is not None:
                        d = cmath.phase(w/self.last)*(1 if self.stage==6 else -1)
                        self.bolts[i] = min(1,self.bolts[i]+max(0,d)/(4.6+1.6*self.bolts[i]))
                        if d>.02 and self.time>self.torque:
                            self.play("ratchet",.35)
                            self.torque = self.time+.19
                    self.last = w
                    if self.bolts[i]>=1:
                        self.active = self.last = None
                        self.play("weight")
        elif self.stage in (2,5):
            if self.spin>0:
                self.spin = max(0,self.spin-dt)
                self.mix(room=.15,motor=.48*min(1,self.spin*3))
                if not self.spin:
                    j.spin()
                    self.play("weight")
                return
            if key(rl.KEY_A) or (wheel<0 and self.stage==2):
                self.angle -= 1
            if key(rl.KEY_D) or (wheel>0 and self.stage==2):
                self.angle += 1
            if self.stage==2:
                if click and 152<abs(v)<256:
                    spot = (tick-self.angle)%24
                    if spot in j.holes-j.patches and self.submerged(spot):
                        j.patches.add(spot)
                        self.spray(ui.x,ui.y,18,ICE)
                        self.play("rubber")
                        if j.holes==j.patches:
                            self.say("Ни меурче. Држи воздух!")
                    else:
                        self.say("Гледај од каде тргнуваат меурчињата.")
            else:
                self.grams = min(60,max(5,self.grams+5*wheel))
                if key(rl.KEY_SPACE):
                    self.spin = 1.65
                if key(rl.KEY_TAB):
                    self.face = 1-self.face
                if 112<abs(v)<178 and (click or rl.is_mouse_button_pressed(1)):
                    slot = (tick-self.angle)%24
                    before = abs(j.residual(self.face))
                    j.clip(self.face,slot, self.grams if click else 0)
                    self.play("weight")
                    if abs(j.residual(self.face))>before+3:
                        self.say(self.rng.choice(("Тежината оди спроти тешката точка. Десен клик ја вади.",
                                                  "На другата страна, не во другата општина!",
                                                  "Со два вакви тега ќе игра оро на семафор.")))
            if 35<abs(v)<112 and click:
                self.last = v
            if self.last is not None and ui.down and abs(v)>20:
                self.angle += cmath.phase(v/self.last)*12/math.pi
                self.last = v
            if not ui.down:
                self.angle = round(self.angle)%24
                self.last = None
        elif self.stage==4:
            self.air = (int(ui.down and near(ui,441,530,93))-int(right)) if self.delay<=0 else 0
            j.pressure = min(3.55,max(.2,j.pressure+dt*self.air*.62))
        elif self.stage==7 and self.road_result is None:
            self.driven += dt
            turn = int(rl.is_key_down(rl.KEY_D))-int(rl.is_key_down(rl.KEY_A))
            error = j.pressure-j.goal
            wobble = sum(abs(j.residual(i)) for i in range(2))
            drift = .26 if j.tyre[1]!=j.width else 0
            grip = .69 if j.tyre[2]!=j.season else .93
            self.lane += dt*(turn*grip+.17+drift+error*.29+.43*math.sin(1.7*self.driven)+
                             wobble*.027*math.sin(10*self.driven))
            self.worst = max(self.worst,abs(self.lane))
            if self.driven>=7:
                self.road_result = j.faults()
                if self.worst>1:
                    self.road_result.append("Држи ја колата во лентата со A / D")
                if not self.road_result:
                    self.finish()
                else:
                    self.say(self.road_result[0])
        self.mix(room=.15,bubbles=.28 if self.stage==2 and any(self.submerged(k) for k in j.holes-j.patches) else 0.,
                 air=.47*abs(self.air),motor=.48*min(1,self.spin) if self.stage==5 else .23 if self.stage==7 and self.road_result is None else 0.)

    def submerged(self,k):
        return point(k+self.angle,210)[1]>415

    def vehicle(self,x,y,size,yaw):
        s = self.scale*size
        rl.draw_model_ex(self.car,V(x,y,0),UP,yaw,V(s,s,s),rl.WHITE)
        a = math.radians(yaw)
        for (u,h,v),model in self.wheels:
            pos = V(x+s*(u*math.cos(a)+v*math.sin(a)),y+h*s,s*(v*math.cos(a)-u*math.sin(a)))
            rl.draw_model_ex(model,pos,UP,yaw,V(s,s,s),rl.WHITE)

    def garage(self):
        for i in range(38):
            x = 56+(i*1069+self.time*4)%324
            ball(x,162+(i*29+self.time*8)%468,-325,1.3,(255,239,196,94))
        if self.stage in (0,8):
            lift = self.lift if not self.done else 0
            if not self.done:
                rl.draw_model_ex(self.mechanic,V(189,237,-291),UP,6+8*math.sin(1.7*self.time),
                                 V(158,158,158),rl.WHITE)
            self.vehicle(444,204+65*lift,1.,-11)
            if self.done:
                return
            cube(524,165,187,190,26,78,RED)
            for x in (455,590):
                cylinder((x,150,214),(x,150,242),18,RUBBER)
                cylinder((x,150,242),(x,150,247),10,STEEL)
            cylinder((547,165,185),(547,239+65*lift,185),14,STEEL)
            cube(547,236+65*lift,185,76,15,37,RED)
            y = 212-self.pump*95
            cylinder((578,164,230),(735,y,230),9,GOLD)
            cylinder((700,y*.78+36,230),(763,y*1.17-28,230),14,RUBBER)
            self.hands.hold(1,(735,y,240),curl=.8,size=520,axis=(1,(y-164)/157,0))
        else:
            self.rim()
        self.hands.draw()

    def rim(self):
        j = self.job
        x,y = CX,720-CY
        turn = self.angle+24*self.spin**2
        if self.stage==2:
            cube(x,150,-150,631,320,70,STEEL)
            cube(x,160,-98,605,286,23,BLUE)
            for a in (170,790):
                cylinder((a,46,80),(a,308,80),12,STEEL)
            cylinder((164,47,83),(799,47,83),16,STEEL)
        def disc(r,z,c):
            cylinder((x,y,z-6),(x,y,z),r,c,n=84)
        for r,z,c in ((227,-35,INK),(223,-22,RUBBER),(217,-15,(48,54,60,255)),
                      (208,-10,RUBBER),(182,-6,(53,58,62,255)),(177,-2,RUBBER),
                      (159,5,STEEL),(154,10,MILK),(150,14,(107,125,133,255)),(137,20,RUBBER),
                      (119,25,(85,94,99,255)),(113,28,(123,131,136,255)),(106,31,STEEL)):
            disc(r,z,c)
        rl.draw_model_ex(self.sidewall,V(x,y,0),V(0,0,1),-15*turn,V(1,1,1),rl.WHITE)
        for i in range(72):
            p,q = point(turn+i/3,221)
            u,v = point(turn+i/3+.09,208)
            cylinder((p,720-q,20),(u,720-v,34),3,(21,26,31,255),n=5)
            if (j.tyre or j.required)[2]==WINTER:
                h,k = point(turn+i/3-.016,203)
                cylinder((u,720-v,35),(h,720-k,36),1.6,(24,26,29,255),n=4)
        for i in range(36):
            a,b = point(turn+i*2/3,103)
            cylinder((a,720-b,32),(a,720-b,36),3,INK,n=6)
        a,b = point(turn+3.5,141)
        cylinder((a,720-b,36),(a,720-b,72),8,INK)
        cylinder((a,720-b,72),(a,720-b,82),6,GOLD)
        for i in range(10):
            a,b = point(turn+i*2.4,136)
            cylinder((x,y,44),(a,720-b,44),23,BLUE,14)
            cylinder((x,y+5,57),(a,725-b,57),21,RIM,13)
        disc(61,81,STEEL)
        disc(49,87,BLUE)
        disc(38,93,RIM)
        for i in range(5):
            a,b = point(turn+i*4.8,87)
            cylinder((a,720-b,77),(a,720-b,86),21,RUBBER)
            if (self.stage==1 and self.bolts[i]<1) or (self.stage==6 and self.bolts[i]>0):
                cylinder((a,720-b,86),(a,720-b,101),16,STEEL,n=6)
                cylinder((a,720-b,101),(a,720-b,105),11,MILK,n=6)
        for i in j.patches:
            a,b = point(turn+i,210)
            cylinder((a,720-b,35),(a,720-b,39),16,(80,84,86,255),n=8)
        if self.stage==5:
            for i in j.clips[self.face]:
                a,b = point(turn+i,149)
                cube(a,720-b,82,24,24,14,GOLD)
        if self.stage==2:
            self.hands.hold(-1,(284,339,57),size=840,curl=.68,twist=.5)
        if self.stage in (1,6) and self.active is not None:
            a,b = point(self.active*4.8,87)
            w = self.last or 1
            u,v = a+117*w.real/abs(w),b+117*w.imag/abs(w)
            cylinder((a,720-b,105),(a,720-b,155),20,STEEL,n=6)
            cylinder((a,720-b,155),(u,720-v,155),9,MILK)
            cylinder((u,720-v,155),((u+a)/2,720-(v+b)/2,155),14,RED)
            self.hands.hold(1,(u,720-v,161),size=505,curl=.9,axis=(u-a,b-v,0))
        if self.stage==4:
            cylinder((612,247,60),(441,190,121),7,RUBBER)
            cylinder((391,190,118),(505,190,118),13,STEEL)
            self.hands.hold(1,(476,184,144),size=530,curl=.5+.4*abs(self.air),axis=(1,0,0))

    def road(self):
        cube(640,360,-390,1300,740,5,(94,139,112,255))
        cube(480,360,-379,663,740,6,(67,79,85,255))
        for x in (149,810):
            cube(x,360,-368,18,740,6,MILK)
            for i in range(8):
                y = (111*i-353*self.driven)%857-60
                cube(x,y,-355,19,51,4,RED)
                cube((x-480)*.62+480,y,-352,9,65,5,MILK)
                ball(x+(52 if x>400 else -52),y,-292,34,(62,97,77,255))
                ball(x+(49 if x>400 else -55),y+9,-270,26,(119,165,91,255))
        x = 480+151*max(-1.82,min(1.82,self.lane))
        cube(x,245,-160,108,222,10,RUBBER)
        # Rotate the assembled car into plan view, front towards the top.
        rl.rl_push_matrix()
        rl.rl_translatef(x,250,0)
        rl.rl_rotatef(90,0,0,1)
        rl.rl_rotatef(90,1,0,0)
        self.vehicle(0,0,.32,0)
        rl.rl_pop_matrix()

    def paint(self,ui):
        s,j = self.stage,self.job
        self.status = f"{s+1} / 9     {STEPS[s]}     •     {cars.NAMES[self.kind]}"
        with self.world():
            if s==7:
                self.road()
            else:
                self.garage()
        box(869,133,374,485,DARK)
        def row(label,y,color=MILK,size=21):
            text(label,895,y,size,color,True,324)
        def button(label,y,next_step,ok=True):
            if ui.button(893,y,326,47,label,enabled=ok and self.delay<=0):
                self.change(next_step)
        row("СЕРВИС   /   242",154,GOLD,27)
        row(f"Налог    {j.width}   R{j.diameter}    {j.season}",200,ICE)
        row(f"Клуч  {j.socket} mm       Цел  {j.goal:.1f} bar",237,STEEL,17)
        if s==0:
            row("Крени ја колата",313)
            row(f"{self.lift:.0%}",357,GOLD,42)
            history = self.data.get("tyre_slips",[])
            if history:
                last = history[-1]
                row("Последен сервис",494,ICE,17)
                row(f"{cars.NAMES[last['vehicle']]}    {last['pressure']:.2f} bar",530,STEEL,18)
            ring(735,508+95*self.pump,36,6,GOLD)
            hint(726,437,"Држи и влечи надолу")
            self.tip = "Лев клик на рачката • Влечи надолу, врати ја нагоре и повтори додека тркалото не се крене."
        elif s in (1,6):
            tyre = j.tyre or j.required
            text(f"{tyre[1]}   R{tyre[0]}   {tyre[2]}",CX,163,17,STEEL,True,166,True)
            row(f"На клучот     {self.socket} mm",303,GOLD,28)
            row("Тркалце   Промени клуч",354)
            row("Одврти налево" if s==1 else "Стегни надесно, вкрстено",420,ICE)
            for i,val in enumerate(self.bolts):
                x,y = point(i*4.8,87)
                ring(x,y,30,3,STEEL)
                ring(x,y,30,6,LIME,val)
            k = next((k for k in ORDER if self.bolts[k]<1),None)
            if k is None:
                hint(CX,CY-19,"Кликни за да го извадиш",GOLD,248)
            elif self.guide:
                x,y = point(k*4.8,87)
                ring(x,y,34+3*math.sin(5*self.time),3,GOLD)
                hint(CX,573,f"{j.socket} mm   •   "+("Налево" if s==1 else "Надесно"))
            self.tip = "Избери клуч со тркалцето • Држи на завртката и со глувчето опиши круг околу неа."
        elif s==2:
            box(173,415,614,191,(68,173,196,135))
            for i in range(80):
                x = 181+i*7.4
                y = 415+2*math.sin(3*self.time+i*.41)
                line(x,y,x+8,y,2,ICE)
            for i in range(54):
                x,y = 190+(i*91+self.time*14)%564,432+(i*79)%155
                line(x,y,x+8+5*math.sin(i+3*self.time),y,1,(194,232,242,104))
            for k in j.holes-j.patches:
                if self.submerged(k):
                    x,y = point(k+self.angle,210)
                    for n in range(10):
                        f = (self.time*1.35+n*.1)%1.
                        ring(x+5*math.sin(14*f),y-(y-415)*f,4+4*f,1.8,MILK)
                    if self.guide:
                        ring(x,y,21,2,GOLD)
            row("Потопи го секој дел",305)
            row(f"Закрпени   {len(j.patches)} / 2",365,GOLD,29)
            button("Провери го газиштето",532,3,j.patches==j.holes)
            self.tip = "A / D или тркалце   Заврти ја гумата • Кликни на местото од каде што излегуваат меурчињата."
        elif s==3:
            row("Избери гума",275)
            for i,(dia,w,t) in enumerate(j.stock):
                if ui.button(893,320+63*i,326,51,f"{w}    R{dia}     {t}",BLUE) and self.delay<=0:
                    if dia!=j.diameter:
                        self.say("Не легнува на бандажот. Провери го бројот до R.")
                        j.strikes += 1
                    else:
                        j.tyre = j.stock[i]
                        self.change(4)
            hint(CX,177,f"{j.width}    R{j.diameter}    •    {j.season}")
            for i in range(9):
                x = 340+i*32
                for sign in (-1,1):
                    line(x,530,x+sign*13,511,6,STEEL)
                    if j.season==WINTER:
                        line(x,540,x+sign*13,521,3,MILK)
            self.tip = "Спореди ги ширината, пречникот и сезоната со налогот • Погрешен избор ќе се почувствува во возење."
        elif s==4:
            dot(CX,CY,118,DARK)
            for n in range(36):
                x,y = point(9+n*.51,103)
                dot(x,y,4 if n%5==0 else 2,LIME if abs(n/10-j.goal)<.12 else STEEL)
            line(CX,CY,*point(9+j.pressure*5.1,91),6,GOLD)
            hint(CX,CY+30,f"{j.pressure:.2f} bar",w=130)
            ring(441,530,48,4,GOLD)
            row("Држи на вентилот",321)
            row("Лев   Пумпај",373,ICE)
            row("Десен   Испушти",411,ICE)
            button("На балансирање",532,5)
            self.tip = "Дотерај ја стрелката до зелената ознака • Со кратки притискања можеш да бидеш попрецизен."
        elif s==5:
            for i,name in enumerate(FACES):
                g = "—" if j.measurement is None or self.spin else f"{abs(j.measurement[i]):.0f} g"
                if ui.button(893+i*166,280,158,48,name+"   "+g,RED if i==self.face else BLUE):
                    self.face = i
            row(f"Тег   {self.grams} g",345,GOLD,27)
            row("Цел   под 5 g од двете страни",396,STEEL,18)
            if ui.button(893,449,326,49,"Врти   Space",BLUE,not self.spin):
                self.spin = 1.65
            button("Монтирај",532,6,j.measurement is not None and not self.spin)
            if not self.spin:
                for i in range(24):
                    x,y = point(i+self.angle,149)
                    dot(x,y,6,ICE if near(ui,x,y,23) else BLUE)
                    if i in j.clips[self.face]:
                        text(str(j.clips[self.face][i]),x,y-9,15,INK,True,26,True)
                if j.measurement:
                    z = j.measurement[self.face]
                    if abs(z)>4:
                        k = self.angle+cmath.phase(z)*12/math.pi
                        ring(*point(k,149),18,6,RED)
                        if self.guide:
                            ring(*point(k+12,149),20,4,GOLD)
                            hint(CX,575,"Тег спроти црвеното",w=248)
                    else:
                        hint(CX,CY-15,"Мирно!",LIME,120)
            self.tip = "A / D   Ротирај    •    Tab   Страна    •    Тркалце   Грамажа    •    Лев / десен   Стави / извади    •    Space   Измери"
        elif s==7:
            row(f"Проба    {min(7,self.driven):.1f} / 7 s",275)
            if self.road_result:
                for i,label in enumerate(self.road_result):
                    row(label,318+27*i,GOLD,16)
                for i,(label,step) in enumerate((("Гуми",3),("Воздух",4),("Баланс",5),("Пак",7))):
                    if ui.button(890+i%2*167,463+i//2*59,159,48,label,BLUE):
                        self.change(step)
            else:
                row("A  /  D    Управувај",359,ICE)
                row("Лента!" if abs(self.lane)>.8 else "Во лента",427,GOLD)
            self.tip = "Држи ја колата меѓу белите линии • Ако тресе или влече, врати се во сервисот."
        else:
            row("Готово!",293,LIME,29)
            row(self.record,353)
            row("Остаток   "+"  /  ".join(f"{abs(j.residual(i)):.1f} g" for i in range(2)),401,ICE)
            row("Чисто од прва!" if not j.strikes else f"Поправки   {j.strikes}",450,GOLD)
            if not self.sim and ui.button(893,532,326,47,"Нов налог"):
                self.seed += 1
                self.restart()
            self.tip = "P   Слика за спомен      •      Esc   Назад"
