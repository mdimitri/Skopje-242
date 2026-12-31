"""Small, beat-clocked scenes at the sides of the cypher."""
import math
import numpy as np
import pyray as r
from dogart import COATS
from .street import rod, V, BLACK, STEEL, GOLD

INKS=((255,73,137,255),(59,247,233,255),(187,251,57,255),(255,134,42,255))


def spray(hand,x,z,floor,beat,hood):
    color=INKS[hood%4]
    tip=hand+np.array((0,-.09 if floor else .11,-.04))
    base=hand+np.array((0,.12 if floor else -.12,.01))
    rod(base,tip,.042,STEEL)
    rod(hand+(base-hand)*.74,hand+(tip-hand)*.65,.044,color)
    r.draw_sphere_ex(V(*tip),.031,6,8,BLACK)
    # A two-pass lightning tag. Leave the finished paint while the writer rests.
    phase=beat%8
    points=[(-.36,.18),(.05,.23),(-.14,-.04),(.33,.06),(-.18,-.21)]
    def mark(u,v):
        return np.array([x+u,.014,z-.52+v] if floor else [x+u,1.14+v,-4.795])
    for i,ink in enumerate((BLACK,color)):
        for j,(a,b) in enumerate(zip(points,points[1:])):
            u=min(1.,max(0.,phase*2-i*4-j))
            if u:
                start=mark(*a)
                end=mark(*b)
                shift=np.array((0,.026,0) if floor else (0,0,.026))*i
                rod(start+shift,start+shift+(end-start)*u,.044 if not i else .025,ink)
    if phase>=4:
        return
    j=int(phase*2)%4
    u=phase*2%1
    end=mark(*points[j])*(1-u)+mark(*points[j+1])*u
    for i in range(18):
        t=(beat*7+i*.618)%1
        p=tip+(end-tip)*t+.056*t*np.array([math.cos(i*13),math.sin(i*9),math.cos(i*7)])
        r.draw_sphere_ex(V(*p),.006+.012*t,4,4,(*color[:3],156))


def dog(hand,x,z,side,beat,hood):
    """Plant hind paws, lower the haunches, offer a paw, then heel."""
    fur,patch,ear,bib=[(*c,255) for c in COATS[hood%4]]
    phase=beat%8
    t=max(0.,min(1.,phase-1,6.6-phase))
    sit=t*t*(3-2*t)
    paw=max(0.,math.sin(math.pi*(phase-2.2)/2.6)) if 2.2<phase<4.8 else 0
    hip=.39-.205*sit
    chest=.43+.027*sit
    head=.62+.07*sit+.022*math.sin(beat*math.pi)
    def pt(a,b,c=0):
        return (x+side*a,b,z+c)
    def oval(a,b,c,w,h,d,color):
        r.rl_push_matrix()
        r.rl_translatef(*pt(a,b,c))
        r.rl_scalef(w,h,d)
        r.draw_sphere_ex((0,0,0),1.,8,12,color)
        r.rl_pop_matrix()
    oval(0,.01,0,.49,.008,.21,(15,13,24,110))
    oval(-.18,hip,0,.22,.16,.155,fur)
    oval(0,(hip+chest)/2,0,.31,.16,.155,fur)
    oval(.18,chest,0,.2,.22,.18,fur)
    oval(.301,chest,0,.094,.17,.12,bib)
    for k in (-1,1):
        d=k*.105
        lift=.24*paw if k==1 else 0.
        oval(-.19,hip-.06,d,.14,.15,.082,patch)
        rod(pt(-.23,hip-.06,d),pt(-.23+.14*sit,.06,d),.055,fur)
        oval(-.19+.14*sit,.047,d,.09,.047,.06,bib)
        elbow=pt(.14,.226+.08*lift,d)
        rod(pt(.17,chest,d),elbow,.064,fur)
        rod(elbow,pt(.2+lift,.06+lift,d),.043,fur)
        oval(.233+lift,.047+lift,d,.08,.046,.054,bib)
    rod(pt(.2,chest),pt(.277,head),.128,fur)
    rod(pt(.24,head-.117),pt(.259,head-.069),.144,INKS[hood%4])
    oval(.32,head,0,.18,.148,.165,fur)
    oval(.461,head-.035,0,.115,.084,.111,bib)
    oval(.56,head-.004,0,.043,.039,.068,BLACK)
    oval(.48,head-.102,0,.064,.035,.041,(240,107,113,255))
    for k in (-1,1):
        oval(.245,head+.092,k*.116,.073,.068,.071,ear)
        oval(.446,head+.037,k*.09,.024,.024,.023,BLACK)
        oval(.462,head+.047,k*.1,.008,.008,.008,r.WHITE)
    root=pt(-.31,hip+.04)
    wag=.19*math.sin(beat*8)
    mid=pt(-.49,hip+.1,wag*.53)
    rod(root,mid,.027,fur)
    rod(mid,pt(-.58,hip+.18,wag),.018,patch)
    collar=np.array(pt(.24,head-.047,.1))
    prev=collar
    for i in range(1,21):
        u=i/20
        nxt=collar+(hand-collar)*u-(0,.205*math.sin(math.pi*u),0)
        rod(prev,nxt,.014,STEEL if i%2 else BLACK)
        prev=nxt
