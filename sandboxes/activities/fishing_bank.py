"""Live city seat, a fixed cast in world space, and the people who walk past it."""
import math
import pyray as rl
import vehicles

from sandboxes.runtime.sites import water_view
from .workbench import V, UP, cylinder, cube, ball, STEEL, INK, MILK, GOLD, hint


class Seat:
    def __init__(self,sim):
        p = sim.walker
        self.x,self.z = p.x,p.y
        self.w = sim.w
        self.floor = p.az if p.az is not None else self.w.ground_y(p.x,p.y)
        self.heading,self.bridge = water_view(self.w,p)
        self.standing = self.bridge
        self.sit = self.yaw = self.tilt = 0.
        self.cast = None
        self.looking = False

    def update(self,dt,aiming):
        if not self.looking:
            self.bearing = self.yaw,self.tilt
        self.looking = rl.is_mouse_button_down(2)
        if self.looking:
            delta = rl.get_mouse_delta()
            self.yaw = max(-1.48,min(1.48,self.yaw+delta.x*.004))
            self.tilt = max(-.47,min(1.12,self.tilt+delta.y*.004))
        if rl.is_mouse_button_released(2) and not aiming:
            self.yaw,self.tilt = self.bearing
        if aiming:
            self.yaw = max(-1.48,min(1.48,self.yaw+dt*(rl.is_key_down(rl.KEY_D)-rl.is_key_down(rl.KEY_A))))
            if not self.bridge and rl.is_key_pressed(rl.KEY_C):
                self.standing = not self.standing
        self.sit += ((0. if self.standing else 1.)-self.sit)*(1.-math.exp(-dt*5.))

    def camera(self,view):
        h = self.heading+self.yaw
        pitch = self.tilt+(.38 if self.bridge else .17)
        eye = self.floor+1.63-.52*self.sit
        a,b = math.cos(h),math.sin(h)
        pos = V(self.x+.12*a,eye,self.z+.12*b)
        self.cam = rl.Camera3D(pos,V(pos.x+a,eye-math.tan(pitch),pos.z+b),UP,59.,rl.CAMERA_PERSPECTIVE)
        r = 1.35*view
        return self.cam,(self.x-r,self.z-r,self.x+r,self.z+r)

    def target(self,ui,power):
        """Hold the selected bearing through flight, drift and free look."""
        bearing = self.heading+self.yaw+math.atan((ui.x-640)*math.tan(math.radians(29.5))/360)
        distance = 7+power*(33 if self.standing else 24)
        x,z = self.x+distance*math.cos(bearing),self.z+distance*math.sin(bearing)
        ok = self.w.wet(x,z,-1e6) and (not self.w.dgrid or self.w.deck_h(x,z) is None)
        return x,z,distance,ok

    def project(self,ui,x,z):
        pt = rl.get_world_to_screen(V(x,self.w.th(x,z)+.08,z),self.cam)
        return (pt.x-ui.camera.offset.x)/ui.scale,(pt.y-ui.camera.offset.y)/ui.scale

    def float_xy(self,game):
        x,z,d,_ = self.cast
        r = game.fish.length/d if game.state=="fight" else 1.
        # The float approaches the visible water edge, including below a parapet.
        k = .74*max(0.,1.-r)
        dx,dz = (x-self.x)/d,(z-self.z)/d
        drift = game.side*.014
        u,v = x-k*d*dx-dz*drift,z-k*d*dz+dx*drift
        if not self.w.wet(u,v,-1e6) or (self.w.dgrid and self.w.deck_h(u,v) is not None):
            u,v = x,z
        a,b = self.project(game.ui,u,v)
        return a,b+2*math.sin(5*game.time)+(game.dip if game.state=="wait" else 0)

    def draw(self,dark):
        # Chair feet, rivets, checked canvas seat, two trouser legs and the bait pail.
        def cloth(rgb):
            return (*[round(v*(1-.63*dark)) for v in rgb],255)
        rl.begin_mode_3d(self.cam)
        rl.rl_push_matrix()
        rl.rl_translatef(self.x,self.floor,self.z)
        rl.rl_rotatef(-90-math.degrees(self.heading),0,1,0)
        if not self.bridge:
            w = .10+.15*self.sit
            for sign in (-1,1):
                for i in (-1,1):
                    cylinder((sign*w,.018,i*.20),(sign*w,.435,-i*.20),.014,STEEL)
                ball(sign*w,.224,0,.022,INK)
                cylinder((sign*w,.43,-.23),(sign*w,.43,.23),.017,INK)
            cube(0,.433,0,w*2,.021,.41,cloth((174,62,38)))
            for i in range(-4,5):
                cube(w*i*.21,.445,0,.009,.002,.398,cloth((238,194,139)))
            cylinder((.55,0,-.32),(.55,.29,-.32),.127,cloth((136,149,140)),.163)
            cylinder((.55,.29,-.32),(.55,.307,-.32),.168,STEEL)
            cylinder((.55,.308,-.32),(.55,.309,-.32),.154,INK)
            for i in range(13):
                ball(.55+.085*math.cos(i*2.4),.30,-.32+.09*math.sin(i*1.6),.017,GOLD)
        for side in (-1,1):
            x = side*.161
            knee = -.10-.39*self.sit
            cloth_c = cloth((47,63,80))
            cylinder((x,.91-.41*self.sit,.02),(x,.48,knee),.098,cloth_c,.083)
            ball(x,.48,knee,.085,cloth_c)
            cylinder((x,.47,knee),(x,.102,knee-.033),.08,cloth_c,.062)
            cube(x,.078,knee-.09,.13,.119,.256,cloth((94,64,43)))
            cube(x,.023,knee-.09,.135,.03,.267,cloth((204,199,168)))
        rl.rl_pop_matrix()
        rl.end_mode_3d()

COMMENTS = {
    "aim": ("Ајде мајсторе, на суво само муабет се фаќа.",
            "Со таа трска можеш телевизија да фатиш!",
            "Си донесе столче? Добро, за чекање си спремен.",
            "Да ти пуштам една од аквариум дома?",
            "Ќе фрлаш или разгледуваш стан од другата страна?"),
    "wait": ("Синко, ти риба фаќаш или ги храниш?",
             "Само полека. Рибата е уште на Бит-пазар.",
             "Да не чекаш петка? Постои постојка погоре.",
             "Не ја гледај толку пловката, срам ѝ е.",
             "Вчера клукаше. Денес изгледа имаат состанок.",
             "Кај тебе и комарците се откажаа."),
    "lost": ("Не ти избега. Те пушти тебе.",
             "Убава беше, штета што само ти ја виде.",
             "За малку! Уште рибата фалеше.",
             "Таа веќе праќа разгледница од Велес.",
             "Поголема беше додека беше во вода, а?"),
    "caught": ("Да ти дадам лупа за сликањето?",
               "Од тоа дома сите ќе вечераат. Ако сте двајца и едниот пости.",
               "Тури ѝ име, може пак ќе се сретнете.",
               "Ај сликај ја пред да стане поголема во муабетот."),
    "release": ("Аха, ја пушти да доведе некоја поголема?",
                "И јас да бев риба, кај тебе ќе доаѓав.",
                "Кажи дека ти се лизна, меѓу нас ќе остане."),
    "boast": ("До мостот рече? Мостот да не се смалил?",
              "Кај е таа од три кила што ја збореше?",
              "Дома ќе кажеш пет, така?"),
    "bridge": ("Понесе ли лифт за да ја качиш?",
               "Од мостов досега само поглед сум фатил."),
}


class Bystanders:
    def __init__(self):
        self.next = 4.
        self.until = self.quiet_until = 0.
        self.brag = False
        self.last = {}

    def update(self,g):
        t = g.time
        if t<self.until:
            if rl.is_key_pressed(rl.KEY_E):
                self.brag = True
                self.until = 0
                self.quiet_until = t+7
                # A shouted comeback disturbs this cast. Ignoring the jab preserves the bite.
                if g.state=="wait" and g.t<g.wait:
                    g.wait += 3.
                g.say("Минатата имаше три кила, жими сѐ!   •   Се разбегаа…")
            return
        if t<self.next or g.speech>0 or g.state in ("load","flight","fight","net"):
            return
        self.next = t+1.
        p = g.sim.walker
        candidates = [q for q in g.sim.peds.list if q.mode=="walk" and not q.remote
                      and q.arch in vehicles.WALKERS and vehicles.PED_IDS[q.arch] not in vehicles.CHILDREN
                      and (p.x-q.x)**2+(p.y-q.y)**2<8**2
                      and abs((q.gz if q.gz is not None else g.sim.w.ground_y(q.x,q.y))-g.seat.floor)<1.9]
        if not candidates:
            return
        who = min(candidates,key=lambda q:(q.x-p.x)**2+(q.y-p.y)**2)
        event = g.state
        if event=="album":
            event = "release" if g.released else "caught"
        if event=="aim" and g.seat.bridge:
            event = "bridge"
        if self.brag:
            event = "boast"
            self.brag = False
        lines = COMMENTS[event]
        self.last[event] = g.rng.choice([s for s in lines if s!=self.last.get(event)])
        self.until,self.next = t+4.3,t+g.rng.uniform(21.,34.)
        g.say(vehicles.PED_NAMES[who.arch]+"  •  "+self.last[event],4.3)

    def draw(self,t):
        if t<self.until:
            hint(640,123,"E   Пофали се   •   ќе ги исплашиш рибите",GOLD,434)
