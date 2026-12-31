"""Portable rap meet-up. Coordinates in metres relative to the centre of the circle."""
import math
import random

import numpy as np
import pyray as r
import gl3d

V=r.Vector3
UP=V(0,1,0)
BLACK = (24,23,31,255)
GOLD = (255,190,65,255)
RED = (226,61,44,255)
STEEL = (154,161,165,255)


PAINT = [(199,67,46),(37,116,132),(222,155,48),(66,73,91),(136,68,107),(53,123,95)]

def details(block,hood):
    iron=(55,59,61)
    wood=(156,102,57)
    cream=(221,204,163)
    accent=PAINT[hood%6]
    for k in range(2):
        x=(-1 if k else 1)*3.58
        z=-1.98
        if hood==13:  # outdoor film projection
            for d in (-.33,.33):
                block(x+d,.79,z,.045,1.58,.05,iron)
            block(x,1.44,z,.88,.62,.18,iron)
            for d in (-.22,.22):
                block(x+d,1.91,z,.38,.38,.14,cream)
                block(x+d,1.91,z+.08,.13,.13,.045,iron)
            block(x,1.4,z+.18,.32,.32,.33,accent)
        elif hood==14:  # home and away columns
            block(x,.76,z,.08,1.52,.08,iron)
            block(x,1.62,z,.91,.69,.1,iron)
            for dx in (-.22,.22):
                for h in (1.39,1.86,1.62):
                    block(x+dx,h,z+.06,.27,.045,.02,accent)
                for side in (-1,1):
                    block(x+dx+side*.13,1.73,z+.06,.04,.22,.02,accent)
                    if k or dx>0 or side>0:
                        block(x+dx+side*.13,1.5,z+.06,.04,.22,.02,accent)
        elif hood==15:  # radio cabinet and aerial
            block(x,.62,z,.81,1.24,.63,wood)
            for j in range(10):
                block(x,.12+j*.077,z+.32,.72,.03,.035,iron)
            block(x,1.,z+.32,.62,.14,.04,cream)
            block(x-.1,1.,z+.35,.022,.15,.02,accent)
            block(x+.27,1.88,z,.025,1.28,.025,iron)
        elif hood==16:  # bolt rack
            block(x,.43,z,.84,.86,.54,wood)
            for j in range(5):
                block(x-.32+j*.16,1.22,z,.14,.73,.32,PAINT[(j+k)%6])
                block(x-.32+j*.16,1.36,z+.16,.135,.06,.02,cream)
        elif hood==17:  # tyre shop
            for i in range(3+k):
                for j in range(20):
                    a=j*math.tau/20
                    block(x+.31*math.sin(a),.105+.212*i,z+.31*math.cos(a),.144,.203,.144,iron)
            block(x,.45,z,.1,.9,.1,accent)
        elif hood==0:  # court
            block(x,1.25,z,.084,2.5,.084,iron)
            block(x,2.43,z,1.21,.77,.1,cream)
            block(x,2.29,z+.06,.57,.39,.04,accent)
            block(x,2.29,z+.09,.48,.31,.03,cream)
            for i in range(20):
                block(x+.22*math.cos(i*.314),2.13,z+.31+.22*math.sin(i*.314),.074,.039,.074,accent)
        elif hood in (1,5,7,10):
            # Textbooks, cafe tables, practice amps and barber mirrors.
            for dx in (-.34,.34):
                block(x+dx,.34,z,.055,.68,.44,iron)
            block(x,.70,z,.84,.06,.52,wood)
            if hood==1:
                for i in range(7):
                    block(x+.065*(i%3),.75+i*.055,z,.35,.055,.26,PAINT[i%6])
            if hood==5:
                for dx in (-.24,.24):
                    block(x+dx,.78,z,.12,.1,.12,cream)
                    block(x+dx,.833,z,.10,.01,.10,iron)
                block(x,1.46,z,.05,1.46,.05,iron)
                for i in range(9):
                    block(x+(i-4)*.26,2.28-.055*abs(i-4),z,.27,.11,1.98,cream if i%2 else accent)
            if hood==7:
                block(x,1.07,z,.78,.68,.45,iron)
                for i in range(14):
                    block(x,.8+.037*i,z+.23,.71,.014,.02,(106,96,79))
            if hood==10:
                block(x,1.24,z,.77,1.01,.1,wood)
                block(x,1.24,z+.06,.66,.9,.03,(103,148,171),True)
                for i in range(14):
                    block(x+.49,.78+i*.077,z,.11,.08,.11,cream if i%2 else PAINT[0])
        elif hood in (2,4,8,12):  # market, mineral bottles, newsstand, peppers
            for i in range(3):
                block(x,.17+.34*i,z,.81,.31,.57,wood if hood!=4 else accent)
                for j in range(3):
                    block(x,.08+.34*i+.09*j,z+.29,.74,.02,.02,iron)
            for i in range(5):
                for j in range(3):
                    hgt=(.13,.34,.06,.17)[(2,4,8,12).index(hood)]
                    block(x+(i-2)*.145,1.01+hgt/2,z+(j-1)*.16,.124,hgt,.127,
                          {2:(235,166,45),4:(67,144,167),8:cream,12:(195,47,25)}[hood])
        elif hood==3:
            for i in range(5):
                block(x,.13+i*.25,z,.68,.055,.62,iron)
                block(x,.24+i*.25,z,.11,.19,.61,(145,71,41))
        elif hood==6:
            block(x,1.01,z,.086,2.02,.087,iron)
            block(x,1.74,z,.65,.72,.08,PAINT[1])
            block(x,1.74,z+.05,.51,.56,.05,cream)
            for i in range(5):
                block(x,1.54+i*.09,z+.09,.36,.038,.03,iron)
        elif hood==9:
            for dx in (-.53,.53):
                block(x+dx,.91,z,.062,1.82,.06,iron)
            for i in range(12):
                block(x-.49+i*.09,.91,z,.018,1.82,.02,iron)
                block(x,.07+i*.15,z,1.05,.021,.022,iron)
        else:
            for dx in (-.4,0,.4):
                for d in (-.18,.18):
                    block(x+dx,.34,z+d,.04,.68,.04,iron)
                block(x+dx,.68,z,.04,.04,.4,accent)


def unit_box():
    corners = np.array([(x,y,z) for x in (-1,1) for y in (-1,1) for z in (-1,1)])
    faces = np.array([[0,1,3,2],[4,6,7,5],[0,4,5,1],[2,3,7,6],[0,2,6,4],[1,5,7,3]])
    tri = corners[faces[:,[0,1,2,0,2,3]]].reshape(-1,3)*.5
    normals = np.repeat(np.vstack((-np.eye(3),np.eye(3)))[[0,3,1,4,2,5]],6,axis=0)
    return tri,normals


def furniture(block,hood):
    rng=random.Random(137+hood)
    for x,z in [(-2.45,-1.38),(2.45,-1.38)]:
        for i in range(5):
            block(x,.415,z+i*.109-.22,2.12,.068,.098,(132+i*6,75+i*5,36))
        for dx in (-.81,.81):
            block(x+dx,.20,z,.14,.40,.48,(58,60,57))
            block(x+dx,.60,z-.29,.06,.87,.07,(45,50,53))
        for k in range(3):
            block(x,.68+k*.14,z-.29,2.1,.118,.055,(152,86,42))
    block(0,.37,-2.58,1.54,.74,.72,(135,126,116))
    # Recessed fasteners, lost paint and small stickers on the concrete plinth.
    for side in (-1,1):
        for dx in (-.81,.81):
            for k in range(3):
                block(2.45*side+dx,.68+k*.14,-1.638,.023,.023,.009,(58,55,50))
        for _ in range(24):
            block(2.45*side+rng.uniform(-1,1),.68+rng.randrange(3)*.14+rng.uniform(-.041,.041),
                  -1.641,rng.uniform(.012,.07),.01,.006,rng.choice(((95,57,38),(195,154,92))))
    for _ in range(38):
        block(rng.uniform(-.71,.71),rng.uniform(.02,.69),-2.217,rng.uniform(.01,.08),
              rng.uniform(.007,.032),.008,rng.choice(((84,79,75),(159,151,136))))
    for j in range(3):
        x=-.49+j*.36
        y=.41+.088*math.sin(hood+j)
        block(x,y,-2.208,.26,.117,.012,(GOLD,RED,STEEL)[(hood+j)%3][:3])
        for k in range(3):
            block(x-.07+k*.062,y,-2.199,.035,.071,.009,BLACK[:3])


def rod(a,b,width,color):
    r.draw_cylinder_ex(V(*a),V(*b),width,width,16,color)


def deck(beat,clock):
    pulse=(1-clock%1)**4
    r.draw_cube((0,.795,-2.58),1.25,.105,.62,BLACK)
    for x in (-.325,.325):
        rod((x,.84,-2.58),(x,.871,-2.58),.257,STEEL)
        rod((x,.871,-2.58),(x,.88,-2.58),.239,(13,12,18,255))
        rod((x,.88,-2.58),(x,.884,-2.58),.072,RED if x<0 else GOLD)
        angle=beat*2.2 if x>0 else 1.8*math.sin(beat*math.tau)
        rod((x,.885,-2.58),(x+.19*math.cos(angle),.885,-2.58+.19*math.sin(angle)),.005,r.WHITE)
        rod((x+.18,.92,-2.8),(x+.12,.9,-2.52),.013,STEEL)
        r.draw_cube((x*3,.32,-2.63),.42,.64,.42,BLACK)
        for y,radius in ((.22,.16),(.49,.08)):
            rod((x*3,y,-2.43),(x*3,y,-2.407),radius,STEEL)
            front=-2.39+.045*pulse
            rod((x*3,y,-2.407),(x*3,y,front),radius*.86,BLACK)
            rod((x*3,y,front),(x*3,y,front+.01),radius*(.21+.3*pulse),GOLD)
            for phase in (clock%1,(clock+.5)%1):
                r.draw_circle_3d((x*3,y,front+.02+.2*phase),radius*(1+phase*.75),
                                 UP,0,(87,255,215,round(244*(1-phase))))
    for i in range(8):
        r.draw_cube((0,.862,-2.78+i*.055),.071,.024,.038,GOLD if i<4+3*math.sin(beat*6.28) else STEEL)


def build(hood,stage=None):
    """Upload the small street prop without the rehearsal's buildings, vehicles or cast."""
    cube,normals=unit_box()
    points=[]
    colors=[]
    def block(x,y,z,w,h,d,color,glass=False):
        points.append(cube*(w,h,d)+(x,y,z))
        colors.append((*color,180 if stage and not glass else 255))
    block(0,-.135,-.54,8.35,.27,6.12,(116,111,101))
    furniture(block,hood)
    details(block,hood)
    pos=np.concatenate(points)
    normal=np.tile(normals,(len(points),1))
    model=gl3d.make_model(pos,pos[:,[0,1]],np.repeat(colors,36,axis=0),normal)
    if stage:
        gl3d.set_texture(model,stage.stencil.texture)
        model.materials[0].shader=stage.shader
        return model
    return gl3d.object_detail(model,'wood',hood%4,courtyard=True)


def draw(model,at,angle,beat):
    """Caller owns the uploaded model and placement. Angle follows city radians."""
    r.rl_push_matrix()
    try:
        r.rl_translatef(*at)
        r.rl_rotatef(-math.degrees(angle),0,1,0)
        r.draw_model(model,(0,0,0),1,r.WHITE)
        deck(beat,beat)
    finally:
        r.rl_pop_matrix()
