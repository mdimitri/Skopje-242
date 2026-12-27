"""A small read-only view toward Biser. No simulation, traffic or save objects are advanced."""
import math
from pathlib import Path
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


def blocks(world_path=None):
    import world
    import startcache
    m=M.Mesh()
    path=Path(world_path) if world_path else ROOT/'data/cache/world'
    if world.validate(path) is None:
        chunks=startcache.loads((path/'chunks.pkl').read_bytes())['chunks']
        raw=SimpleNamespace(mesh_file=np.memmap(path/'meshes.bin',mode='r',dtype='B'))
        for x in range(25,28):
            for z in range(11,13):
                for mat,(off,n) in chunks.get((x,z),{}).get('m',{}).items():
                    if mat in (3,6) or mat>19:
                        continue
                    p,u,c=world.World.mesh_arrays(raw,off,n)
                    centre=p.reshape(-1,3,3).mean(1)
                    ids=np.repeat((abs(centre[:,0]-3198)<112)&(centre[:,2]>1395)&(centre[:,2]<1500),3)
                    if not ids.any():
                        continue
                    v=(p[ids]-[3198,-6.5,1382])*[-1,1,-1]
                    a,b,d=v.reshape(-1,3,3).transpose(1,0,2)
                    normals=M.unit(np.cross(b-a,d-a)).repeat(3,axis=0)
                    colours=c[ids]
                    colours[:,3]=15 if mat in (2,17,18,19) else 16
                    m.parts.append((v,u[ids],colours,normals))
    if not m.parts:  # QC before the first world build
        for x in range(-48,49,12):
            m.box((x,8,-33+abs(x)*.25),(11.8,17,9),(223,199,169),16)
        for _,uv,_,_ in m.parts:
            uv*=np.array([4.,6.])
    return m


def garden():
    m=M.Mesh()
    rng=np.random.default_rng(42)
    for x,z in [(-2.96,-3.3),(4.5,-6.4),(-9,-12),(11,-16),(-4,-21),(5,-24),(1,-17)]:
        def pt(a,b,c):
            return np.array([a+x,b,c+z])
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

    def update(self,dt,game):
        age=game.time-game.spoken
        speaking=game.who==self.who and age<3.7
        hot=any(not p.off and p.heat[p.side]>.95 for p in game.batch.peppers)
        if not speaking:
            pace=.88 if self.side<0 else 1.07
            self.phase+=dt*pace*(1.32 if hot else 1.)
        # Each leg covers one complete gait, followed by a double take at the fire.
        leg=int(self.phase/1.94)
        f=min(1.,self.phase-leg*1.94)
        outward=leg%2==1
        stride=f*f*(3.-2.*f)
        u=stride if outward else 1.-stride
        self.x=self.side*(1.55+.45*u)
        self.z=-3.79+.90*u
        if speaking or f==1.:
            heading=math.atan2(self.z-ORIGIN[2],-self.x)
            if speaking:
                gesture="point" if self.side<0 else "bigwave"
            else:
                gesture="watch" if self.side<0 else "think"
            self.frame=actions.code(actions.STAND,gesture,8+2*(int(game.time*7)%8))
        else:
            heading=math.atan2(-.90,self.side*.45)+(0 if outward else math.pi)
            self.frame=characterart.WALK_BASE+min(characterart.GAIT_STEPS-1,int(stride*characterart.GAIT_STEPS))
        self.yaw+=max(-dt*8,min(dt*8,math.remainder(heading-self.yaw,math.tau)))


def draw(t,clock):
    if t.game.stage==0:
        cam=t.game.orbit.camera(True)
    else:
        cam=rl.Camera3D((0,1.45,0),(0,-.16,-5),(0,1,0),FOV,rl.CAMERA_PERSPECTIVE)
    rl.begin_texture_mode(t.yard)
    rl.clear_background(rl.SKYBLUE)
    rl.draw_rectangle_gradient_v(0,0,t.yard.texture.width,400,(122,188,230,255),(255,241,213,255))
    rl.begin_mode_3d(cam)
    rl.rl_disable_backface_culling()
    try:
        t.vec("view",[cam.position.x,cam.position.y,clock,-1])
        t.model('blocks',lambda:blocks(t.world_path),(0,0,0))
        t.solid('box',(0,-.06,-45),(180,.12,100),(195,176,154),17)
        t.model('garden',garden,(0,0,0))
        def actor(kind,x,z,side,frame,tone=0):
            t.shade((x+.15,.012,z),.59,.23,.48)
            t.model((kind,frame,tone),lambda:pedestrian(kind,frame,tone),(x,0,z),
                    M.rot(1,0 if side>0 else math.pi),tex=t.atlas)
        if t.game.stage==0:
            for w in t.game.watchers:
                model,_=t.character(w.who,w.frame)
                t.shade((w.x+.25,.014,w.z-.08),.77,.23,.47)
                t.shade((w.x,.016,w.z),.33,.18,.61)
                t.draw(model,(w.x,0,w.z),M.rot(1,w.yaw),(0,0,0,0))
        for j,kind in enumerate(('Student','Penzioner','Chichko')):
            side=1-2*(j%2)
            x=((clock*(1.31 if j!=1 else .79)+11*j+6)%32-16)*side
            actor(kind,x,-12-2*j,side,20+int(clock*(8 if j==1 else 12))%8)
        phase=clock/1.82
        f=phase%1
        direction=1-2*(int(phase)%2)
        for side in (-1,1):
            d=(1-f if side==direction else f)
            x=side*(2.5+.81*math.sin(math.pi*d)+.21*math.sin(math.tau*d))
            actor("Dete",x,-8.8,-side,20+int(clock*15+side*2)%8,int(side==1))
        x=(f-.5)*4.56*direction
        h=.137+.65*abs(math.sin(2*math.pi*f))*(1-f)
        t.shade((x,.012,-8.56),.23,.14,.48)
        t.solid('ball',(x,h,-8.56),(.14,)*3,M.CREAM,20,M.rot(2,-x*7))
    finally:
        rl.rl_enable_backface_culling()
        rl.end_mode_3d()
        rl.end_texture_mode()
