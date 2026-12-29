"""20 • Риболов. Current, drift, bite, line load and landing share the same clock."""
from collections import deque
import math
import random
from pathlib import Path

import numpy as np

import pyray as rl
import gl3d
from .workbench import Activity, V, UP, DARK, BLUE, STEEL, GOLD, MILK, ICE, RED, LIME, INK
from .workbench import box, text, near, hint, line, dot, ring, cylinder, cube, ball

from . import baits

BAIT = baits.NAMES
FISH = ("Клен","Мрена","Крап","Карас")
WATER = ("Вардар • кеј","Езеро • залив","Вардар • по дожд")
SCALES = ((134,167,134),(162,157,120),(186,137,64),(159,175,170))
TIPS = ("На Вардар и ќесата знае да повлече. Чекај да тргне настрана.",
        "Мене ми клука само телефонот. Стави го твојот на тивко.",
        "За крап пробај пченка. За мене, ако има, бурек.",
        "Гледај ја пловката, автобусот пак ќе помине.",
        "Кленот ти е како комшија. Ѕирка, па се враќа.",
        "Со години седам тука. Конечно некој што знае да молчи.",
        "Кога пее конецот, пушти малку. Не му парирај.",
        "Кај мирната вода, до брзата. Таму им е мензата.",
        "Не ми кажувај колкава беше. Покажи со рацете.",
        "Дедо ми тука фати крап. Секој пат кога кажуваше, растеше.",
        "Под мостот има и риба и муабет. За второто сум јас задолжен.",
        "Ако фатиш патика, мојата е лева.")
LAND = ("Таква нема ни на Зелено пазарче!", "Убавица! Сега имаш и доказ.",
        "Сликај ја брзо, пред да ја зголемиме во муабетот.")
REEL = (917,548)


class Line:
    def __init__(self,rng,bait,still,hour,rain,distance):
        evening = hour<9 or hour>=17
        weights = baits.PROFILES[bait][0]
        bonus = (4*evening+3*(not still),6*rain+3*(not still),5*still+4*evening,6*still)
        self.species = rng.choices(range(4),weights=[a+b for a,b in zip(weights,bonus)])[0]
        self.mass = round(rng.uniform(.28,(1.9,2.7,5.5,1.4)[self.species])*(.72+distance/95),2)
        self.length = self.start = distance
        self.tension = .35
        self.slack = self.time = self.pull = 0.
        self.history = deque(maxlen=150)
        self.phase = rng.random()*6
        self.period = rng.uniform(3.2,4.6)
        self.turn = 0.
        self.peak = 0.

    def advance(self,dt,wind,give):
        self.time += dt
        self.pull = max(0.,math.sin(math.tau*self.time/self.period+self.phase))**3
        self.turn += wind
        effort = .32+.025*self.mass+.55*self.pull
        self.tension += dt*((effort-self.tension)*1.7-.58*give)+wind*.102
        self.tension = max(0.,self.tension)
        self.peak = max(self.peak,self.tension)
        self.history.append(self.tension)
        self.slack = self.slack+dt if self.tension<.14 else 0.
        self.length = min(self.start+12,self.length+dt*(self.pull*.85+give*1.35)-wind*(1.55-.09*self.mass))
        if self.tension>=1:
            return "Пукна конецот"
        if self.slack>1.55:
            return "Лабав конец"
        if self.length<1.6:
            return "net"


class Scene(Activity):
    title = "РИБОЛОВ"
    loops = ("river","birds","reel","drag")
    cues = ("cast","plop","fish","drops")

    def __init__(self,sim,data,site,seed):
        super().__init__(sim,data,site,seed)
        from .fishing_bank import Seat,Bystanders
        self.seat = Seat(sim) if sim else None
        self.crowd = Bystanders() if sim else None
        if not sim:
            self.fisher = self.model(gl3d.ped_visual(0,1,12,0,1)[0],True)
        self.bait = self.place = self.casts = 0
        self.mascot = baits.Mascot(seed)
        self.glaze = rl.load_shader_from_memory(rl.ffi.NULL,Path(__file__).with_name("scales.fs").read_text())
        self.landed = self.skin = None
        self.weather()
        self.reset()
        self.say("Преку оградата, мајсторе!" if self.seat and self.seat.bridge else "Ај седни, има место и за твоите приказни.")

    def scenery_enabled(self):
        return self.seat is None

    def close(self):
        super().close()
        rl.unload_shader(self.glaze)
        if self.mascot.shader is not None:
            rl.unload_shader(self.mascot.shader)

    def weather(self):
        if self.sim:
            self.place_name,self.still,self.hour,self.rain = self.site
        else:
            self.place_name = WATER[self.place]
            self.still = self.place==1
            self.hour = (6.4,18.3,14.)[self.place]
            self.rain = .7 if self.place==2 else 0.

    def reset(self):
        self.done = False
        self.last = None
        self.load = self.dip = self.side = self.wind = 0.
        self.x,self.y = 635,348
        self.fish = None
        self.change("aim")
        self.idle_at = self.time+10
        self.mascot.speak(self,baits.PICK)

    def change(self,state):
        self.state = state
        self.t = 0.
        self.delay = .18

    def float_xy(self):
        if self.seat and self.state in ("flight","wait","fight"):
            return self.seat.float_xy(self)
        return self.x+self.side,self.y+self.dip+2*math.sin(5*self.time)

    def loss(self,msg):
        self.reason = msg
        self.mascot.speak(self,baits.ESCAPE)
        self.play("drops")
        self.change("lost")
        self.say({"Пукна конецот":"Пееше, па пукна. Десен клик кога ќе затегне.",
                  "Лабав конец":"Ти си на кеј, рибата веќе во Велес. Врти порано.",
                  "Прерано":"Тоа беше струјата. Почекај да тргне настрана.",
                  "Однесена мамка":"Пократок замав или поцврста мамка. Пробај со пченка.",
                  "Доцна":"Ти ја зеде мамката. Крени на првото влечење."}[msg])

    def log(self,released):
        if self.done:
            return
        f = self.fish
        self.released = released
        self.record = f"{FISH[f.species]}    {f.mass:.2f} kg    •    {self.place_name}"
        entry = dict(fish=FISH[f.species],kg=f.mass,bait=BAIT[self.bait],spot=self.place_name,
                     hour=round(self.hour,2),rain=round(self.rain,2),released=released,peak=round(f.peak,2))
        best = self.data.get("fishing_best",{})
        self.best = f.mass>best.get("kg",0)
        if self.best:
            self.data["fishing_best"] = entry
        self.data["fishing_log"] = (self.data.get("fishing_log",[])+[entry])[-25:]
        self.done = True
        self.change("album")
        self.say("Следниот пат донеси ја и фамилијата!" if released else "Е, сега ќе ти веруваат дома.")

    def tick(self,ui,dt):
        self.t += dt
        s = self.state
        if self.crowd:
            self.crowd.update(self)
        click = ui.click and self.delay<=0 and not (self.seat and self.seat.looking)
        right = rl.is_mouse_button_down(1)
        self.wind = 0.
        if s=="aim":
            if self.time>=self.idle_at and self.speech<=0:
                self.mascot.speak(self,baits.IDLE)
                self.idle_at = self.time+42
            if 218<ui.x<1050 and 244<ui.y<480:
                self.x = ui.x
                if click:
                    self.change("load")
        elif s=="load":
            self.load = .5-.5*math.cos(self.t*3.1)
            self.x = max(235,min(1045,ui.x))
            if not ui.down:
                self.distance = 6+31*self.load
                self.y = 485-self.load*197
                if self.seat:
                    cast = self.seat.target(ui,self.load)
                    if not cast[3]:
                        self.say("Таму нема отворена вода. Пробај пократко или сврти се.")
                        self.change("aim")
                        return
                    self.seat.cast = cast
                    self.distance = cast[2]
                self.play("cast")
                self.change("flight")
        elif s=="flight" and self.t>=.78:
            self.casts += 1
            self.spray(*self.float_xy(),26,ICE)
            self.play("plop")
            self.change("wait")
            self.mascot.speak(self,baits.DUNK)
            self.wait = self.rng.uniform(6,12)+(2.4 if self.load<.28 else 0)
            if self.seat:
                # The chair steadies short casts, but standing carries further.
                self.wait += (1.3 if self.seat.standing else -.7)+max(0,self.crowd.quiet_until-self.time)
                if self.seat.bridge:
                    self.wait += .6
            self.wait,self.life,self.window = baits.timing(self.bait,self.wait,self.distance,self.still,self.rain)
            self.sign = self.rng.choice((-1,1))
            self.fish = Line(self.rng,self.bait,self.still,self.hour,self.rain,self.distance)
            if not self.sim and self.casts%2 and self.speech<=0:
                self.say(self.rng.choice(TIPS),3.)
        elif s=="wait":
            d = self.t-self.wait
            if self.life<self.wait and self.t>=self.life:
                self.loss("Однесена мамка")
                return
            if d>=0 and self.mascot.event!=baits.NIBBLE:
                self.mascot.speak(self,baits.NIBBLE)
            self.dip = 14*math.exp(-((self.t-2.7)*5)**2)+10*math.exp(-((self.t-4.8)*4)**2)+max(0,min(25,36*d))
            self.side = self.t*(1.3 if self.still else 4)+self.sign*max(0,d)*48
            if d>self.window:
                self.loss("Доцна")
            elif click:
                if d<.14:
                    self.loss("Прерано")
                else:
                    self.play("fish")
                    self.change("fight")
            elif rl.is_mouse_button_pressed(1):
                self.reset()
        elif s=="fight":
            f = self.fish
            p = complex(ui.x-REEL[0],ui.y-REEL[1])
            if click and abs(p)<96:
                self.last = p
            if not ui.down:
                self.last = None
            self.wind = min(3,abs(rl.get_mouse_wheel_move()))
            if self.last is not None and abs(p)>16:
                if abs(self.last)>16:
                    w = p/self.last
                    self.wind += max(0.,math.atan2(w.imag,w.real))*.84
                self.last = p
            old = f.pull
            outcome = f.advance(dt,self.wind,right)
            if f.pull>.8>=old:
                self.play("fish",.23)
                self.spray(*self.float_xy(),15,ICE)
            self.side = self.sign*(32+60*math.sin(1.7*self.t))*(1+f.pull)
            self.dip = min(195,120*(1-f.length/f.start))+7*math.sin(5*self.t)
            if outcome=="net":
                self.change("net")
                self.play("plop")
            elif outcome:
                self.loss(outcome)
        elif s=="net":
            self.side = 0.
            self.x,self.y,self.dip = 589+88*math.sin(2*self.t),451,6*math.cos(3*self.t)
            if click and near(ui,self.x,self.y,84):
                self.change("caught")
                self.mascot.speak(self,baits.WIN)
                self.play("drops")
                self.say(self.rng.choice(LAND))
        f = self.fish
        self.mix(river=.19 if self.still else .37,birds=.15 if self.hour<19 else .04,
                 reel=.49 if self.wind else 0.,drag=max(0,f.tension-.59)*1.8 if s=="fight" else 0.)

    def bank(self):
        wet = self.rain>.18
        for i in range(5):
            x = (78*i+self.time*55)%1440-85
            y = 597+9*math.sin(3+i)+14*math.cos(.02*x)
            for sign in (-1,1):
                cylinder((x,y,-230),(x+8*sign,y+4*math.cos(self.time*6+i),-230),1.3,INK,.3,n=4)
        if wet:
            for i in range(95):
                x,y = 1280*(i*.319%1),720*((i*.187-self.time*1.1)%1)
                cylinder((x,y,-220),(x+3,y+15,-220),.8,ICE,n=4)
        for i in range(10):
            end = 281-i*12
            cube(end*.5,57+i*29,-167,end,27,6,(104+6*(i%3),79,58,255))
            cube(end*.5,44+i*29,-160,end,3,7,INK)
            for x in (18,end-16):
                cylinder((x,57+i*29,-152),(x,57+i*29,-146),3,STEEL,n=8)
        for x in (31,146):
            cylinder((x,45,-118),(x,352,-118),13,(91,65,41,255))
            for y in range(310,338,4):
                cylinder((x,y,-118),(x,y+3,-118),16,(168,141,96,255))
        cube(126,268,-120,71,42,38,RED)
        cube(126,291,-120,80,11,44,MILK)
        rl.draw_model_ex(self.fisher,V(111,295,-93),UP,12+9*math.sin(self.time*.72),V(85,85,85),rl.WHITE)
        cylinder((136,372,-65),(302,448+6*math.sin(self.time),-65),4,INK,1)
        cylinder((302,448+6*math.sin(self.time),-65),(335,358,-65),.9,MILK)
        cube(335,354,-42,5,14,4,RED)
        for i in range(28):
            x = 1190+99*math.cos(i*44)
            cylinder((x,0,-94),(x+15*math.sin(i+self.time),92+81*math.sin(i*13),-94),5,
                     (92+5*(i%5),118,69,255),1)
        for i in range(6):
            cube(680,13+17*i,-31,1010,15,4,(133+5*(i%3),92,64,255))

    def body(self):
        # Elliptical sections, a narrow caudal peduncle and a deeper carp belly.
        u,v = np.meshgrid(np.linspace(-1,1,86),np.linspace(0,math.tau,45),indexing="ij")
        f = self.fish
        r = (12+76*(1-u*u)**.76)*(.85+.27*(u+.3))*(1+.15*(f.species==2))
        r *= 1-.27*np.exp(-((u+.78)*6)**2)
        p = np.stack((279*u,r*np.cos(v)+47*u,.71*r*np.sin(v)),axis=-1)
        uv = np.stack((u,v),axis=-1)
        def triangles(a):
            grid = np.stack([a[:-1,:-1],a[1:,:-1],a[1:,1:],a[:-1,1:]],axis=2)
            return grid[:,:,[0,2,1,0,3,2]].reshape(-1,a.shape[-1])
        pos = triangles(p)
        return self.model((pos,triangles(uv),np.tile((*SCALES[f.species],255),(len(pos),1))))

    def catch(self):
        f = self.fish
        size = min(1.16,.83+f.mass*.09)
        if self.landed is not f:
            if self.skin:
                self.models.remove(self.skin)
                gl3d.free_model(self.skin)
            self.landed = f
            self.skin = self.body()
            self.skin.materials[0].shader = self.glaze
        beat = math.sin(5*self.time)
        x,y = 610,334+4*beat
        def fin(a,b,c,z):
            def pos(p):
                return V(x+p[0]*size,y+p[1]*size,z)
            for i in range(24):
                t = i/24
                def edge(v):
                    return pos((b[0]+(c[0]-b[0])*v,b[1]+(c[1]-b[1])*v))
                color = (125+13*(i%3),86+9*(i%3),42,255) if f.species!=3 else (129,134,118,255)
                rl.draw_triangle_3d(pos(a),edge(t),edge(t+1/24),color)
                rl.draw_triangle_3d(pos(a),edge(t+1/24),edge(t),color)
        for side in (-1,1):
            fin((-252,-44),(-381,-61+side*79+beat*23),(-341,-60+beat*19),80)
        fin((30,65),(-75,130),(-138,44),67)
        fin((-142,-55),(-210,-124),(-98,-62),67)
        fin((0,-57),(-58,-126),(40,-63),69)
        rl.draw_model(self.skin,(x,y,90),size,rl.WHITE)
        fin((134,9),(28,-36+beat*4),(67,-50),171)
        eye = x+218*size
        for z,r,c in ((141,16,INK),(152,13,GOLD),(161,9,INK),(171,3,MILK)):
            ball(eye,y+54*size,z,r*size,c)
        cylinder((eye+24*size,y+29*size,133),(eye+61*size,y+41*size,110),2,INK)
        for sign in (-1,1):
            self.hands.hold(sign,(604+sign*146*size,y-72*size+sign*21,139),curl=.69,size=820,axis=(sign,-.10*sign,1.3),jar=True)
        self.hands.draw()

    def rod(self):
        s,t = self.state,self.time
        x,y = self.float_xy()
        lift = self.load if s=="load" else max(0.,1-self.t*3) if s=="flight" else 0
        bend = self.fish.tension if s=="fight" else 0.
        u,v = 752+.14*(x-675)+231*lift,460+142*lift-155*bend+4*math.sin(3*t)
        if s=="flight":
            k = min(1.,self.t/.78)
            x,y = u+(x-u)*k,720-v+(y-720+v)*k-128*math.sin(k*math.pi)
        a = (863,68,131)
        for i in range(1,21):
            p = i/20
            b = (863+(u-863)*p,68+(v-68)*p+math.sin(p*math.pi)*bend*96,131-100*p)
            cylinder(a,b,13-10*p,GOLD if i%5==1 else INK,12.5-10*p)
            a = b
        if s not in ("lost","aim","load"):
            cylinder(a,(x,720-y,21),1.25,GOLD if bend>.75 else MILK)
            if s=="net":
                ball(x,720-y,22,32,(*SCALES[self.fish.species],255))
                ball(x+12,726-y,54,6,INK)
            else:
                cylinder((x,704-y,36),(x,754-y,36),3,MILK)
                ball(x,727-y,36,9,RED)
                ball(x,753-y,36,5,GOLD)
                if self.dip>4 and s=="wait":
                    cylinder((x-11,727-y,59),(x+11,727-y,59),2,ICE)
        u,v = REEL[0],720-REEL[1]
        cylinder((842,158,138),(u,v,149),9,STEEL)
        cylinder((u,v,147),(u,v,200),36,INK)
        for i in range(7):
            cylinder((u,v,200+i*2),(u,v,202+i*2),35-i*2,GOLD if i%2 else STEEL,n=40)
        cylinder((u,v,215),(u,v,222),17,INK,n=24)
        for i in range(9):
            c = i*math.tau/9
            a,b = u+27*math.cos(c),v+27*math.sin(c)
            cylinder((a,b,211),(a,b,214),4,INK)
        angle = self.fish.turn*1.2 if self.fish else 0.
        x,y = u+60*math.cos(angle),v-60*math.sin(angle)
        cylinder((u,v,223),(x,y,223),7,STEEL)
        cylinder((x,y,223),(x,y,257),12,INK)
        self.hands.hold(-1,(846,138,134),axis=(u-863,392,0),size=655,curl=.8)
        self.hands.hold(1,(x,y,257),axis=(0,0,1),size=610,curl=.84)
        self.hands.draw()

    def paint(self,ui):
        s,f = self.state,self.fish
        with self.world():
            if not self.seat:
                self.bank()
            self.mascot.draw(self)
            if s in ("caught","album"):
                self.catch()
            else:
                self.rod()
        self.status = f"{self.place_name}   •   {int(self.hour):02}:{int(self.hour*60)%60:02}     /     {BAIT[self.bait]}    •    Фрлања   {self.casts}"
        x,y = self.float_xy()
        if self.crowd:
            self.crowd.draw(self.time)
        if not self.crowd or self.time>=self.crowd.until:
            self.mascot.bubble(self)
        if s=="aim":
            top = self.data.get("fishing_best")
            if top:
                hint(1091,193,f"Рекорд   {top['fish']}   {top['kg']:.2f} kg",MILK,290)
            baits.tray(self,ui,FISH)
            if not self.sim and ui.button(945,132,293,46,"Друго место   >"):
                self.place = (self.place+1)%3
                self.weather()
            if self.seat:
                u,v,_,ok = self.seat.target(ui,.5)
                a,b = self.seat.project(ui,u,v)
                ring(a,b,18,3,LIME if ok else GOLD)
                hint(a,b+32,"Држи за замав" if ok else "Смени далечина")
                posture = "На ограда" if self.seat.bridge else ("C   Седни за помирен замав" if self.seat.standing else "C   Стани за подолг замав")
                hint(1085,435,posture,ICE,327)
                self.tip = "A / D   Сврти се    •    Среден клик и влечи за поглед    •    Држи лев клик над водата и пушти."
            else:
                ring(x,348,24,3,MILK)
                ring(x,348,34+5*math.sin(4*self.time),2,ICE)
                hint(x,392,"Држи за замав")
                self.tip = "Избери мамка • Држи лев клик над водата за замав, нишани и пушти за да фрлиш."
        elif s in ("load","flight"):
            if self.seat:
                u,v,d,ok = self.seat.target(ui,self.load) if s=="load" else self.seat.cast
                a,b = self.seat.project(ui,u,v)
                ring(a,b,25,5,DARK)
                ring(a,b,25,5,LIME if ok else GOLD,self.load)
                hint(a,b+34,f"{d:.0f} m" if ok else "Пречка",w=115)
            else:
                ring(self.x,self.y,35,6,DARK)
                ring(self.x,self.y,35,6,GOLD,self.load)
                hint(self.x,self.y+50,f"{6+31*self.load:.0f} m")
            self.tip = "Пушти кога трската ќе почне да се исправа • Со пократок замав фрлаш поблизу."
        elif s=="wait":
            ring(x,y+5,23+(self.t*36)%45,2,(222,251,242,135))
            if self.guide and self.life-self.t<4 and self.t<self.wait:
                hint(x,y+42,"Мамката се распаѓа!",GOLD)
            if self.guide and self.t>=self.wait+.14:
                hint(x,y-105,"Крени!   Лев клик")
            self.tip = "Струјата ја потопува пловката • Кога ќе повлече настрана, лев клик за да закачиш. Десен клик за ново фрлање."
        elif s=="fight":
            danger = f.tension>.77
            color = RED if danger else GOLD if f.tension<.23 else LIME
            ring(x,y,48,10,DARK)
            ring(x,y,48,8,color,f.tension)
            hint(x,y-91,f"{max(f.length,0):.1f} m   •   "+("Попушти!" if danger else "Врти"),MILK,181)
            ring(*REEL,80,3,ICE)
            self.tip = "Врти со тркалцето или влечи кружно надесно околу машинката • Кога ќе запее конецот, попушти со десен клик."
        elif s=="lost":
            box(306,210,666,287,DARK)
            text(self.reason,639,231,32,GOLD,True,580,True)
            if f.history:
                track = list(f.history)
                line(352,293,924,293,2,RED)
                for i,(l,r) in enumerate(zip(track,track[1:])):
                    dx = 568/max(1,len(track)-1)
                    line(354+i*dx,395-102*l,354+(i+1)*dx,395-102*r,4,GOLD if l>.75 else ICE)
                i = int(min(len(track)-1,self.t*len(track)*.36))
                dot(354+i*568/max(1,len(track)-1),395-102*track[i],7,MILK)
                text(f"Најсилно затегнување   {f.peak:.0%}",351,399,16,ICE,True)
            else:
                text("Гледај во која насока оди пловката.",640,330,21,MILK,True,600,True)
            if ui.button(458,436,365,45,"Ново фрлање") and self.delay<=0:
                self.reset()
            self.tip = "Иста вода, друга шанса • Смени ја мамката или далечината."
        elif s=="net":
            ring(x,y,66,5,MILK)
            hint(x,y-113,"Прифати со кепче")
            self.tip = "Донеси го кепчето до рибата и кликни за да ја извадиш."
            ring(ui.x,ui.y,76,6,STEEL)
            line(ui.x+54,ui.y+54,ui.x+267,ui.y+325,12,INK)
        elif s=="caught":
            hint(638,167,f"{FISH[f.species]}   •   {f.mass:.2f} kg",GOLD,294)
            for i,label in enumerate(("Задржи","Врати во вода")):
                if ui.button(385+i*264,563,245,53,label) and self.delay<=0:
                    self.log(bool(i))
            self.tip = "И пуштената риба влегува во дневникот • Одбери за да го запишеш уловот."
        else:
            hint(638,155,self.record,MILK,540)
            result = "Вратена во вода" if self.released else "Задржана"
            hint(638,195,result+("   •   Нов рекорд!" if self.best else ""),GOLD,371)
            if ui.button(448,563,377,53,"Уште едно фрлање"):
                self.reset()
            self.tip = "P   Фотографија од уловот     •     Esc   Назад"
