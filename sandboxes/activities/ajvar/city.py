"""One fixed-season city. Select courtyards beside walkways and animate only nearby stoves."""
import math
import random
from .locations import LOCATIONS, REPAIRS
from . import street

import pyray as rl
import font
from crosswalks import crosses_wall, segment_clear
from sandboxes.runtime.manager import GOLD, INK, MILK

V = rl.Vector3


# Each row alternates the grandmother and aunt. Draw without repeating a line in a phase.
INVITES = (
    (
        "Синко, ај помогни ми со огнов, повеќе чади од автобус на Рекорд!",
        "Еј, комшија, фати го џаков одоздола, рачките се само за украс!",
        "Ај дувни малку, синко, јас веќе ги изгасив и свеќите за догодина!",
        "Ај подај едно дрво, да не го расклопуваме паркетот!",
        "Синко, чкрапни едно кибритче, баба со поглед не пали веќе!",
        "Дојди да ги преброиме пиперкиве, на пазар ми се виде полн џаков!",
    ),
    (
        "Синко, пази ги пиперките да не загорат, јас само да се скарам со комшиката!",
        "Еј, сврти ја таа на средина, ќе ја пријават за оџачар!",
        "Ај преземи ја штипкава, баба веќе ја сврте истата трипати!",
        "Комшија, тргни ја црвената од средина! Да бе, сите се црвени!",
        "Синко, ѕирни одоздола, одозгора и јас сум за на слика!",
        "Ај фати ги пиперкиве, од чадов си ја утнав зградата!",
    ),
    (
        "Синко, фати ја мешалкава, да видам што те научиле во теретана!",
        "Еј, ај отвори ми го зејтинот, со заби ли да го отворам?",
        "Ај мешај две минути, баба да си ја најде половината!",
        "Дојди заврти една осумка, да видиме дали си за оро!",
        "Синко, мешај да не загори, за муабетот јас ќе се снајдам!",
        "Ај преземи, ми се направи бицепс само на деснава рака!",
    ),
    (
        "Синко, придржи ја теглава, да не го мачкаме бетонот!",
        "Ај најди ми капаче што фаќа, од сабајле спарувам како чорапи!",
        "Дојди наполни една тегла, баба ќе гледа да не ја пробаш цела!",
        "Еј, избриши го работ, не праќаме ајвар и однадвор!",
        "Синко, заврти го капачево, дедо пак се прави дека спие!",
        "Ај помогни со тегливе, комшиите веќе фатија ред со леб!",
    ),
    (
        "Синко, ај уште една тура, оваа беше само за проба!",
        "Ај помагај, од три тегли веќе им ветивме по една на пет души!",
        "Синко, земи го ќумбето под свое, јас ќе ја чувам погачата!",
        "Еј, дојди да правиме ајвар, за јадење ве има цела зграда!",
        "Ај со баба една тура, ќе ти пишам на теглата дека е твоја!",
        "Комшија, ај покажи што знаеш, од балкон сите сте мајстори!",
    ),
)


def sites(w):
    result = {}
    if not w.walk_spawn:
        return result
    for (x,z),heading in LOCATIONS.items():
        key = f"{round(x)},{round(z)}"
        x,z,heading = REPAIRS.get(key,(x,z,heading))
        if abs(x)<w.hx and abs(z)<w.hy and not w.surface(x,z) and not w.wet(x,z,w.ground_y(x,z)):
            result[x,z] = heading,key
    return result


def route(w,x,z,clear,preferred=0):
    """Validate the entire work area and both walks before publishing a marker."""
    for offset in range(8):
        j = (preferred+offset)%8
        angle = j*math.pi/4
        if not clear(angle):
            continue
        c,s = math.cos(angle),math.sin(angle)
        for k in range(-3,16):
            d = k*.5
            for lane in (0,-.96,.96):
                a,b = x+lane*c-d*s,z+lane*s+d*c
                if (not segment_clear(w,(a+.5*s,b-.5*c),(a,b)) or
                    abs(w.ground_y(a,b)-w.ground_y(a+.5*s,b-.5*c))>.12 or
                    w.surface(a,b) or w.wet(a,b,w.ground_y(a,b)) or
                    any(math.hypot(a-p,b-q)<r+.4 for p,q,r,*_ in w.points_near(a,b,1.))):
                    break
            else:
                continue
            break
        else:
            return j
    return None


def crew():
    import characters, vehicles
    adults = [100+next(i for i,row in enumerate(characters.LIKOVI) if row[0]==name)
              for name in ('baba','tetkica')]
    return *adults,vehicles.PED_IDS.index("Dete")


def kitchen(w,x,z,clock,cast,angle,peds,models):
    """Six batches per day, derived from city time even when the player was elsewhere."""
    import ajvarmoves as m
    distance = 7.
    c,s = math.cos(angle),math.sin(angle)
    y = w.ground_y(x,z)
    batch,t = divmod(clock,110.)
    baba,aunt,kid = cast

    def place(u,v):
        return x+c*u-s*v,z+s*u+c*v

    def actor(who,u,v,facing,frame,depth=0.):
        a,b = place(u,v)
        h = w.ground_y(a,b)
        peds.append((a,h-depth,b,angle+facing,who,0,frame,0,0.,h,None,None,-1,None))

    def point(u,h,v):
        a,b = place(u,v)
        return V(a,y+h,b)

    def pepper(u,h,v,done):
        street.draw(models,"roast" if done else "pepper",point(u,h,v),angle)

    # Entrance, two separate work stations and the closing walk home.
    for side,who in ((-1,baba),(1,aunt)):
        facing = 0 if side<0 else math.pi
        start = (0 if side<0 else 1.25)
        walk = distance-2.
        if batch==0 and t<walk+start:
            d = max(0.,t-start)
            actor(who,side*.96,walk-d,-math.pi/2,m.frame(m.SACK,d%1))
            continue
        if batch==5 and t>110-walk-start:
            d = min(walk,t-(110-walk-start))
            actor(who,side*.96,d,math.pi/2,200+int(d*16)%16)
            continue
        if t<17:
            action = m.EMPTY if side<0 else m.PEEL
            phase = max(0.,t-8)/9
        elif side<0:
            action = m.TURN if t<49 else m.STIR if t<78 else m.FILL if t<94 else m.PEEL
            phase = (t/(3.6 if action==m.STIR else 4.))%1
        else:
            action = m.PEEL if t<78 or t>=94 else m.CAP
            phase = (t/3.3+.5)%1
        actor(who,side*(.83 if side<0 else .96),0,facing,m.frame(action,phase))

    if 8<t<49:
        for i in range(8):
            f = min(1.,max(0.,(t-9-i*.74)/.67))
            if f:
                pepper(-.34+(.04+.19*(i%4))*f,.644+.18*(1-f)+.14*math.sin(math.pi*f),
                       (-.22+.26*(i//4))*f,t>26+i)
    if 49<=t<94:
        street.draw(models,"pan",point(0,.86,0),angle,.0022)
        for i in range(8):
            a = i*2.4
            rl.draw_sphere_ex(point(.28*math.cos(a),.84,.28*math.sin(a)),
                              .012+.011*math.sin(t*5+i),4,5,(230,99,36,255))
    if 10<t<94:
        rl.draw_cylinder_ex(point(-.1,.36,.594),point(.1,.36,.594),.024,.024,8,rl.ORANGE)
        for i in range(9):
            f = (t*.35+i/9)%1
            rl.draw_sphere_ex(point(-.507+f*f*2,1.15+f*3,-.463+.19*math.sin(10*f)),.15+.45*f,
                              5,7,(236,224,205,int(107*(1-f))))

    # The jars accumulate at the front. Transfer the whole tray to the child's hands.
    tx,tz = place(0,1.)
    top = w.ground_y(tx,tz)+.26
    street.draw(models,"crate",(tx,top,tz),angle)
    if t<17:
        for i in range(8):
            if t<9+i*.74:
                street.draw(models,"pepper",point((i%4-1.5)*.11,.07+.105*(i//4),.89),angle)
    if 78<t<94:
        for i in range(min(3,int((t-78)/4))):
            a,b = place((i-1)*.135,1.)
            rl.draw_cylinder(V(a,top,b),.059,.059,.153,12,(182,52,19,255))
            rl.draw_cylinder(V(a,top+.05,b),.061,.061,.061,12,MILK)
            rl.draw_cylinder(V(a,top+.15,b),.062,.062,.021,12,GOLD)

    if 84<=t<108:
        front,end = 1.31,distance-.08
        if t<94:
            d = min(1.,(t-84)/10)
            v = end-(end-front)*d
            actor(kid,0,v,-math.pi/2,200+int((end-v)*16)%16,max(0.,1.24-(end-v)*1.45))
        elif t<95.4:
            actor(kid,0,front,-math.pi/2,m.frame(m.PICK,(t-94)/1.4))
        else:
            d = min(1.,(t-95.4)/1.2)
            v = front+(end-front)*max(0.,(t-96.6)/11.4)
            actor(kid,0,v,math.pi*(d-.5),m.frame(m.CARRY,(v-front)%1),max(0.,1.24-(end-v)*1.45))


def cellar(w,x,z,angle,t,models):
    c,s = math.cos(angle),math.sin(angle)
    a,b = x-5.4*s,z+5.4*c
    h = w.ground_y(a,b)
    opening = min(1.,max(0.,min((t-82)/1.2,(109.8-t)/1.2)))
    door = angle-1.64*opening*opening*(3-2*opening)
    for part in ("shed","roof"):
        street.draw(models,part,(a,h,b),angle)
    street.draw(models,"door",(a-.44*c+.09*s,h,b-.44*s-.09*c),door)


class Courtyards:
    def __init__(self, locations):
        self.layout = locations if isinstance(locations,dict) else {
            (x,z):(LOCATIONS.get((x,z),0),f"{round(x)},{round(z)}") for x,z in locations}
        self.locations = tuple(self.layout)
        self.visible = []
        self.offer = self.request = None
        self.call = 0.
        self.open = False
        self.cast = crew()
        self.lines = [[] for _ in INVITES]
        self.thanked = set()
        self.rng = random.Random()

    def update(self, sim, dt, available, say):
        a,b = sim.focus()[:2]
        self.offer = None
        self.visible = [(x,z) for x,z in self.locations if (a-x)**2+(b-z)**2 < 240**2]
        self.call -= dt
        self.open = 8 <= sim.clock.hour < 20
        self.clock = (sim.clock.hour-8)*55
        for x,z in self.visible:
            dist = math.hypot(a-x,b-z)
            if not self.open or not available or sim.mode!="foot" or dist>17:
                continue
            if crosses_wall(sim.w,a,b,x,z):
                continue
            height = sim.walker.az
            if height is not None and abs(height-sim.w.ground_y(x,z))>2:
                continue
            site = self.layout[x,z][1]
            if self.call<=0:
                known = sim.sandbox_data.get("gifts",{}).get(site)
                t = self.clock%110
                phase = sum(t>=end for end in (17,49,78,94))
                deck = self.lines[phase]
                if not deck:
                    deck.extend(range(len(INVITES[phase])))
                    self.rng.shuffle(deck)
                index = deck.pop()
                if known and site not in self.thanked:
                    self.thanked.add(site)
                    say("Уште зборуваат за твојот ајвар! Ај уште една тура!",x,z,"Baba")
                else:
                    say(INVITES[phase][index],x,z,"tetkica" if index%2 else "Baba")
                self.call = 90
            if dist<5:
                self.offer = site
                if rl.is_key_pressed(rl.KEY_U):
                    self.request = site

    def draw(self, w, peds, models):
        for x,z in self.visible:
            y = w.ground_y(x,z)
            angle = self.layout[x,z][0]*math.pi/4
            street.draw(models,"stove",(x,y+.586,z),angle,.0024)
            cellar(w,x,z,angle,self.clock%110 if self.open else 0.,models)
            if self.open:
                kitchen(w,x,z,self.clock,self.cast,angle,peds,models)

    def prompt(self,w,cam,sw,sh):
        for x,z in self.visible:
            pos = V(x,w.ground_y(x,z)+3,z)
            if rl.vector3_dot_product(rl.vector3_subtract(pos,cam.position),rl.vector3_subtract(cam.target,cam.position))<=0:
                continue
            q = rl.get_world_to_screen_ex(pos,cam,sw,sh)
            if 0<q.x<sw and 0<q.y<sh:
                rl.draw_poly(q,3,16,90,INK)
                rl.draw_poly(q,3,12,90,GOLD if self.open else rl.GRAY)
        if self.offer:
            msg = "[U]  Преземи го правењето ајвар"
            width = font.measure_text(msg,20,True)+32
            rl.draw_rectangle((sw-width)//2,sh-157,width,41,INK)
            font.draw_text(msg,(sw-width)//2+16,sh-148,20,MILK,True)
