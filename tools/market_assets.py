"""Generate the installed Ultra market GLBs, including stall positions for the crowd."""
import hashlib
import json
import math
from pathlib import Path
import random

import numpy as np
from PIL import ImageFont

from market_sites import layout, read
from wash_assets import encode, geo
from world import World

GREEN, WHITE, STEEL = (31,101,70), (238,233,212), (161,169,164)
WOOD, INK = (174,118,69), (45,48,53)
FRUIT = [(205,47,30),(148,184,49),(252,137,19),(225,185,69),(90,146,52),(113,51,80)]
# Frame, counter, roof, ridge rise, skylight width.
STYLE = {
    "zelen": (GREEN,(83,127,80),(109,123,98),.32,1.5),
    "bit": (GREEN,(40,97,153),(118,113,102),.16,.85),
    "bunjakovec": (GREEN,WHITE,(153,165,161),.22,.55),
    "taftalidze": (STEEL,(47,66,78),(82,93,105),.6,0),
    "biser": ((109,79,42),WOOD,(203,137,69),.38,.65),
    "avtokomanda": ((122,42,38),GREEN,(177,65,58),.45,.45),
    "gjorce": (GREEN,(82,157,94),(140,154,147),.34,1.6),
    "cair": (WHITE,GREEN,(185,191,187),.04,0),
    "butel": ((52,78,90),(57,119,107),(116,137,142),.52,.8),
    "flowers": (INK,WOOD,(95,128,126),.23,1.4),
    "sp": (STEEL,GREEN,(124,151,134),.23,.7),
    "rasadnik": (GREEN,(30,85,58),(168,172,160),.19,1.1),
    "carsija": (WOOD,(89,54,36),(125,60,37),.48,0),
}


def market(key, label, rows, terrain, base, cargo):
    rng = random.Random(key)
    frame,counter,roof,rise,gap = STYLE.get(key,(STEEL,WOOD,(184,64,46),0,0))
    faces = []
    ox,oz = rows[0][:2]

    def quad(points,col,mat=0,lit=0):
        faces.append((points,col,mat,lit))

    def box(x,y,z,w,h,d,col,mat=0,lit=0):
        a,b,l,r,t = x-w/2,x+w/2,z-d/2,z+d/2,y+h
        for u,v,i,j in ((a,l,a,r),(a,r,b,r),(b,r,b,l),(b,l,a,l)):
            quad(((u,y,v),(i,y,j),(i,t,j),(u,t,v)),col,mat,lit)
        quad(((a,t,l),(a,t,r),(b,t,r),(b,t,l)),col,mat,lit)
        quad(((a,y,l),(b,y,l),(b,y,r),(a,y,r)),col,mat,lit)

    def bulb(x,y,z,r,col,stretch=1):
        # Tapered profile with a flat crown, shared by fruit, pots and copperware.
        ring = [(math.cos(i*math.tau/6),math.sin(i*math.tau/6)) for i in range(6)]
        def point(i,f,h):
            u,v = ring[i%6]
            return x+u*r*f,y+h*r*stretch,z+v*r*f
        for i in range(6):
            quad((point(i,1,0),point(i,.54,.8),point(i+1,.54,.8),point(i+1,1,0)),col)
            quad((point(i,.7,-.75),point(i,1,0),point(i+1,1,0),point(i+1,.7,-.75)),col)
        for i in (0,3):
            quad(tuple(point(i+j,.54,.8) for j in (3,2,1,0)),col)

    def sign(x,h,side,text,dy=.34):
        color,letters = (GREEN,WHITE) if key=="cair" else (WHITE,GREEN)
        font = ImageFont.truetype("assets/fonts/DejaVuSans-Bold.ttf",19)
        mask = font.getmask(text)
        w,d = mask.size
        pixels = np.array(mask).reshape(d,w)>110
        k = min(4.35/w,(.235 if key=="cair" else .49)/d)
        for j,line in enumerate(pixels):
            for l,r in np.flatnonzero(np.diff(np.r_[False,line,False])).reshape(-1,2):
                box(x+side*.09,h+dy+(d/2-j)*k,side*(w-l-r)*k/2,.025,k*1.01,k*(r-l),letters)

    def wares(x,z,y,side,i):
        for j in range(3):
            u = x+(j-1)*.76
            col = FRUIT[(i+j+seed)%len(FRUIT)]
            if key == "flowers":
                for m in (-1,1):
                    v = u+.17*m
                    bulb(v,y+.13,z,.16,(104,68,51),1.2)
                    for n in range(6):
                        dx,dz = .114*math.cos(n),.114*math.sin(n)
                        box(v+dx,y+.19,z+dz,.018,.32,.018,GREEN)
                        bulb(v+dx,y+.51+rng.uniform(-.04,.04),z+dz,.072,
                             [(211,43,69),WHITE,(238,153,179),(246,193,44)][(i+j)%4])
                continue
            if key=="carsija":
                for m in (-1,1):
                    v = u+.17*m
                    bulb(v,y+.12,z,.15,(181,99,49),1.2)
                    bulb(v,y+.25,z,.09,(229,156,76),.7)
                    box(v,y+.3,z,.04,.05,.04,INK)
                continue
            crate = rng.choice([WOOD,INK,(42,93,60),(187,53,35)])
            box(u,y,z,.72,.08,.72,crate)
            for m in (-1,1):
                for dy in (.07,.145):
                    box(u,y+dy,z+.35*m,.72,.052,.025,crate)
                    box(u+.35*m,y+dy,z,.024,.052,.7,crate)
            for a in range(4):
                for b in range(3):
                    rgb = tuple(max(0,min(255,c+rng.randint(-14,14))) for c in col)
                    bulb(u+(a-1.5)*.156,y+.176+.04*(b==1),z+(b-1)*.185,.084,rgb,1.08)
            if j==1:
                box(u,y+.1,z+side*.24,.017,.32,.018,WOOD)
                box(u,y+.34,z+side*.24,.27,.15,.015,(252,222,128))
                for m in (-1,1):
                    for digit in ("abcdef" if m>0 else rng.choice(("abcdg","acdfg","abcdefg"))):
                        idx = "abcdefg".index(digit)
                        box(u+.051*m+(.0,.034,.034,0,-.034,-.034,0)[idx],
                            y+.405+(.05,.025,-.025,-.05,-.025,.025,0)[idx],
                            z+side*.251,.065 if idx%3==0 else .012,.012 if idx%3==0 else .05,.006,INK)

    def place(start,cx,cz,a):
        c,s = math.cos(a),math.sin(a)
        for i in range(start,len(faces)):
            pts,col,mat,lit = faces[i]
            faces[i] = ([(cx-ox+c*x-s*z,y,cz-oz+s*x+c*z) for x,y,z in pts],col,mat,lit)

    def stack(x,y,z,levels):
        for k in range(levels):
            paint = rng.choice([WOOD,(41,98,68),(178,54,38),(46,76,108),(219,162,52)])
            h = y+.27*k
            box(x,h,z,.65,.045,.48,paint)
            for side in (-1,1):
                for dy in (.06,.15,.23):
                    box(x,h+dy,z+.23*side,.65,.055,.025,paint)
                    box(x+.31*side,h+dy,z,.024,.055,.48,paint)
                for m in (-1,1):
                    box(x+.3*m,h,z+.21*side,.04,.27,.04,paint)
        col = rng.choice(FRUIT)
        for j in range(4):
            for m in range(3):
                bulb(x+(j-1.5)*.138,h+.245+rng.uniform(-.02,.02),z+(m-1)*.139,.074,col)

    def wheel(x,y,z,r):
        for radius,depth,paint in ((r,.16,INK),(r*.62,.175,STEEL),(r*.23,.188,INK)):
            def rim(j,side):
                angle = math.tau*j/16
                return (x+radius*math.cos(angle),y+radius*math.sin(angle),z+side*depth/2)
            for j in range(16):
                quad((rim(j,-1),rim(j+1,-1),rim(j+1,1),rim(j,1)),paint)
            for j in range(1,8):
                for side in (-1,1):
                    quad(tuple(rim(m*side,side) for m in (0,2*j-1,2*j,2*j+1)),paint)

    def pickup(y):
        paint = rng.choice([WHITE,(51,103,127),(173,52,36),(206,182,117)])
        box(0,y+.34,0,4.7,.32,1.77,paint,1)
        box(1.34,y+.64,0,2.01,.48,1.8,paint,1)
        box(1.05,y+1.12,0,1.32,.68,1.76,(49,71,79),2)
        box(1.05,y+1.8,0,1.49,.1,1.89,paint,1)
        box(2.36,y+.63,0,.03,.35,1.32,INK)
        for j in range(5):
            box(2.38,y+.65+.066*j,0,.04,.017,1.18,STEEL,1)
        box(-.99,y+.65,0,2.68,.06,1.81,WOOD)
        box(-2.51,y+.62,0,.43,.075,1.8,paint,1)
        for side in (-1,1):
            box(2.39*side,y+.37,0,.115,.14,1.88,INK)
            box(-1,y+.69,.88*side,2.7,.43,.074,paint,1)
            box(-1,y+1.12,.88*side,2.7,.045,.085,STEEL,1)
            box(2.36,y+.8,.7*side,.065,.185,.34,WHITE,2)
            box(-2.37,y+.52,.74*side,.057,.12,.26,(199,42,18),2)
            for u in (.4,1.66):
                box(u,y+1.04,.855*side,.103,.78,.093,paint)
            box(1.6,y+1.28,.97*side,.17,.13,.22,INK)
            box(.64,y+.98,.914*side,.21,.043,.045,INK)
            box(1.07,y+.56,.91*side,1.19,.04,.03,STEEL)
            for u in (-1.6,1.6):
                wheel(u,y+.345,.91*side,.35)
        for i in range(4):
            for j in (-1,0,1):
                stack(-2.07+i*.67,y+.71,j*.52,rng.randint(1,3))

    for kind,cx,cz,a,_ in cargo:
        start = len(faces)
        y = float(terrain.th_v([cx],[cz])[0])-base+.075
        if kind=="pickup":
            pickup(y)
        elif kind=="pile":
            for j in (-1,0,1):
                box(j*.62,y-.15,0,.13,.26,1.11,WOOD)
            for j in range(7):
                box(0,y+.11,(j-3)*.17,1.49,.052,.13,WOOD)
            for i in (-1,1):
                for j in (-1,1):
                    stack(i*.36,y+.162,j*.26,rng.randint(2,6))
        elif kind=="cart":
            box(.14,y+.32,0,1.13,.09,.72,STEEL,1)
            for side in (-1,1):
                wheel(.27,y+.18,side*.34,.18)
                box(-.52,y-.08,side*.29,.05,1.05,.05,GREEN,1)
                box(-.63,y+.96,side*.29,.27,.05,.058,INK)
                box(.12,y+.41,side*.34,1.17,.17,.034,GREEN,1)
            stack(.2,y+.41,0,2)
        else:
            for i in (-1,0,1):
                for j in (-1,1):
                    h = rng.uniform(.26,.46)
                    bulb(i*.43,y+h*.68,j*.24,.216,rng.choice([WHITE,WOOD,(181,118,61)]),h/.216)
                    box(i*.43,y+1.42*h,j*.24,.12,.11,.14,WOOD)
                    box(i*.43,y+1.45*h,j*.24,.14,.026,.16,INK)
        place(start,cx,cz,a)

    for row,(cx,cz,a,n,small) in enumerate(rows):
        c,s = math.cos(a),math.sin(a)
        start = len(faces)
        seed = rng.randrange(6)
        def height(x,z):
            return float(terrain.th_v([cx+c*x-s*z],[cz+s*x+c*z])[0])-base+.1
        half = n*1.3
        top = max(height(x,0) for x in (-half,0,half))+3.03
        street = key.startswith("street")
        if not small and row==0 and key not in ("bit","rasadnik","sp"):
            for side in (-1,1):
                box(side*half,top-.58,0,.12,.68,4.6,GREEN if key=="cair" else WHITE)
                if key=="cair":
                    sign(side*half,top-.58,side,"TREGU I GJELBËR ÇAIR",.49)
                sign(side*half,top-.58,side,label,.19 if key=="cair" else .34)
                if key in ("bunjakovec","cair"):
                    for m in (-1,1):
                        box(side*half,top-3.54,m*1.52,.23,3,.23,WHITE)
                        box(side*half,top-.64,m*2.39,.18,.67,1.66,WHITE)
                        for k in range(10):
                            box(side*half,top-3.54,m*(1.68+k*.16),.055,3,.047,GREEN,1)
                        box(side*half,top-1,m*2.4,.1,.09,1.6,GREEN,1)
        for side in ((1,) if small else (-1,1)):
            z = .54 if small else side*2.08
            for i in range(n):
                x = (2*i+1-n)*1.3
                y = height(x,z)
                if street:
                    box(x,y-.35,z,.085,3.12,.085,STEEL,1)
                    canopy = {"street_cair":(55,106,179),"street_zelen":(184,52,36),
                              "street_bit":(203,139,51)}[key]
                    for j in range(12):
                        def edge(k,r,h):
                            return (x+math.cos(k*math.pi/6)*r,y+h,z+math.sin(k*math.pi/6)*r)
                        col = canopy if j%2 else WHITE
                        quad((edge(j,.04,2.77),edge(j+1,.04,2.77),edge(j+1,1.17,2.32),edge(j,1.17,2.32)),col)
                        quad((edge(j,1.17,2.32),edge(j+1,1.17,2.32),edge(j+1,1.17,2.15),edge(j,1.17,2.15)),col)
                else:
                    far = 1.73 if small else side*3.23
                    near = -1.72 if small else side*gap/2
                    tint = (175,58,50) if key=="bit" and (i+row)%5==1 else roof
                    if key=="bit":
                        for j in range(8):
                            box(x-1.22+j*.33,top,side*1.82,.039,.045,2.77,STEEL,1)
                        if i%3==0:
                            box(x,top-.4,near,2.58,.33,.045,(168,55,43))
                    for j in range(11):
                        l = x-1.3+j*2.6/11
                        r = l+2.6/11
                        def panel(u,v):
                            return (u,top+rise*(far-v)/(far-near),v)
                        pts = (panel(l,near),panel(l,far),panel(r,far),panel(r,near))
                        quad(pts if far>near else pts[::-1],tuple(v+(j%2)*8 for v in tint),1)
                        quad(pts[::-1] if far>near else pts,tint,1)
                    for u in ([x-1.26,x+1.26] if i==n-1 else [x-1.26]):
                        for v in (far,side*1.58) if not small else (far,):
                            box(u,y-.55,v,.076,top-y+.58,.076,frame,1)
                        box(u,top-.13,(far+near)/2,.095,.13,abs(far-near),frame,1)
                    box(x,top-.14,far,2.6,.15,.08,frame,1)
                    box(x,top+rise-.12,near,2.6,.13,.07,frame,1)
                    if side==1 and gap:
                        box(x,top+rise,0,2.6,.035,gap,(198,215,214),2)
                    if i%2==0:
                        box(x,top-.18,z,1.35,.055,.11,WHITE,1,1)
                if street:
                    for j in (-1,0,1):
                        for k in range(4):
                            box(x+j*.8,y-.2+.245*k,z,.765,.23,.79,WOOD if (j+k)%2 else WHITE)
                            box(x+j*.8,y-.11+.245*k,z-.398,.28,.05,.014,INK)
                else:
                    box(x,y-.36,z,2.45,1.15,.84,counter)
                    for j in (-1,0,1):
                        box(x+j*.8,y+.05,z-side*.425,.75,.66,.03,tuple(int(v*.86) for v in counter))
                box(x,y+.79,z,2.53,.08,.95,STEEL,1)
                wares(x,z,y+.87,side,i)
                if key in ("biser","taftalidze","butel") and i%2==0:
                    box(x,top-.78,z,.014,.65,.014,INK)
                    for j in range(6):
                        bulb(x+.07*(j-2.5),top-.84-abs(j-2.5)*.035,z,.043,(242,197,47),3.1)
        place(start,cx,cz,a)
    # The manifest uses spherical east while the game uses local metres.
    k = geo.M_LON/math.cos(math.radians(geo.LAT0))/geo.M_LAT
    return [([(x/k,y,z) for x,y,z in pts],col,m,l) for pts,col,m,l in faces]


def build():
    t = read("terrain")["terrain"]
    terrain = World.__new__(World)
    terrain.hx,terrain.hy = geo.HX,geo.HY
    terrain.tnx,terrain.tny,terrain.tstep = t["nx"],t["ny"],t["step"]
    terrain.tgrid = np.frombuffer(t["grid"],np.float32).reshape(t["ny"],t["nx"])
    terrain.qidx = None
    k = geo.M_LON/math.cos(math.radians(geo.LAT0))/geo.M_LAT
    for i,(key,label,rows,ring,replace,cargo) in enumerate(layout(),1):
        stem = "osm_market_"+key
        folder = Path("assets/buildings")/stem
        folder.mkdir(exist_ok=True)
        base = float(terrain.th_v(*np.array(ring).T).mean())
        faces = market(key,label,rows,terrain,base,cargo)
        raw = encode(faces)
        x,z = rows[0][:2]
        asset = dict(name=stem+".glb", osm=stem, address=label or key, bytes=len(raw),
                     triangles=len(faces)*2, sha256=hashlib.sha256(raw).hexdigest(),
                     market=dict(rows=rows,replace=replace,supplies=[p[-1] for p in cargo]),
                     site=dict(id=700+i,stem=stem,x=x/k,north=-z,angle=0,ring=[[u/k,-v] for u,v in ring]),
                     projection=dict(originLat=geo.LAT0,originLon=geo.LON0,radius=math.degrees(geo.M_LAT)))
        (folder/asset["name"]).write_bytes(raw)
        (folder/"manifest.json").write_text(json.dumps([asset],indent=2,ensure_ascii=False)+"\n",encoding="utf8")


if __name__ == "__main__":
    build()
