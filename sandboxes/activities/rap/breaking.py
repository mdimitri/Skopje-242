"""Four-count power moves on the same articulated street rigs as the MCs."""
from functools import lru_cache
import math

import numpy as np
import heromesh as h


POWER=('Headspin','Pike freeze','Windmill','Scissor handstand',
       '1990','Cartwheel','Back tuck','Butterfly twist','Sole check')


def ease(t):
    t=min(1.,max(0.,t))
    return t*t*(3-2*t)


@lru_cache(maxsize=None)
def contacts(key,tier):
    # Include the sides of shoes, hats and hair as potential floor supports.
    m=h.model(key,tier)
    g=h.rig(key)
    result=[]
    for bone in ('head','hand1','hand-1','foot1','foot-1'):
        points=m.pos[m.body & (m.weight[:,h.BONES.index(bone)]>.5)]
        result.append((bone,(points-g.J[bone])@g.rest[bone]))
    return result


def ground(key,tier,W,turn):
    up=turn[1]
    y=min((points@(up@W[b][0])).min()+up@W[b][1] for b,points in contacts(key,tier))
    return min(y,up@W['pelvis'][1]-.16,
               *(up@W[b][1]-.10 for b in ('arm1','arm-1','calf1','calf-1')))


def power(g,move,t,sign):
    """Load, kick up, hit the accent, absorb the landing. Work around the hips."""
    edge=min(t,4-t)
    load=ease(edge/.55)
    up=ease((edge-.34)/.98)
    drive=ease((t-.97)/2.06)
    swing=math.sin(math.tau*drive)
    jump=move in ('Back tuck','Butterfly twist')
    if jump:
        # Extend before take-off. Tucking too early pulls the feet off the
        # ground while floor correction is still holding the hips down.
        load=ease(edge/1.05)
        up=ease((edge-1.30)/.44)
    crouch=load-ease((edge-1.01)/.29) if jump else load-up
    torso=18*(1-load)+42*crouch
    neck=4*(1-load)
    roll=pitch=spin=air=0.
    if move=='Windmill':
        pitch=-119*up
        spin=720*drive
        neck+=67*up
    elif jump:
        flight=min(1.,max(0.,(t-1.3)/1.4))
        air=4*flight*(1-flight)*.92
        if move=='Back tuck':
            pitch=-360*ease(flight)
            torso+=30*up
            neck+=16*up
        else:
            roll=360*ease(flight)
            pitch=58*up
            spin=360*ease(flight)
    else:
        roll=180*up
        if move=='Cartwheel':
            roll=360*ease((t-.5)/3)
        if move=='Sole check' and t>2:
            roll=360-roll
        if move=='Headspin':
            spin=1080*drive
        elif move=='1990':
            spin=720*drive
        elif move=='Pike freeze':
            pitch=-21*up
        if move in ('Scissor handstand','1990','Cartwheel','Sole check'):
            neck+=77*up
            roll+=up*(14 if move=='1990' else 0)
    tilt=h._rot(0,spin*sign)@h._rot(pitch,0,roll*sign)
    pose={b:np.eye(3) for b in h.BONES}
    pose['torso']=h._rot(torso,0,3*(1-load))
    pose['head']=h._rot(neck)
    root=np.array([0.,-.025-.21*crouch,0.])
    W=g.fk(pose,root)
    for side in ('-1','1'):
        a=int(side)
        lead=a*sign
        leg=g.shin+g.thigh
        spread=.42
        reach=.16
        down=.83
        palm=[a*.285,1.72,.02]
        if move=='Headspin':
            spread=.58+.32*lead*swing
            down=.70-.41*lead*swing
            palm=[a*.68,1.14,.20]
        elif move=='Windmill':
            spread=.68+.25*lead*swing
            down=.17-.31*lead*swing
            reach=.75
            palm=[a*.62,1.21,.04]
        elif move=='Pike freeze':
            spread=.21
            reach=.92 if lead>0 else .13
            down=-.09 if lead>0 else .98
        elif move=='Scissor handstand':
            reach=lead*.79*math.sin(math.tau*drive*1.5)
            down=.91-abs(reach)*.65
        elif move=='1990':
            if lead<0:
                palm=[a*.63,1.02,.16]
                down,reach=.38,.24
            spread=.27
        elif move in ('Cartwheel','Sole check'):
            spread,down,reach=.95,.29,.02
            if move=='Sole check' and lead<0:
                spread,down=.16,.98
        elif move=='Back tuck':
            spread,down,reach=.13,.04,.32
            palm=[a*.22,.68,.38]
        else:
            spread,down,reach=.85,.25,lead*.4
            palm=[a*.64,1.13,.11]
        ankle=W['thigh'+side][1]+leg*np.array([a*spread,-down,reach])
        foot=np.array([a*.16,.113,.035*lead*crouch])*(1-up)+up*ankle
        high=np.array([a*.43,1.02,.23])
        brace=np.array([a*.37,.37,.45])
        hand=high*(1-crouch-up)+brace*crouch+np.array(palm)*up
        # Reach past the head on the way over. Change support hands on exit.
        if roll and not jump:
            plant=max(0.,-lead*math.sin(math.radians(roll)))**2
            hand=hand*(1-plant)+(W['arm'+side][1]-tilt[1]*g.reach)*plant
        g.leg(W,side,foot)
        g.arm(W,side,hand)
        W['foot'+side]=(h._rot(-24*up,12*a,18*a*spread*up),W['foot'+side][1])
    return W,tilt,air


def meet(g,W,turn,displacement,sign,count,x):
    # Solve both ankles onto the same horizontal line regardless of leg length.
    # Roll the shoes sole to sole, then unwind the pose in reverse.
    edge=min(count,4-count)
    side=str(sign)
    shoe='foot'+side
    lock=ease((edge-.97)/.38)
    if lock:
        hip=W['thigh'+side][1]
        dy=turn[1]@hip+displacement[1]-1.16
        reach=math.sqrt(max(0.,(.98*(g.thigh+g.shin))**2-dy*dy))
        goal=hip+np.array([sign*reach,dy,.03])
        g.leg(W,side,goal*lock+(1-lock)*W[shoe][1])
        W[shoe]=(h._rot(-24*(1-lock),12*sign*(1-lock),sign*(17.1+72.9*lock)),W[shoe][1])
    dx=turn[0]@(W[shoe][1]-W['pelvis'][1])
    displacement[0]+=(-sign*g.soles[0][1]-dx-x)*ease((edge-.2)/1.58)
