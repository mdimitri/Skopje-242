"""Batch 5. Termovent project portfolio p31 and Hotel Russia lobby gallery.
Court, grandstand colours, exposed trusses and suspended scoreboard follow
the photographed hall. Seat counts and non-public service areas are estimates.
"""
import numpy as np
from istok_public import (Site, Front, load, IVORY, LAMP, SLATE, STEEL, PANE, OAK, RUBY, BLUE)
from ultra_tri import Arcade

ARENA, HOTEL = 587843385, 587843393


def stands(s):
    # The stepped concrete banks use their own exact landing heights.
    y = s.y
    seats = s.steps = Arcade(s.q)
    seats.start, seats.t, seats.n = s.start, s.t, s.n
    for side in (-1,1):
        for end in (False,True):
            x,d = (0,44+side*24) if end else (side*14,44)
            across, rear = ((1,0),(0,side)) if end else ((0,1),(side,0))
            f = Front(seats,x,d,across,rear,y)
            axis = s.t*rear[0]+s.n*rear[1]
            width = 23 if not end else 13
            banks = [(-width,-2.6),(2.6,width)]
            for left,right in banks:
                mid=(left+right)/2
                for row in range(14):
                    v=row*.82
                    h=.36*(1+row)
                    f.box(left,mid-.85,-.04,h,v,v+.82,STEEL,"bk")
                    f.box(mid+.85,right,-.04,h,v,v+.82,STEEL,"bk")
                    f.box(mid-.85,mid+.85,h-.36,h,v+.41,v+.82,STEEL,"bk")
                    for a,b in [(left,mid-.85),(mid+.85,right)]:
                        start=f.at(a,0,v)
                        stop=f.at(b,0,v)
                        s.barrier(start[::2],stop[::2],y,.36*(row+1)+.9,.095)
                        c=RUBY if (row<4 or (a<0)==(side<0)) else (34,36,39)
                        f.box(a,b,h+.05,h+.27,v+.23,v+.68,SLATE,"b")
                        for u in np.arange(a+.02,b-.43,.53):
                            for pts,out in [
                                ([(u,h+.3,v+.12),(u+.47,h+.3,v+.12),(u+.47,h+.27,v+.6),(u,h+.27,v+.6)],(0,1,0)),
                                ([(u,h+.27,v+.6),(u+.47,h+.27,v+.6),(u+.47,h+.8,v+.7),(u,h+.8,v+.7)],(0,0,-1))]:
                                faces=[f.at(*p) for p in pts]
                                seats.pane(faces,c,f.out(*out))
                                seats.pane(faces,c,-np.array(f.out(*out)))
                    f.box(mid-.85,mid+.85,h-.36,h-.18,v,v+.41,IVORY,"bf")
                    for k in range(2):
                        pos=f.at(mid,0,v+.205+k*.41)
                        s.treads.append([*s.pt(*pos[::2]),*axis,.2051,.85,y+h-.18+.18*k])
                for u in [left,right]:
                    s.banister(f.at(u,0,0)[::2],f.at(u,0,11.48)[::2],y,y+5.04)
                    s.barrier(f.at(u,0,0)[::2],f.at(u,0,11.48)[::2],y,5.04)
                a,b=[f.at(u,0,11.48)[::2] for u in [left,right]]
                s.barrier(a,b,y,5.1)
                s.banister(a,b,y+5.04)
                f.box(left,right,0,5.04,11.46,11.5,SLATE,"btf")


def arena(w,q):
    s=Site(w,q,27,6.1,"jane",20)
    s.facade(4,SLATE,(72,84,93),False)
    s.approach(5,6)
    f=s.f
    f.words("ЈАНЕ САНДАНСКИ",0,6.1,1.14,-.55,IVORY,17)
    f.words("СПОРТСКИ ЦЕНТАР",0,7.37,.48,-.55,IVORY,10)
    for x in [-5.6,5.6]:
        f.box(x-.14,x+.14,0,12,-.49,-.23,STEEL)
    # Ticket desks at the two sides of the entry lobby.
    for x in (-9,9):
        f.box(x-3,x+3,0,1.03,4,4.7,SLATE)
        f.box(x-3.1,x+3.1,1.03,1.1,3.94,4.76,OAK)
        for u in [x-2,x,x+2]:
            f.box(u-.32,u+.32,1.1,1.51,4.4,4.56,SLATE)
        s.barrier((x-3,4),(x+3,4),s.y,1.1)
    # Timber playing surface with contrasting blue border and two striped goals.
    import shapely as sh
    court=sh.box(-12,22,12,66)
    s.slab(s.outline-court,s.y,(127,130,134))
    s.slab(court-sh.box(-10,24,10,64),s.y,BLUE)
    for i in range(100):
        s.slab(sh.box(-10+.2*i,24,-9.8+.2*i,64),s.y,(213+i*5%13,159+i*7%16,90+i*7%17))
    for a,b in [((-10,24),(10,24)),((-10,64),(10,64)),((-10,44),(10,44)),((-10,24),(-10,64)),((10,24),(10,64))]:
        s.line(a,b,.085,LAMP)
    for end,sign in [(24,1),(64,-1)]:
        for i in range(60):
            def arc(j):
                t=np.pi*j/60
                return (6*np.cos(t)+(1.5 if j<30 else -1.5),end+sign*6*np.sin(t))
            s.line(arc(i),arc(i+1),.072,IVORY)
        for x in [-1.5,1.5]:
            for i in range(10):
                s.pipe3((x,end,i*.2),(x,end,(i+1)*.2),.061,RUBY if i%2 else IVORY)
            s.solid(*s.pt(x,end),.07,s.y,s.y+2.06)
            s.pipe3((x,end,2),(x,end-sign,0),.035,STEEL)
        for i in range(15):
            s.pipe3((-1.5+i*.2,end,2),(-1.3+i*.2,end,2),.061,RUBY if i%2 else IVORY)
        for x in np.linspace(-1.5,1.5,20):
            s.pipe3((x,end,2),(x,end-sign,0),.009,IVORY,4)
        for h in np.arange(.1,2,.15):
            d=end-sign*(1-h/2)
            s.pipe3((-1.5,d,h),(1.5,d,h),.009,IVORY,4)
        s.barrier((-1.5,end-.5*sign),(1.5,end-.5*sign),s.y,2)
    for j in range(48):
        ring=lambda k:(2*np.cos(k*np.pi/24),44+2*np.sin(k*np.pi/24))
        s.line(ring(j),ring(j+1),.08,BLUE)
    stands(s)
    for d in range(6,87,6):
        for h in (15.1,17.4):
            s.pipe3((-30,d,h),(31,d,h),.13,IVORY)
        for i in range(30):
            s.pipe3((-30+2*i,d,15.1+2.3*(i%2)),(-28+2*i,d,17.4-2.3*(i%2)),.088,IVORY)
        for x in [-24,-15,-7,7,15,24]:
            f.box(x-1.42,x+1.42,14.73,15.04,d-.38,d+.38,STEEL)
            f.box(x-1.28,x+1.28,14.67,14.73,d-.29,d+.29,LAMP)
    f.box(-3,3,10.4,14.4,41,47,SLATE)
    for t in range(4):
        a,b=np.cos(t*np.pi/2),np.sin(t*np.pi/2)
        board=Front(s,3*b,44-3*a,(a,b),(-b,a),s.y)
        board.sheet(-2.87,2.87,10.65,14.15,-.03,(20,26,38))
        board.words("00   00",0,12.58,1.15,-.05,LAMP,5)
        board.words("00:00",0,11.25,.62,-.06,(238,175,71),3)
    s.lane([(-11,21),(11,21),(11,67),(-11,67)])
    s.write("osm_587843385_JaneArena","Arena court and stands")


def hotel(w,q):
    s=Site(w,q,2,10,"arena_hotel",29.7)
    s.facade(9,SLATE,SLATE)
    s.approach()
    f=s.f
    s.ceilings=[s.y+3.95]
    s.slab(s.outline,s.y,(188,169,137))
    s.slab(s.outline,s.y+3.96,OAK,-1)
    for x in range(-9,10,3):
        f.box(x-.105,x+.105,3.69,3.92,.1,33,SLATE)
        for d in (3,9,15,21,27,31):
            f.box(x-.53,x+.53,3.59,3.69,d-.24,d+.24,LAMP)
    for x in [-6,6]:
        for d in [5,17,28]:
            f.box(x-.39,x+.39,0,3.9,d-.39,d+.39,SLATE)
            s.solid(*s.pt(x,d),.51,s.y,s.y+4)
    for d in [8,13,22]:
        for x in (-6,6):
            f.box(x-1.6,x+1.6,0,.49,d-.4,d+.4,(92,57,38))
            f.box(x-1.6,x+1.6,.49,1,d+.25,d+.46,OAK)
            s.barrier((x-1.6,d),(x+1.6,d),s.y,1)
    f.box(-5,5,0,1.17,25,26,SLATE)
    f.box(-5.1,5.1,1.17,1.24,24.91,26.06,OAK)
    f.words("РЕЦЕПЦИЈА",0,.66,.42,24.95,LAMP,6)
    s.barrier((-5,25),(5,25),s.y,1.2)
    for x in [-3,0,3]:
        f.box(x-.36,x+.36,1.24,1.7,25.63,25.77,SLATE)
    s.lane([(-3,3),(3,3),(3,22),(-3,22)])
    s.write("osm_587843393_ArenaHotel","Arena hotel lobby")


if __name__=="__main__":
    w,rings=load([ARENA,HOTEL])
    arena(w,rings[ARENA])
    hotel(w,rings[HOTEL])
