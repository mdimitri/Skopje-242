"""Parametric ironwork, produce and crockery for the ajvar table."""
import math
import numpy as np
import pyray as rl
import gl3d

STEEL = (178,178,171)
IRON = (56,52,55)
COPPER = (213,116,54)
BRASS = (239,180,67)
WOOD = (206,137,72)
RED = (185,37,29)
GREEN = (83,133,51)
CREAM = (254,232,186)
BLACK = (34,23,22)
I = np.eye(3)


def unit(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)


def rot(axis, a):
    c,s = math.cos(a),math.sin(a)
    m = np.eye(3)
    i,j = (axis+1)%3,(axis+2)%3
    m[i,i]=m[j,j]=c
    m[i,j],m[j,i]=-s,s
    return m


def along(a,b):
    v=np.subtract(b,a)
    y=unit(v)
    x=unit(np.cross(y,(0,0,1) if abs(y[2])<.95 else (1,0,0)))
    return np.column_stack((x,v,np.cross(x,y)))


class Mesh:
    def __init__(self):
        self.parts=[]

    def surface(self, points, colour, mat, origin=(0,0,0), basis=I, uv=None, normals=None):
        rows,cols=points.shape[:2]
        if normals is None:
            v,u=np.gradient(points,axis=(0,1))
            normals=unit(np.cross(u,v))
        if uv is None:
            y,x=np.mgrid[:rows,:cols]
            uv=np.stack((x/(cols-1),1-y/(rows-1)),axis=-1)
        ids=np.arange(rows*cols).reshape(rows,cols)[:-1,:-1].ravel()
        ids=(ids[:,None]+[0,1,cols,cols,1,cols+1]).ravel()
        p=points.reshape(-1,3)@basis.T+origin
        n=unit(normals.reshape(-1,3)@np.linalg.inv(basis))
        self.parts.append((p[ids],uv.reshape(-1,2)[ids],np.tile((*colour,mat),(len(ids),1)),n[ids]))

    def turn(self, profile, colour, mat=0, origin=(0,0,0), basis=I, sides=48, arc=math.tau):
        r,y=np.array(profile,float).T
        r=np.maximum(.00001,r)
        a=np.linspace(-arc/2,arc/2,sides+1)
        p=np.stack((np.outer(r,np.sin(a)),np.broadcast_to(y[:,None],(len(r),len(a))),np.outer(r,np.cos(a))),axis=-1)
        self.surface(p,colour,mat,origin,basis)

    def bar(self,a,b,r,c,mat=2,n=16):
        self.turn([(0,0),(r,0),(r,.03),(r,.97),(r,1),(0,1)],c,mat,a,along(a,b),n)

    def box(self,mid,size,c,mat=0,basis=I):
        for i in range(3):
            j,k=(i+1)%3,(i+2)%3
            for sign in (-1,1):
                q=np.ones((2,2,3))
                q[:,:,i]=sign
                q[:,:,j]=[-1,1]
                q[0,:,k]=-1
                self.surface(q*np.array(size)*.5,c,mat,mid,basis)

    def model(self):
        return gl3d.make_model(*(np.concatenate(v) for v in zip(*self.parts)))


def pepper(p):
    m=Mesh()
    a,t=np.meshgrid(np.linspace(0,math.tau,93), np.linspace(0,1,98))
    x=(t-.5)*p.length
    r=p.width*(1.-.52*t)*np.clip(1.-(t**3.8),0.,1.)**.65*np.minimum(1,t*12)**.34
    r*=1.+.128*np.cos(3*a+p.phase+2*t)+.043*np.cos(7*a-5*t)+.018*np.sin(47*t+3*a)
    r*=1.+.055*np.cos(2*a+p.phase)*np.sin(13*t)+.013*np.cos(84*t+3*np.sin(7*a+4*t))
    y=.89*r*np.cos(a)
    z=p.curve(t)+r*np.sin(a)
    m.surface(np.stack((x,y,z),-1),(235,p.red,24),3,uv=np.stack((t,a),-1))
    return m


def stem(p):
    m=Mesh()
    x=-p.length/2
    m.turn([(0,-17),(6,-13),(8,-6),(20,2),(15,5),(0,8)],GREEN,0,(x,0,0),rot(2,-math.pi/2),22)
    for i in range(5):
        def node(k):
            return (x-12-5*k,7*math.sin(k*.65),-k*2)
        m.bar(node(i),node(i+1),5-i*.45,GREEN,0,10)
    return m


def stove():
    m=Mesh()
    m.turn([(0,-157),(214,-157),(225,-151),(225,-145),(225,-47),(222,-39),(0,-39)],(39,131,175),14,sides=88)
    for h in (-154,-48,-36):
        m.turn([(220,h-3),(229,h),(229,h+4),(220,h+6)],STEEL,2,sides=88)
    m.turn([(0,-37),(228,-37),(238,-31),(239,-21),(235,-15),(0,-15)],IRON,2,sides=88)
    m.turn([(0,-16),(214,-16),(231,-15),(234,-6),(232,4),(228,7),(225,2),(223,0),(214,0),(0,0)],(69,59,57),4,sides=88)
    for sign in (-1,1):
        for z in (-127,127):
            m.bar((sign*154,-137,z),(sign*182,-244,z),9,IRON)
            m.bar((sign*182,-244,z),(sign*182,-237,z),15,IRON)
        m.bar((sign*205,-25,0),(sign*270,-25,0),12,IRON)
        m.bar((sign*258,-25,-43),(sign*258,-25,43),14,BLACK)
    m.bar((-152,-90,-110),(-211,-90,-193),34,STEEL)
    m.turn([(30,-104),(31,-90),(31,233),(28,233),(28,161),(0,161)],STEEL,2,(-211,0,-193),sides=40)
    for h in (24,126,221):
        m.bar((-211,h,-193),(-211,h+7,-193),33,IRON)
    m.box((0,-97,219),(166,94,20),STEEL,2)
    m.box((0,-100,232),(132,64,6),BLACK)
    m.box((0,-101,236),(122,57,4),(234,83,9),21)
    for x in (-74,74):
        m.bar((x,-95,227),(x,-95,251),6,BRASS)
    return m


def pan():
    m=Mesh()
    m.turn([(0,-116),(156,-116),(174,-105),(189,-19),(190,0),(185,6),(180,3),(178,-4),(170,-85),(155,-106),(0,-106)],(44,47,63),32,sides=80)
    m.turn([(181,-4),(190,-3),(191,0),(188,4),(182,5),(179,0)],STEEL,2,sides=80)
    for s in (-1,1):
        for z in (-32,32):
            m.bar((s*173,-32,z),(s*229,-16,z),8,IRON)
        m.bar((s*229,-16,-34),(s*229,-16,34),12,BLACK)
    return m


def mill():
    m=Mesh()
    enamel=(78,161,146)
    m.turn([(0,-131),(110,-131),(116,-126),(110,-112),(66,-103),(0,-103)],enamel,14)
    m.box((0,-77,0),(80,78,87),enamel,14)
    m.box((0,-165,20),(32,76,45),IRON,2)
    m.bar((0,-197,0),(0,-197,74),10,STEEL)
    m.bar((-35,-197,74),(35,-197,74),7,STEEL)
    axis=rot(2,-math.pi/2)
    m.turn([(0,-102),(59,-102),(72,-90),(70,-73),(62,-61),(58,74),(50,101),(0,101)],enamel,14,basis=axis)
    for x in (-100,78,93):
        m.bar((x,0,0),(x+8,0,0),65 if x<0 else 56,STEEL,2,48)
    m.turn([(36,35),(38,89),(101,153),(102,162),(97,166),(88,158),(27,91),(26,54),(0,54)],enamel,14)
    m.turn([(98,153),(107,154),(109,161),(104,168),(96,168),(92,160)],STEEL,2)
    m.bar((-68,0,35),(-85,-6,98),55,STEEL,2,44)
    m.bar((-85,-6,96),(-85,-6,106),50,IRON,2,44)
    m.bar((-85,-6,104),(-85,-6,109),44,STEEL,2,44)
    for r,n in [(14,6),(32,13)]:
        for i in range(n):
            x=-85+r*math.cos(math.tau*i/n)
            y=-6+r*math.sin(math.tau*i/n)
            m.bar((x,y,108),(x,y,111),5,BLACK,0,10)
    m.bar((70,0,0),(141,0,0),17,STEEL)
    return m


def paddle():
    m=Mesh()
    m.turn([(.001,0),(.049,0),(.054,.015),(.054,.186),(.049,.227),(.022,.302),
            (.015,.32),(.013,.94),(.016,.978),(.014,1),(0,1)],(248,191,119),9,
           basis=np.diag([1.,1.,.34]),sides=24)
    return m


def loaf(bites=0):
    m=Mesh()
    a,t=np.meshgrid(np.linspace(0,math.tau,155),np.linspace(0,1,32))
    x=np.sign(np.cos(a))*np.abs(np.cos(a))**.67
    z=np.sign(np.sin(a))*np.abs(np.sin(a))**.76
    r=.97+.042*np.cos(5*a)+.019*np.sin(12*a)+.009*np.cos(41*a)
    r+=.035*np.cos(3*a)*np.minimum(0,z)
    # Rolled brown edge around a thick, uneven hand-cut slice.
    for crumb in (False,True):
        if crumb:
            radius=r*t*.935
            y=34+2.6*np.cos(x*t*6)+1.2*np.sin(z*t*14)+.82*np.sin(x*t*33+z*t*24)
        else:
            radius=r*(.933+.077*np.sin(t*math.pi)**.62)
            y=36*t
        px,pz=x*radius*181,z*radius*119
        face=np.full_like(t,float(crumb))
        if bites:
            # Big alternating bites from the near crust toward the far edge.
            dx=(px+49+27*bites)%98-49
            edge=152-47*bites-.82*np.sqrt(53**2-dx**2)+4*np.sin(.31*px)+1.4*np.sin(.61*y)
            edge+=10*np.sin(.021*px+bites*2.7)
            if not crumb:
                face[pz>edge]=2.
            pz=np.minimum(pz,edge)
        m.surface(np.stack((px,y,pz),-1),
                  (211,169,116) if crumb else (145,69,26),12,uv=np.stack((t,face),-1))
    return m


def door():
    m=Mesh()
    for x,w in [(6,12),(140,12)]+[(k,5) for k in range(19,136,13)]:
        m.box((x,-19,0),(w,31,9),IRON,2)
    m.box((73,15,0),(146,42,10),IRON,2)
    m.box((73,-36,0),(146,7,10),IRON,2)
    for x in (8,138):
        for y in (-30,29):
            m.bar((x,y,3),(x,y,8),3,STEEL)
    m.bar((122,12,0),(122,12,23),6,BRASS)
    m.bar((93,12,23),(152,12,23),7,BLACK)
    return m


def split_log(i):
    m=Mesh()
    rng=np.random.default_rng(i+230)
    a=np.linspace(-1.06,1.14,10)
    r=rng.uniform(29,36,len(a))
    arc=np.column_stack((r*np.sin(a),r*np.cos(a)-16))
    xy=np.vstack(([0,-16],arc,[0,-16]))
    x=np.linspace(0,1,8)
    shape=np.zeros((8,len(xy),3))
    shape[:,:,:2]=xy+rng.uniform(-1.5,1.5,shape[:,:,:2].shape)
    shape[:,:,2]=x[:,None]*(146+i*6)+rng.uniform(-3,3,(8,len(xy)))
    m.surface(shape[:,1:-1],(96,56,35),22)
    for edge in (shape[:,:2],shape[:,-2:]):
        m.surface(edge,(218,163,99),22)
    for face in (shape[0],shape[-1]):
        m.surface(np.stack((face,np.broadcast_to(face.mean(0),face.shape))),(225,179,114),23)
    return m


def enamel():
    m=Mesh()
    m.turn([(0,-88),(85,-88),(98,-79),(112,-53),(125,-4),(124,1),(120,3),(116,-4),
            (104,-50),(87,-78),(0,-78)],(229,219,191),24,sides=72)
    m.turn([(119,-8),(126,-5),(127,0),(124,4),(120,4),(116,1),(116,-5)],(37,71,103),14,sides=72)
    return m


def shoe():
    m=Mesh()
    for y,c,s in [(0,BLACK,1.),(10,(91,54,30),.96)]:
        m.turn([(0,0),(29,0),(32,5),(30,14),(26,24),(0,28)],c,0,(0,y,0),np.diag([s,s,2.1*s]))
    for z in range(-28,17,10):
        m.bar((-19,34,z),(19,34,z+6),2,CREAM,0)
    m.bar((0,21,30),(74,120,259),33,(48,63,70),0)
    return m


def curl(i):
    m=Mesh()
    a,b=np.meshgrid(np.linspace(-1,1,6),np.linspace(0,1,10))
    r=a*(9+i%5)*np.sin(b*math.pi)**.42
    m.surface(np.stack(((b-.5)*(28+i%9*3),5*np.cos(6*b+i)+3*a*a,r+3*np.sin(9*b)),-1),
              (65,20,16) if i%3 else (205,52,24),4)
    return m

def towel():
    m=Mesh()
    a,b=np.meshgrid(np.linspace(-1,1,29),np.linspace(0,1,39))
    edge=np.clip((b-.65)*9,0,1)
    x=a*81+3*np.cos(b*17)
    y=4*np.sin(a*12+b*4)+3-205*np.maximum(0,b-.65)-6*edge
    z=np.minimum(b,.65)*298+edge*(8+5*np.sin(a*14))
    m.surface(np.stack((x,y,z),-1),CREAM,26)
    return m


def linen():
    m=Mesh()
    a,b=np.meshgrid(np.linspace(-1,1,147),np.linspace(-1,1,135))
    x,z=a*214,b*319
    folds=np.clip((np.hypot(x,z)-134)/78,0,1)
    y=(2.7*np.sin(.043*x+.021*z)+.92*np.cos(.17*x-.03*z)+1.4*np.sin(.12*z))*folds
    m.surface(np.stack((x,y,z),-1),CREAM,30)
    for i in range(-34,35):
        m.bar((6*i,0,317),(6*i+math.sin(i)*4,-1,332+3*math.sin(5*i)),1.54,CREAM,0,5)
    return m


def garlic():
    m=Mesh()
    for i in range(10):
        a=i*math.tau/10
        m.turn([(0,0),(13,2),(18,13),(17,26),(11,38),(0,56)],(235,211,183),31,
               (20*math.sin(a),0,20*math.cos(a)),rot(1,a)@rot(0,-.28),16)
    m.turn([(19,0),(26,16),(22,32),(9,52),(6,68),(0,69)],(228,202,165),31)
    return m


def serving_spoon():
    m=Mesh()
    m.turn([(0,-15),(25,-11),(41,-5),(48,7),(47,11),(42,10),(37,3),(20,-6),(0,-9)],
           WOOD,9,basis=np.diag([.71,1.,1.16]))
    m.turn([(9,0),(9,61),(7,117),(10,174),(9,196),(0,199)],WOOD,9,(0,3,-41),rot(0,-1.56))
    return m
