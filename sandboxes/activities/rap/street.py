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


def build(hood):
    """Upload the small street prop without the rehearsal's buildings, vehicles or cast."""
    cube,normals=unit_box()
    points=[]
    colors=[]
    def block(x,y,z,w,h,d,color):
        points.append(cube*(w,h,d)+(x,y,z))
        colors.append((*color,255))
    furniture(block,hood)
    pos=np.concatenate(points)
    normal=np.tile(normals,(len(points),1))
    model=gl3d.make_model(pos,pos[:,[0,1]],np.repeat(colors,36,axis=0),normal)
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
