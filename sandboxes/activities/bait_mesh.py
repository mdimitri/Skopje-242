"""Close-ups in hook space. Coordinates are local to the eyes and mouth."""
import numpy as np
from .ajvar.models import rot, unit


def body(i):
    pieces = []
    rng = np.random.default_rng(242+i)

    def mesh(p,c,wet=.1):
        v,u = np.gradient(p,axis=(0,1))
        n = unit(np.cross(u,v))
        rows,cols = p.shape[:2]
        k = np.arange(rows*cols).reshape(rows,cols)[:-1,:-1].ravel()
        ids = (k[:,None]+[0,1,cols,cols,1,cols+1]).ravel()
        rgba = np.empty((rows,cols,4),np.uint8)
        rgba[:,:,:3] = np.clip(c,0,255)
        rgba[:,:,3] = 255
        pieces.append((p.reshape(-1,3)[ids],np.full((len(ids),2),wet),rgba.reshape(-1,4)[ids],n.reshape(-1,3)[ids]))

    def oval(center,size,c,wet=.22,tilt=0,n=28,power=1):
        a,b = np.meshgrid(np.linspace(0,np.pi*2,n+1),np.linspace(-np.pi/2,np.pi/2,n//2+1))
        x,y,z = np.sin(a)*np.cos(b),np.sin(b),np.cos(a)*np.cos(b)
        p = np.stack((x,y,z),-1)
        p = np.sign(p)*abs(p)**power
        if i==2:
            p[:,:,0] *= 1+.28*y
            p[:,:,1] -= .16*x*x
        if i==5:
            p *= (1+.036*np.sin(x*9+y*3)*np.cos(z*8)+.012*np.cos(21*y+z*13))[:,:,None]
        if i==8 and n>60:
            p[:,:,1] -= .36*np.maximum(y,0)**7
        mesh((p*size)@rot(2,tilt).T+center,c,wet)

    def tube(path,r,c,wet=.3,n=32,rough=0):
        tangent = unit(np.gradient(path,axis=0))
        side = unit(np.cross(tangent,[0.,0.,1.]))
        front = np.cross(side,tangent)
        a = np.linspace(0,np.pi*2,n+1)
        p = side[:,None,:]*np.cos(a)[None,:,None]+front[:,None,:]*np.sin(a)[None,:,None]
        grain = rng.normal(size=p.shape[:2])
        grain[:,-1] = grain[:,0]
        p = path[:,None,:]+p*(r[:,None]+rough*grain)[:,:,None]
        mesh(p[:,::-1],(np.array(c)*(1+.12*rough*grain[:,:,None]))[:,::-1],wet)

    def curve(points,r,c,steps=20,n=12):
        t = np.linspace(0,1,steps+1)[:,None]
        a,b,d = np.array(points,float)
        tube(a*(1-t)**2+2*b*t*(1-t)+d*t*t,np.linspace(*r,steps+1),c,n=n)

    if i in (0,3,9):
        # Subdivide each plane independently to keep cut edges and a visible top.
        def block(center,size,tilt,turn,n):
            u,v = np.meshgrid(np.linspace(-1,1,n+1),np.linspace(-1,1,n+1))
            for axis in range(3):
                for sign in (-1,1):
                    q = np.stack((np.full_like(u,sign),u*sign,v),-1)
                    q = np.roll(q,axis,axis=2)
                    x,y,z = q.transpose(2,0,1)
                    grain = rng.normal(size=x.shape)
                    fade = (1-u*u)*(1-v*v)
                    if i==0:
                        crust = (np.maximum(abs(x),abs(y))>.84)|(abs(z)<.95)
                        c = np.where(crust[:,:,None],(168,76,23),(255,220,157))
                        x *= .91+.19*np.exp(-((y-.63)/.32)**2)
                        y += .12*(1-x*x)*np.maximum(0,y)
                    elif i==3:
                        c = np.array((253,251,240))
                    else:
                        c = np.array((254,181,49))*(1-.28*abs(y)**8)[:,:,None]
                    p = q*size
                    p[:,:,axis] += fade*grain*(.62 if i==3 else .4)
                    mat = rot(2,tilt)@rot(0,.35)@rot(1,turn)
                    mesh(p@mat.T+center,c*(1+grain[:,:,None]*.055),.08)
        if i==9:
            for j in range(-2,3):
                block((j*17,4*np.cos(j*2),-abs(j)*4),(7.7,51-4*abs(j),8),-.12*j,.21,15)
        else:
            block((0,0,0),(46,32,25) if i==3 else (40,41,13),-.07,-.39 if i==3 else .19,35)
    elif i==1:
        t = np.linspace(0,1,241)
        # One continuous tapered body with annuli and a raised saddle.
        a = t*np.pi*2
        x = -36*np.sin(a)-37*t
        y = -101*t+6*np.sin(2*a)
        path = np.stack((x,y,-7+6*np.sin(t*7)),1)
        band = np.exp(-((t-.36)/.056)**6)
        r = (11+2*band-4*t)*(1-.064*np.cos(244*t)*(1-band))
        r *= np.minimum(1,t*28)**.5*np.minimum(1,(1-t)*7)**.6
        tube(path,r,np.stack((223-47*band,105-37*band,101-34*band),1)[:,None,:],.98,28)
        oval((0,0,2),(18,17,17),(232,118,116),.92,n=60)
    elif i==2:
        oval((0,0,0),(34,42,23),(255,190,20),.69,n=114,power=.67)
        oval((0,-36,1),(13,8,10),(255,224,153),n=38)
    elif i==4:
        oval((0,0,0),(33,32,33),(126,183,45),.47,n=112)
        oval((3,29,5),(10,4,8),(196,214,99),tilt=-.15,n=44)
    elif i==5:
        oval((0,0,0),(42,34,32),(234,201,156),.15,n=124)
    elif i==6:
        t = np.linspace(-1,1,67)
        a,v = np.meshgrid(np.linspace(0,np.pi*2,101),t)
        r = 43*np.minimum(1,(1-abs(v))*3)**.5
        p = np.stack((r*np.sin(a),r*np.cos(a),v*13),-1)
        fat = rng.random(v.shape)>.93
        col = np.where((abs(v)<.69)[:,:,None],(133,40,30),np.where(fat[:,:,None],(255,215,166),(209,100,86)))
        mesh(p[:,::-1]@rot(1,-.32).T,col[:,::-1],.37)
    elif i==7:
        for j in range(8):
            a = j*np.pi/4
            oval((20*np.sin(a),-6,20*np.cos(a)),(18,30,17),(246,232-j*2,203),.12,-.36*np.sin(a),40)
        curve([(0,3,0),(1,29,0),(-7,60,0)],(23,5),(223,199,160),32,26)
        for j in range(-4,5):
            curve([(2*j,-32,0),(j,-39,0),(4*j,-43+j%3,0)],(1.6,.3),(164,114,64),9,8)
    elif i==8:
        oval((0,0,0),(40,39,39),(190,16,40),.94,n=106)
        curve([(0,24,0),(3,59,3),(37,68,0)],(3,1.3),(87,95,24),28,16)
        oval((34,53,0),(24,9,3),(59,122,30),.35,-.53,42)
    elif i==10:
        oval((-19,-6,-6),(46,21,18),(83,71,35),.52,-.30,56)
        oval((8,6,6),(26,23,20),(121,110,46),.64,n=56)
        for k in (-1,1):
            curve([(9+k*9,19,0),(k*19,61,0),(k*63,48,0)],(1.8,.4),(64,45,24))
            for j in range(3):
                x = (24+j*12)*k
                curve([(1,-6,9),(x,-5+j*18,16),(x,-35+j*8,5)],(3+j,1),(96,78,33),17,14)
                curve([(x,-35+j*8,5),(x,-42,5),(x+14*k,-39,4)],(1.6,.6),(78,55,28),12,8)
        oval((-32,6,9),(37,10,5),(157,134,61),.38,-.29,36)
    elif i==11:
        t = np.linspace(0,1,261)
        a = t*18.6
        r = 2+41*t
        p = np.stack((r*np.cos(a),r*np.sin(a),3*np.sin(a*3)),1)
        crust = np.sin(77*t)+np.cos(141*t)
        tube(p,9+.8*crust,np.array([222,137,48])*(1+.14*crust[:,None,None]),.42,30,.57)
    else:
        t = np.linspace(-1,1,121)
        r = 18.5*np.minimum(1,(1-abs(t))*6)**.45
        path = np.stack((67*t,22*t+5*t*t,t*0),1)
        char = np.maximum(0,np.cos(24*t+np.sin(10*t)))**5
        tube(path,r,np.array([155,75,37])*(1-.62*char[:,None,None]),.65,68,.76)
    return tuple(np.concatenate(group) for group in zip(*pieces))
