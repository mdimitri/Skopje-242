"""One fixed-season city. Select courtyards beside walkways and animate only nearby stoves."""
import math
from .locations import LOCATIONS

import pyray as rl
import font
from crosswalks import crosses_wall
from sandboxes.runtime.manager import GOLD, INK, MILK

V = rl.Vector3


def sites(w):
    if not w.walk_spawn:
        return ()
    return tuple((x,z) for x,z in LOCATIONS if abs(x)<w.hx and abs(z)<w.hy
                 and not w.surface(x,z) and not w.wet(x,z,w.ground_y(x,z)))


class Courtyards:
    def __init__(self, locations):
        self.locations = locations
        self.visible = []
        self.offer = self.request = None
        self.call = 0.
        self.open = False

    def update(self, sim, dt, available, say):
        a,b = sim.focus()[:2]
        self.offer = None
        self.visible = [(x,z) for x,z in self.locations if (a-x)**2+(b-z)**2 < 125**2]
        self.call -= dt
        self.open = 8 <= sim.clock.hour < 20
        for x,z in self.visible:
            dist = math.hypot(a-x,b-z)
            if not self.open or not available or sim.mode!="foot" or dist>17:
                continue
            if crosses_wall(sim.w,a,b,x,z):
                continue
            height = sim.walker.az
            if height is not None and abs(height-sim.w.ground_y(x,z))>2:
                continue
            site = f"{round(x)},{round(z)}"
            if self.call<=0:
                known = sim.sandbox_data.get("gifts",{}).get(site)
                say("Уште зборуваат за твојот ајвар!" if known else "Ајде, сврти ги пиперките, ќе изгорат!",x,z,"Baba")
                self.call = 45
            if dist<5:
                self.offer = site
                if rl.is_key_pressed(rl.KEY_U):
                    self.request = site

    def draw(self, w, t, peds):
        import vehicles
        for x,z in self.visible:
            y = w.ground_y(x,z)
            rl.draw_cube(V(x,y+.4,z),1.25,.78,.85,INK)
            rl.draw_cube(V(x,y+.84,z),1.36,.1,.94,rl.GRAY)
            rl.draw_cylinder(V(x+.49,y+.88,z-.34),.075,.083,1.55,10,rl.DARKGRAY)
            if not self.open:
                continue
            rl.draw_cube(V(x,y+.39,z+.43),.68,.27,.03,rl.ORANGE)
            for i in range(5):
                p = V(x-.48+i*.195,y+.95,z)
                rl.draw_cylinder_ex(p,V(p.x+.04,p.y,p.z+.23),.08,.025,9,rl.RED)
                rl.draw_cylinder_ex(p,V(p.x,p.y,p.z-.08),.024,.012,6,rl.GREEN)
            for i in range(9):
                f = (t*.35+i/9)%1
                rl.draw_sphere_ex(V(x+.49+f*f*2,y+2.42+f*3,z-.34+.19*math.sin(10*f)),.15+.45*f,
                                  5,7,(236,224,205,int(107*(1-f))))
            for side,who in ((-1,"Baba"),(1,"Devojka")):
                px = x+side*1.12
                gy = w.ground_y(px,z)
                yaw = (math.pi if side==1 else 0)+.16*math.sin(t*2+side)
                peds.append((px,gy,z,yaw,vehicles.PED_IDS.index(who),0,0,2,0.,gy,None,None,-1,None))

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
            msg = "[U]  Ајвар сезона   /   Бесплатно"
            width = font.measure_text(msg,20,True)+32
            rl.draw_rectangle((sw-width)//2,sh-157,width,41,INK)
            font.draw_text(msg,(sw-width)//2+16,sh-148,20,MILK,True)
