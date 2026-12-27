"""Courtyard kitchen poses. Held objects follow the final skinned hand sockets."""
import math
import numpy as np
import characterart as art
import heromesh
from marketart import BOX, ROUND
from marketmoves import attach

SACK, EMPTY, TURN, PEEL, STIR, FILL, CAP, PICK, CARRY = range(9)
STEPS = 16
RED, GREEN, GOLD = (199,39,16), (74,111,30), (227,166,55)
WOOD, LINEN = (166,100,50), (244,222,174)


def frame(action, phase):
    return art.AJVAR_BASE + action*STEPS + min(STEPS-1, int(phase*STEPS))


def mesh(arch, code, tier, normals):
    action, step = divmod(code-art.AJVAR_BASE, STEPS)
    walking = action in (SACK, CARRY)
    frame_id = art.WALK_BASE + step if walking else 12
    index = art.DESIGNS[arch]
    bones = art._pose(index, tier, frame_id)
    angle = math.tau*step/STEPS
    s, c = math.sin(angle), math.cos(angle)
    lift = (1-c)*.5
    u = step/(STEPS-1)
    if action == PICK:
        lift = u*u*(3-2*u)

    def work(g, W):
        scale = W['head'][1][1]/1.32
        lean, twist = 8, 0
        if action in (SACK, EMPTY):
            lean += 14*lift if not walking else 0
            tip = lift if action == EMPTY else 0
            r, l = (-.15,.88+.33*tip,.34+.14*tip),(.15,.88+.11*tip,.34+.19*tip)
        elif action == TURN:
            lean, twist = 15+8*c, 12*s
            r, l = (-.12+.19*s,.94+.15*lift,.51+.09*c),(.23,.89,.16)
        elif action == PEEL:
            lean, twist = 12+4*s, -6*c
            r, l = (-.02-.19*lift,1.10-.13*lift,.39),(.09,1.07,.38)
        elif action == STIR:
            lean, twist = 11+6*c, 16*s
            r, l = (.11*s-.04,1.33+.05*c,.33+.09*c),(.14*s+.03,1.16+.05*c,.44+.1*c)
        elif action == FILL:
            lean, twist = 17+5*c, 14*c
            r, l = (-.14+.24*lift,1.13+.2*lift,.51-.20*lift),(.14,1.03,.31)
        elif action == CAP:
            lean, twist = 9+6*lift, 7*s
            r, l = (.04+.06*s,1.18+.1*lift,.37),(.06,1.02,.37)
        else:
            if walking:
                lift_arms = 1.
            else:
                lift_arms = lift
                lean = 30-22*lift
            h = .60+.29*lift_arms
            r, l = (-.20,h,.46-.11*lift_arms),(.20,h,.46-.11*lift_arms)
        pivot = W['torso'][1]
        bend = heromesh._rot(lean,twist,0)
        for name in ('torso','arm-1','arm1','head'):
            rot,pos = W[name]
            turn = heromesh._rot(lean+7,twist*1.35,3*s) if name=='head' else bend
            W[name] = turn@rot,pivot+bend@(pos-pivot)
        for side, target in (('-1',r),('1',l)):
            g.arm(W,side,np.array(target)*scale,(int(side),-.65,-.95))

    arrays, grip = heromesh.mesh(art._CAST[index][0],bones,frame_id,tier,.88*art.scale(arch),
                                  1,walking,False,normals,work_pose=work)
    right,left = np.array(grip[0]),np.array(grip[2])
    mid = (right+left)*.5
    parts = []

    def add(at, size, colour, shape=BOX):
        parts.append((at+shape*size,colour))

    def stick(a,b,width,colour):
        v = b-a
        across = np.cross(v,[0,0,1.])
        across *= width/max(.001,np.linalg.norm(across))
        parts.append((BOX@np.stack([across,v,np.cross(across,v)/np.linalg.norm(v)])+(a+b)*.5,colour))

    def jar(at):
        add(at,(.113,.15,.113),RED)
        add(at,(.117,.067,.117),LINEN)
        add(at+[0,.081,0],(.12,.018,.12),GOLD)

    if action in (SACK, EMPTY):
        tip = lift if action == EMPTY else 0
        bag = mid+[-.06*tip,-.14+.18*tip,0]
        add(bag,(.34,.37-.12*tip,.41),(185,137,79),ROUND)
        add(bag+[0,.03,0],(.348,.04,.418),RED,ROUND)
        for hand in (right,left):
            stick(hand,bag,.026,WOOD)
        for i in range(7):
            a = i*math.tau/7
            p = bag+[.09*math.cos(a)+.11*tip,.153-.11*tip,.13*math.sin(a)]
            add(p,(.09,.12,.08),RED,ROUND)
            add(p+[0,.06,0],(.017,.039,.017),GREEN)
    elif action == TURN:
        for side in (-1,1):
            stick(right,right+[.29,-.16,.038*side],.016,(183,184,177))
    elif action == PEEL:
        add(left,(.084,.07,.2),RED,ROUND)
        add(left+[0,0,.097],(.024,.022,.06),GREEN)
        add(right,(.055,.019,.045),(83,34,19),ROUND)
    elif action == STIR:
        blade = np.array([.88+.12*c,.82,.18*s])
        stick(right+.35*(right-left),left,.031,WOOD)
        stick(left,blade,.034,WOOD)
        stick(blade,blade+[.034,-.08,0],.073,WOOD)
    elif action in (FILL,CAP):
        jar(left)
        if action == FILL:
            bowl = right+[.27*(1-lift),-.11,0]
            stick(right,bowl,.017,(180,182,179))
            add(bowl,(.116,.065,.114),(154,156,154),ROUND)
            add(bowl+[0,.025,0],(.102,.026,.102),RED,ROUND)
            if lift>.88:
                stick(bowl,left+[0,.072,0],.022,RED)
        else:
            add(right,(.12,.021,.12),GOLD)
    else:
        add(mid-[0,.087,0],(.23,.035,.43),WOOD)
        for side in (-1,1):
            add(mid+[0,-.035,.206*side],(.23,.084,.024),WOOD)
        for i in (-1,0,1):
            jar(mid+[0,.006,i*.13])
    xyz = np.concatenate([p for p,_ in parts]).astype(np.float32)
    return attach(arrays,xyz,parts), None
