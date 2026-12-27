"""Read-only local city geometry, courtyard cast and standalone Biser preview."""
import math
from crosswalks import crosses_wall
from types import SimpleNamespace
import numpy as np
import pyray as rl
import actions
import characterart
import gl3d
import vehicles
from . import models as M
from .art import ROOT

FOV=56.
FOCAL=250/math.tan(math.radians(FOV*.5))
SCALE=.0027
ORIGIN=np.array([0.,244*SCALE,-1.65])


class Court:
    """Map the local stove origin to the exact city location, retaining the live building LOD."""
    def __init__(self,sim,site):
        self.world=w=sim.w
        x,z=next((x,z) for x,z in sim.ajvar.locations if f"{round(x)},{round(z)}"==site)
        self.origin=np.array([x,w.ground_y(x,z),z])
        self.props=list(w.points_near(x,z,17))
        # Prefer an open view with room for both cooks and a clear ball lane.
        best=-1
        for i in range(16):
            self.rotation=M.rot(1,i*math.pi/8)
            clear=all(self.clear(s*(1.55+.45*u),-3.79+.90*u)
                      for s in (-1,1) for u in (0.,.5,1.))
            lanes=[z0 for z0 in (-7.6,-10.,-12.5,-15.) if self.lane(z0)]
            scale=1.
            if not lanes:
                scale=.55
                lanes=[z0 for z0 in (-5.9,-7.2,-8.5) if self.lane(z0,scale)]
            if not lanes:
                scale=.39
                lanes=[z0 for z0 in (-5.,-6.7) if self.lane(z0,scale)]
            vistas=sum(not crosses_wall(w,x,z,*self.coords(dx,-19)) for dx in (-9,0,9))
            score=30*clear+6*bool(lanes)+len(lanes)+vistas+int(self.clear(0,-5.))
            if score>best:
                best=score
                choice=self.rotation,lanes,clear,scale
            if score==44:
                break
        self.rotation,self.lanes,self.clear_walk,self.play_scale=choice
        self.props=None

    def coords(self,x,z):
        pt=self.origin+self.rotation@[x,0,z-ORIGIN[2]]
        return pt[0],pt[2]

    def clear(self,x,z):
        a,b=self.coords(x,z)
        w=self.world
        return (not w.surface(a,b) and abs(w.ground_y(a,b)-self.origin[1])<.34 and
                not crosses_wall(w,self.origin[0],self.origin[2],a,b) and
                not any((a-p)**2+(b-q)**2<(r+.32)**2 for p,q,r,*_ in self.props))

    def lane(self,z,scale=1.):
        return all(self.clear(i*.5*scale,z) for i in range(-8,9))

    def height(self,x,z):
        return self.world.ground_y(*self.coords(x,z))-self.origin[1]


def blocks(court=None):
    import world
    import startcache
    m=M.Mesh()
    path=ROOT/'data/cache/world'
    if court or world.validate(path) is None:
        if court:
            w=court.world
            chunks=w.chunks
            source=w.mesh_arrays
            origin=court.origin
            basis=court.rotation
            offset=[0.,0.,ORIGIN[2]]
            size=w.chunk
        else:
            chunks=startcache.loads((path/'chunks.pkl').read_bytes())['chunks']
            raw=SimpleNamespace(mesh_file=np.memmap(path/'meshes.bin',mode='r',dtype='B'))
            source=lambda off,n:world.World.mesh_arrays(raw,off,n)
            origin=np.array([3198.,-6.5,1382.])
            basis=np.diag([-1,1,-1])
            offset=[0.,0.,0.]
            size=120
        trees=set()
        for x in range(math.floor((origin[0]-112)/size),math.floor((origin[0]+112)/size)+1):
            for z in range(math.floor((origin[2]-112)/size),math.floor((origin[2]+112)/size)+1):
                ch=chunks.get((x,z),{})
                trees.update(ch.get("t",()))
                for mat,span in ch.get("m",{}).items():
                    if mat==6 or (not court and (mat==3 or mat>19)):
                        continue
                    p,u,c=source(*span)
                    centre=(p.reshape(-1,3,3).mean(1)-origin)@basis
                    dist=55 if mat==3 else 112
                    ids=np.repeat((abs(centre[:,0])<dist)&(centre[:,2]<(3 if court else -13))&(centre[:,2]>-dist),3)
                    if not ids.any():
                        continue
                    v=(p[ids]-origin)@basis+offset
                    a,b,d=v.reshape(-1,3,3).transpose(1,0,2)
                    normals=M.unit(np.cross(b-a,d-a)).repeat(3,axis=0)
                    colours=c[ids]
                    colours[:,3]=16 if mat in (0,1,4,5,7,8,9,10,11,12,13,14,15,16) else 15
                    m.parts.append((v,u[ids],colours,normals))
        if court:
            # Follow the same terrain height field and trees as the host map.
            z,x=np.mgrid[-115:8:2,-116:117:2]
            points=np.stack((x,x*0,z-ORIGIN[2]),-1)@basis.T+origin
            h=w.th_v(points[:,:,0].ravel(),points[:,:,2].ravel()).reshape(x.shape)-origin[1]
            m.surface(np.stack((x,h-.04,z),-1),(141,137,94),25)
            ids=np.array(sorted(trees),int)
            tr=w.trees[ids[w.tree_keep[ids]] if w.tree_keep is not None else ids]
            pts=(np.column_stack((tr[:,0],np.zeros(len(tr)),tr[:,1]))-origin)@basis+offset
            mask=(pts[:,2]<-2)&(pts[:,2]>-50)&(abs(pts[:,0])<34)
            nearby=sorted(pts[mask],key=lambda p:p[0]**2+p[2]**2)
            m.parts.extend(garden([(x,court.height(x,z),z) for x,_,z in nearby[:14]]).parts)
    if not m.parts:  # QC before the first world build
        for x in range(-48,49,12):
            m.box((x,8,-33+abs(x)*.25),(11.8,17,9),(223,199,169),16)
        for _,uv,_,_ in m.parts:
            uv*=np.array([4.,6.])
    return m


def garden(trees=None):
    m=M.Mesh()
    rng=np.random.default_rng(42)
    preview=trees is None
    if preview:
        trees=[(x,0,z) for x,z in [(-2.96,-3.3),(4.5,-6.4),(-9,-12),(11,-16),(-4,-21),(5,-24),(1,-17)]]
    for x,y,z in trees:
        def pt(a,b,c):
            return np.array([a+x,b+y,c+z])
        bark=(104,79,55)
        m.bar(pt(0,-.2,0),pt(.14,3,0),.21,bark,18)
        for j in range(9):
            end=pt(1.7*math.sin(4*j),3.7+.35*j,1.8*math.cos(4*j))
            m.bar(pt(.12,1.8+.13*j,0),end,.085,bark,18,8)
            # Clusters of sunlit leaves with a broken silhouette.
            centre=end+rng.normal(0,[.72,.58,.77],(330,1,3))
            p=centre+rng.uniform(-.27,.27,(330,3,3))
            colours=np.column_stack((rng.integers(61,188,330),rng.integers(94,159,330),
                                     rng.integers(28,66,330),np.full(330,19)))
            m.parts.append((p.reshape(-1,3),np.zeros((990,2)),colours.repeat(3,0),
                            M.unit(p.reshape(-1,3)-end)))
    if not preview:
        return m
    for x,z in [(-2.9,-4.65),(5.5,-8.5),(-6.,-10.2)]:
        for i in range(4):
            m.box((x,.45,z+i*.14),(2,.06,.12),(138,88,49),18)
            m.box((x,.64+i*.13,z-.06),(2,.11,.06),(55,101,86),18)
        for dx in (-.81,.81):
            for dz in (0,.4):
                m.bar((x+dx,0,z+dz),(x+dx,.49 if dz else 1.09,z+dz),.035,M.IRON)
    return m


def pedestrian(kind,frame,tone):
    m=M.Mesh()
    (p,u,c,n),_=gl3d.ped_visual(vehicles.PED_IDS.index(kind),tone,frame,0,2,True)
    c=c.copy()
    c[:,3]=8
    m.parts.append((p,u,c,n))
    return m


class Watcher:
    """Short, staggered walks past the stove. Stop in place to address the player."""
    def __init__(self,who,side):
        self.who,self.side=who,side
        self.phase=.25 if side<0 else 2.45
        self.yaw=-.72 if side<0 else -2.42

        self.until=0.
        self.gesture=None

    def react(self,gesture,now):
        if now>=self.until:
            self.gesture=gesture
            self.until=now+1.25

    def update(self,dt,game):
        age=game.time-game.spoken
        speaking=game.who==self.who and age<3.7
        b=game.batch
        anxious=(any(not p.off and p.heat[p.side]>.95 for p in b.peppers) or
                 (game.stage==3 and (b.temp>82 or (b.temp>60 and not b.stir))) or
                 (game.stage==4 and abs(b.tilt)>.55))
        reacting=game.time<self.until
        if not (speaking or reacting):
            pace=.88 if self.side<0 else 1.07
            self.phase+=dt*pace*(1.32 if anxious else 1.)
        # Each leg covers one complete gait, followed by a double take at the fire.
        leg=int(self.phase/1.94)
        f=min(1.,self.phase-leg*1.94)
        outward=leg%2==1
        stride=f*f*(3.-2.*f)
        u=stride if outward else 1.-stride
        self.x=self.side*(1.55+.45*u)
        self.z=-3.79+.90*u
        if game.stage==6:
            self.x=self.side*(1.97+.1*u)
            self.z=-3.28+.47*u
        if speaking or reacting or f==1.:
            heading=math.atan2(self.z-ORIGIN[2],-self.x)
            if reacting:
                gesture=self.gesture
            elif speaking:
                gesture="point" if self.side<0 else "bigwave"
            else:
                gesture="watch" if self.side<0 else "think"
            self.frame=actions.code(actions.STAND,gesture,8+4*(int(game.time*5)%4))
        else:
            heading=math.atan2(-.90,self.side*.45)+(0 if outward else math.pi)
            self.frame=characterart.WALK_BASE+min(characterart.GAIT_STEPS-1,int(stride*characterart.GAIT_STEPS))
        self.yaw+=max(-dt*8,min(dt*8,math.remainder(heading-self.yaw,math.tau)))


def pantry_room():
    m=M.Mesh()
    m.box((0,-.05,-2.5),(10,.1,8),(147,110,78),17)
    m.box((0,1.52,-4.18),(9,3.2,.15),(214,167,122),25)
    for x in (-2.85,2.85):
        m.box((x,1.41,-4.04),(.13,2.82,.16),(121,72,48),18)
        for h in (.18,1.,1.98):
            m.box((x,h,-3.9),(1.6,.06,.37),(153,94,58),18)
            for i in range(-3,4):
                colour=((153,45,19),(84,91,28),(189,91,30))[i%3]
                pos=(x+i*.204,h+.03,-3.95)
                m.turn([(0,0),(.085,0),(.085,.18),(.065,.21),(0,.21)],colour,0,pos,sides=14)
                m.turn([(.072,.21),(.072,.23),(0,.23)],M.BRASS,2,pos,sides=14)
    return m


def draw(t,clock,photo=None,cam=None):
    indoor=t.game.stage==6 and photo is None
    if photo is None:
        cam=t.orbit.camera(True)
    target=photo if photo is not None else t.yard
    rl.begin_texture_mode(target)
    rl.clear_background(rl.SKYBLUE)
    rl.draw_rectangle_gradient_v(0,0,target.texture.width,target.texture.height//2,(122,188,230,255),(255,241,213,255))
    rl.begin_mode_3d(cam)
    rl.rl_disable_backface_culling()
    try:
        t.vec("view",[cam.position.x,cam.position.y,clock,-1])
        court=None if indoor else t.court
        if indoor:
            t.model("pantry room",pantry_room,(0,0,0))
        else:
            t.model('blocks',lambda:blocks(court),(0,0,0))
            if court:
                t.solid('box',(0,-.038,-1.65),(4.6,.12,4.6),(195,176,154),17)
            else:
                t.solid('box',(0,-.06,-45),(180,.12,100),(195,176,154),17)
                t.model('garden',garden,(0,0,0))
        for w in t.game.watchers:
            model,_=t.character(w.who,w.frame)
            x,z=w.x,w.z
            if court and not court.clear_walk:
                x,z=x*.68,z+.85
            h=max(.022,court.height(x,z)) if court else 0
            t.shade((x+.25,h+.014,z-.08),.77,.23,.47)
            t.shade((x,h+.016,z),.33,.18,.61)
            t.draw(model,(x,h,z),M.rot(1,w.yaw),(0,0,0,0))
        if indoor:
            return
        if court and not court.lanes:
            return
        play=court.lanes[0] if court else -8.8
        def actor(kind,x,z,side,frame,tone=0):
            h=court.height(x,z) if court else 0
            t.shade((x+.15,h+.012,z),.59,.23,.48)
            t.model((kind,frame,tone),lambda:pedestrian(kind,frame,tone),(x,h,z),
                    M.rot(1,0 if side>0 else math.pi),tex=t.atlas)
        for j,kind in enumerate(('Rabotnik','Penzioner','Chichko')):
            side=1-2*(j%2)
            x=((clock*(1.31 if j!=1 else .79)+11*j+6)%32-16)*side
            if court:
                if j+1>=len(court.lanes):
                    break
                x=4*court.play_scale*math.sin(clock*.31+3*j)
                side=1 if math.cos(clock*.31+3*j)>0 else -1
            actor(kind,x,court.lanes[j+1] if court else -12-2*j,side,20+int(clock*(8 if j==1 else 12))%8)
        scale=court.play_scale if court else 1.
        phase=clock/(1.82*scale)
        f=phase%1
        direction=1-2*(int(phase)%2)
        for side in (-1,1):
            d=(1-f if side==direction else f)
            x=side*(2.5+.81*math.sin(math.pi*d)+.21*math.sin(math.tau*d))
            actor("Dete",x*scale,play,-side,20+int(clock*15+side*2)%8,int(side==1))
        x=(f-.5)*4.56*direction*scale
        h=.137+.65*abs(math.sin(2*math.pi*f))*(1-f)
        ground=court.height(x,play) if court else 0
        t.shade((x,ground+.012,play+.24),.23,.14,.48)
        t.solid('ball',(x,ground+h,play+.24),(.14,)*3,M.CREAM,20,M.rot(2,-x*7))
    finally:
        rl.rl_enable_backface_culling()
        rl.end_mode_3d()
        rl.end_texture_mode()
