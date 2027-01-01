"""Small, beat-clocked scenes at the sides of the cypher."""
import math
import numpy as np
import pyray as r
from .street import rod, V, BLACK, STEEL

INKS=((255,73,137,255),(59,247,233,255),(187,251,57,255),(255,134,42,255))


# One continuous handstyle per pass. The last flick sweeps out of the mark.
_TAGS=(
    ((-35,-19),(-14,-16),(-31,18),(-10,6),(3,27),(10,9),(34,22),(19,-10),(-14,-16),(36,-19)),
    ((-36,4),(-16,10),(-7,24),(-1,5),(34,10),(10,-3),(22,-21),(-5,-9),(-26,-23),(-15,0),(-36,4)),
    ((-32,3),(-17,18),(1,6),(13,22),(27,22),(33,11),(26,0),(2,-21),(-32,3),(-17,6)),
    ((-34,12),(13,25),(-2,6),(33,12),(-16,-23),(-5,-3),(-27,-5),(-12,10)),
    ((-36,-6),(-16,17),(-21,-10),(4,24),(-3,-8),(23,19),(10,-19),(36,-5),(-25,-22)),
    ((-35,-8),(-9,21),(25,23),(17,11),(-4,14),(-25,-13),(-4,-21),(32,13),(2,0),(36,-6)),
)


def spray(hand,x,z,floor,beat,hood):
    import raylib as rl
    color=INKS[hood%4]
    points=_TAGS[(hood+hood//12)%len(_TAGS)]
    phase=beat%8
    # Stay on the street prop and just inside the concrete wing, clear of the mural's centre.
    origin=(x-.145,.005,z-.55) if floor else (x+.285,1.29,-4.811)
    scale=.010 if floor else .0076
    r.rl_push_matrix()
    r.rl_translatef(*origin)
    if floor:
        r.rl_rotatef(-90,1,0,0)
    r.rl_scalef(scale,scale,1.)
    rl.rlBegin(r.RL_TRIANGLES)

    def stroke(a,b,width,end_width,depth):
        x0,y0=a
        x1,y1=b
        dx,dy=x1-x0,y1-y0
        length=max(.001,math.hypot(dx,dy))
        u,v=-dy/length,dx/length
        p=(x0+u*width,y0+v*width)
        q=(x1-u*end_width,y1-v*end_width)
        vertex=rl.rlVertex3f
        vertex(*p,depth)
        vertex(x0-u*width,y0-v*width,depth)
        vertex(*q,depth)
        vertex(*p,depth)
        vertex(*q,depth)
        vertex(x1+u*end_width,y1+v*end_width,depth)

    def worn(j,a,b,w,tip,depth,progress=1.):
        # Keep bare patches fixed to the concrete as the nozzle travels past.
        seed=hood*31+j*19
        cut=.24+seed%47*.01
        resume=cut+.038+.013*(seed%4)
        dx,dy=b[0]-a[0],b[1]-a[1]
        def at(t):
            return a[0]+dx*t,a[1]+dy*t
        stroke(a,at(min(progress,cut)),w,w*(.48+.09*(seed%5)),depth)
        if progress>resume:
            stroke(at(resume),at(progress),w*(.76+.08*(seed%4)),tip,depth)

    # A scuffed keyline survives the loop. Each pass refreshes the fill or the shine.
    for j,((u,v),(s,t)) in enumerate(zip(points,points[1:])):
        rl.rlColor4ub(*BLACK[:3],181+(hood+17*j)%58)
        worn(j,(u-1,v-2),(s-1,t-2),6.,5.,0)
    for u,v in points[1::3]:
        stroke((u,v),(u,v-7-abs(u)%9),1.6,.45,0)
    accent=INKS[(hood+1)%4]
    rl.rlColor4ub(*accent[:3],198)
    worn(13,(-34,-28),(31,-21),1.2,2.4,.0008)
    for i in range(58):
        # Dense flecks collect at corners, with a much sparser outer halo.
        u,v=points[(i*7+hood)%len(points)]
        a=i*2.39+hood
        radius=6+(i*13%23)**2*.008
        u+=radius*math.cos(a)
        v+=radius*math.sin(a)
        rl.rlColor4ub(*(accent if i%3 else BLACK)[:3],68+(i*41)%135)
        stroke((u,v),(u+.6,v-1-i%3),.28+.21*(i%5),.09,.0008)
    for layer in range(2 if phase>=2 else 1):
        ink=(255,245,206,255) if layer else color
        progress=(phase*.5-layer)*(len(points)-1)
        for j,((u,v),(s,t)) in enumerate(zip(points,points[1:])):
            f=min(1.,progress-j)
            end=(u+(s-u)*f,v+(t-v)*f+layer*1.6)
            rl.rlColor4ub(*ink[:3],178+(hood*7+j*31)%72)
            worn(j,(u,v+layer*1.6),(s,t+layer*1.6),3.8 if not layer else 1.15,
                 2.5 if not layer else .15,.0016+layer*.0012,f)
            if f<1:
                break
    rl.rlEnd()
    r.rl_pop_matrix()

    # Aim the nozzle and the widening cone of mist at the wet edge.
    u,v=end
    target=np.array(origin)+((u*scale,0,-v*scale) if floor else (u*scale,v*scale,0))
    axis=np.array((0,-.88,-.47) if floor else (0,.97,-.24))
    tip=hand+axis*.105
    base=hand-axis*.105
    rod(base,tip,.038,BLACK)
    rod(base+axis*.01,tip-axis*.025,.039,color)
    rod(base,base+axis*.009,.041,STEEL)
    rod(tip-axis*.02,tip,.039,STEEL)
    rod(tip,tip+axis*.018,.017,BLACK)
    tip+=axis*.018
    if phase<4:
        for i in range(18):
            t=(beat*7+i*.618)%1
            p=tip+(target-tip)*t+.045*t*np.array([math.cos(i*13),0 if floor else math.sin(i*9),
                                                   math.sin(i*9) if floor else 0])
            r.draw_sphere_ex(V(*p),.004+.009*t,4,4,(*ink[:3],round(175-94*t)))
