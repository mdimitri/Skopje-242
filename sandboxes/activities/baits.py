"""Twelve reluctant volunteers. Order also defines the two rows in the bait box."""
from pathlib import Path
import math
import random

import numpy as np
import pyray as rl

from .workbench import ball, cylinder, cube, hint, box, DARK, ICE, MILK, INK, STEEL

# Relative preferences for chub, barbel, carp, crucian, then attraction time,
# seconds before wash-off in current, and seconds available to set the hook.
PROFILES = (
    ((10,2,2,6), .82,11,1.55), ((4,12,3,3), .87,20,1.33), ((2,2,13,6),1.06,36,1.95),
    ((5,11,2,1), .92,14,1.74), ((1,2,6,12),1.12,26,2.1), ((3,2,7,9),.77,10,1.65),
    ((9,8,2,1), 1.04,23,1.56), ((2,9,10,1),1.25,32,1.87), ((15,1,1,2),1.11,21,1.27),
    ((7,2,2,10), .73,9,1.46), ((13,5,1,2),.69,16,1.08), ((4,5,9,6),.85,12,1.84),
)
LINES = {}
for group in Path(__file__).with_name("bait_lines.txt").read_text(encoding="utf-8").strip().split("\n\n"):
    heading,*rows = group.splitlines()
    LINES[heading[1:-1]] = tuple(row.split("|") for row in rows)
NAMES = tuple(LINES)
PICK,IDLE,DUNK,NIBBLE,ESCAPE,WIN = range(6)
COLORS = ((252,205,127),(242,134,116),(255,199,49),(246,233,193),(144,193,68),(239,210,171),
          (207,107,99),(238,219,196),(195,38,61),(248,183,52),(145,168,67),(232,152,61))


def timing(i,wait,distance,still,rain):
    _,speed,life,window = PROFILES[i]
    # Longer casts soak soft bait. A quiet bay is kinder than rain-fed current.
    life *= (1.35 if still else 1.)/(1.+.42*rain)
    life -= max(0.,distance-16.)*.086
    return wait*speed,life,window


def body(i):
    """Rounded food silhouettes. Keep the crumbs, ridges and skin attached as the hook swings."""
    a,b = np.meshgrid(np.linspace(0,math.tau,81),np.linspace(-math.pi/2,math.pi/2,73))
    def rounded(u):
        return np.sign(u)*np.abs(u)**power
    power = (.36,.94,.55,.29,1.,.83,.92,.78,1.,.27,.86,.61)[i]
    x = rounded(np.sin(a)*np.cos(b))
    y = rounded(np.sin(b))
    z = rounded(np.cos(a)*np.cos(b))
    r = np.hypot(x,y)
    grain = np.random.default_rng(242+i).normal(size=x.shape)
    grain[:,-1] = grain[:,0]
    grain[[0,-1]] = 0.
    shade = 1.+.025*grain
    if i==0:
        shade -= .41*(np.maximum(abs(x),abs(y))>.79)
        x *= .94+.27*np.exp(-((y-.61)*4)**2)
        y += .1*(1-x*x)
    elif i==2:
        x *= .88+.28*y
        shade += .15*y
    elif i==3:
        for u,v in ((-.62,-.52),(.72,.61),(.27,.79),(.47,-.74),(-.86,.34)):
            pit = np.exp(-65*((x-u)**2+(y-v)**2))
            z -= .16*pit
            shade -= .56*pit
    elif i==6:
        shade -= .32*(r>.88)
        z = np.tanh(4*z)*.55
    elif i==7:
        ribs = np.cos(8*a)*np.cos(b)
        x *= 1+.105*ribs
        z *= 1+.105*ribs
        shade += .16*ribs
        x *= 1.-.33*y
    elif i==8:
        y -= .24*np.maximum(0,y)**8
    elif i==9:
        seam = np.exp(-110*(abs(x)-.33)**2)
        z -= .42*seam
        y *= .8+.24*np.exp(-18*x*x)-.15*seam
        shade -= .52*seam
        shade -= .16*(abs(y)>.88)
    elif i==10:
        shade += .13*np.cos(13*y)
        x *= .92+.15*y
    elif i==11:
        crust = np.sin(28*r-2*np.arctan2(y,x))
        shade += .18*crust
        z += .095*crust
    rough = .004 if i in (0,3,5,11) else .001
    xyz = np.stack((x*37,y*(46 if i==9 else 36),z*35),-1)*(1+rough*grain[:,:,None])
    color = np.empty((*x.shape,4),np.uint8)
    color[:,:,:3] = np.clip(shade[:,:,None]*COLORS[i],0,255)
    color[:,:,3] = 255
    v = np.arange(x.size).reshape(x.shape)[:-1,:-1].ravel()
    ids = (v[:,None]+[0,1,81,81,1,82]).ravel()
    return xyz.reshape(-1,3)[ids],np.zeros((len(ids),2)),color.reshape(-1,4)[ids]


class Mascot:
    def __init__(self,seed):
        self.rng = random.Random(seed+147)
        self.models = {}
        self.decks = {}
        self.until = 0.
        self.event = PICK
        self.name = None

    def speak(self,g,event):
        self.event = event
        self.name = NAMES[g.bait]
        deck = self.decks.setdefault((self.name,event),[])
        if not deck:
            deck.extend(LINES[self.name][event])
            self.rng.shuffle(deck)
        self.msg = deck.pop()
        self.until = g.time+3.1

    def bubble(self,g):
        if g.time<self.until and not g.leave and g.state not in ("load","flight"):
            hint(623,178,self.name+"   «"+self.msg+"»",MILK,711)

    def draw(self,g):
        # A close-up of what's on the hook, kept clear of the actual float.
        if g.state!="aim" and g.time>self.until:
            return
        i,t = g.bait,g.time
        talk = t<self.until
        event = self.event if talk else IDLE
        beat = math.sin(5*t)
        x,y = 202+9*math.sin(1.7*t),523+5*beat
        c = (*COLORS[i],255)
        rim = tuple(int(a*.59) for a in c[:3])+(255,)
        z = 215
        cylinder((x,640,z),(x,y+31,z),1.1,MILK)
        cylinder((x,y+35,z),(x,y-35,z),3,INK)
        last = (x,y-35,z)
        for j in range(1,13):
            a = math.pi*j/12
            at = (x+21*(1-math.cos(a)),y-35-16*math.sin(a),z)
            cylinder(last,at,2.1,STEEL)
            last = at
        cylinder(last,(x+39,y-16,z),2.2,STEEL,.2)
        if i not in self.models:
            self.models[i] = g.model(body(i))
        rl.draw_model_ex(self.models[i],(x,y,z),(0,1,0),beat*4,(1.,1.,1.),rl.WHITE)
        if i==1:
            for n in range(10):
                u = x-64+n*7
                v = y-23+19*math.cos(3*t+n*.53)
                ball(u,v,z-2*n,16-n*.5,c if n%2 else rim)
        elif i==9:
            for n in (-1,1):
                cube(x+32*n,y+5+9*math.sin(t+n*2),z,19,99,25,c)
                cube(x+32*n,y+54+9*math.sin(t+n*2),z,19,4,26,rim)
        elif i==6:
            for n in range(13):
                ball(x+29*math.cos(n*.48),y+29*math.sin(n*.48),z+19,2.5,MILK)
        else:
            if i in (4,8):
                cylinder((x,y+24,z),(x+18,y+66+beat*3,z),3,(76,104,34,255))
                ball(x+11,y+57,z,10,(125,156,62,255))
            elif i==7:
                cylinder((x,y+16,z),(x-8,y+56,z),29,c,3)
                for k in (-1,1):
                    ball(x+23*k,y-6,z-8,20,c)
            elif i==10:
                for k in (-1,1):
                    cylinder((x+k*9,y+19,z),(x+k*31,y+60+6*beat,z),2,INK)
                    cylinder((x+k*24,y-12,z),(x+k*49,y+12,z),4,rim)
                    cylinder((x+k*49,y+12,z),(x+k*58,y-36+5*beat,z),3,rim)
            if i==5:
                for k in range(6):
                    ball(x+24*math.cos(k),y+21*math.sin(k),z,15,c)
        for k in (-1,1):
            u = x+k*14
            if (t*1.3)%4<.16:
                cylinder((u-7,y+6,z+47),(u+7,y+6,z+47),2,INK)
            else:
                ball(u,y+7,z+39,10,MILK)
                ball(u+2*beat,y+6,z+48,6,INK)
                ball(u+2*beat+1,y+9,z+54,2,MILK)
            lift = -3 if event==NIBBLE else 6 if event in (DUNK,ESCAPE) else 2+3*k*beat
            cylinder((u-7*k,y+20+lift,z+43),(u+7*k,y+21,z+43),1.6,INK)
            ball(u+k*7,y-6,z+39,4,(238,126,97,255))
        if talk:
            ball(x,y-10,z+45,5+2*math.sin(23*t),INK)
            ball(x,y-12,z+49,2.6,(238,129,122,255))
        else:
            for k in (-1,1):
                cylinder((x,y-9,z+45),(x+7*k,y-12,z+45),1.6,INK)


def tray(g,ui,fish):
    preview = g.bait
    for i,name in enumerate(NAMES):
        x,y = 63+i%6*193,527+i//6*53
        if ui.hit(x,y,184,47):
            preview = i
        if ui.button(x,y,184,47,name,(164,66,34,255) if g.bait==i else DARK):
            g.bait = i
            g.idle_at = g.time+10
            g.mascot.speak(g,PICK)
        box(x+9,y+13,11,21,(*COLORS[i],255))
    weights,speed,_,window = PROFILES[preview]
    _,life,_ = timing(preview,10,18,g.still,g.rain)
    target = fish[weights.index(max(weights))]
    pace = "брза" if speed<.85 else "бавна" if speed>1.05 else "средна"
    hint(640,482,f"{NAMES[preview]}   •   {target}   •   {pace} мамка   •   трае околу {life:.0f} с   •   крени за {window:.1f} с",ICE,729)
