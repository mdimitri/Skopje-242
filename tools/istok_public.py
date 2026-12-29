"""Walk-in public sites in eastern Skopje. Run from the game root with a baked world.

The baked rings are the placement authority. The public rooms are reconstructions,
not surveyed plans. Each approach follows the local terrain at its outside edge.
"""
import json
import math
from pathlib import Path
import pickle
import sys

import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo
import ultrabld
import world
from ultra_tri import Arcade, Front, Building, walls, write_ultra_asset
from istok_sky import cap

IVORY = (225, 222, 209)
LAMP = (255, 252, 237)
SLATE = (48, 54, 60)
STEEL = (135, 148, 157)
PANE = (55, 85, 103)
OAK = (173, 120, 79)
RUBY = (185, 39, 42)
BLUE = (31, 119, 181)
STONE = (172, 168, 161)


def load(ids):
    w = world.World.__new__(world.World)
    for k in ("meta", "terrain", "props", "buildings", "chunks"):
        with open("data/cache/world/" + k + ".pkl", "rb") as f:
            vars(w).update(pickle.load(f))
    w._load_terrain()
    items = [(e["id"], dict(ring=[geo.project(p["lat"], p["lon"]) for p in e["geometry"][:-1]]))
             for e in json.loads(Path("data/osm/buildings.json").read_bytes())["elements"] if e["id"] in ids]
    rings = {i: list(w.buildings[j]["ring"]) for i, _, j, *_ in ultrabld._matches(w, items)}
    assert set(rings) == set(ids)
    return w, rings


class Site(Arcade):
    """Metres along the public facade and inwards, starting at the centre of its door."""
    def __init__(self, w, ring, edge, u, key, height, floor=None):
        q = ring[edge:] + ring[:edge]
        super().__init__(q)
        self.w, self.q, self.key, self.height = w, ring, key, height
        self.start = self.start + self.t*u
        self.outline = sh.Polygon((np.asarray(q)-self.start) @ np.column_stack((self.t, self.n)))
        assert self.outline.contains(sh.Point(0, .3)), key
        self.base = float(w.th_v(*np.array(q).T).mean())
        self.y = floor if floor is not None else round(self.ground(0, -.5) + .09, 3)
        self.f = Front(self, 0, 0, (1, 0), (0, 1), self.y)
        self.edge, self.u = edge, u
        self.gates = [[self.pt(x, d) for x, d in [(-1.85,-1.2), (1.85,-1.2), (1.85,1.2), (-1.85,1.2)]]]
        self.shell = Building(ring)
        self.treads = []
        self.levels = [self.y]
        self.ceilings = [self.y+height-.2]
        self.rooms = [self.loops(self.outline)]
        self.voids = []
        self.lanes = []
        self.lights = []
        self.steps = None

    def ground(self, x, d):
        return float(self.w.th_v(*[np.array([a]) for a in self.pt(x, d)])[0])

    def pipe3(self, a, b, r, color, n=6):
        def at(p):
            x, d, h = p
            return self.loc(x, self.y+h, d)
        self.pipe(at(a), at(b), r, r, color, n=n, mat=1)

    def line(self, a, b, width, color, h=.012):
        x, z = np.subtract(b, a)
        v = np.array([-z, x])*width*.5/math.hypot(x, z)
        self.pane([(p[0], self.y+h, p[1]) for p in (a-v, a+v, b+v, b-v)], color, (0,1,0))

    def lane(self, points, k=0):
        self.lanes.append([[*self.pt(x,d), self.levels[k]] for x,d in points])

    def approach(self, depth=4, width=5, roof=True):
        f = self.f
        for side in (-1, 1):
            x = side*1.94
            f.box(x-.08,x+.08,0,3.16,-.28,.25,STEEL)
            if roof:
                f.box(side*3.5-.08,side*3.5+.08,0,3.56,-depth+.4,-depth+.56,SLATE)
                self.solid(*self.pt(side*3.5,-depth+.48), .12, self.y-.4,self.y+3.55)
        f.box(-2.08,2.08,3.1,3.28,-.3,.26,SLATE)
        if roof:
            f.box(-4,4,3.48,3.69,-depth,.05,STEEL)
            for x in range(-3,4):
                f.box(x-.08,x+.08,3.39,3.48,-depth+.12,0,SLATE)
            for x in [-2,0,2]:
                f.box(x-.44,x+.44,3.4,3.47,-2,-1.74,LAMP)
        # Flush stone landing, tapering to the street, leaving the central line free.
        for x in range(-width,width):
            for d in range(-depth,0):
                def pt(a,b):
                    return (a,self.y+(self.ground(a,-depth)+.03-self.y)*(-b/depth),b)
                pts=[pt(x,d),pt(x+1,d),pt(x+1,d+1),pt(x,d+1)]
                for idx in [(0,1,2),(2,3,0)]:
                    self.pane([pts[i] for i in idx], STONE if (x+d)%2 else (186,184,177),(0,1,0))
        for x in [-width+.48,width-.48]:
            h = self.ground(x,-depth+.4)
            self.pipe3((x,-depth+.4,h-self.y-.1),(x,-depth+.4,.77),.086,SLATE,10)
            self.pipe3((x,-depth+.4,.77),(x,-depth+.4,.83),.09,LAMP,10)
            self.solid(*self.pt(x,-depth+.4),.09,h,self.y+.83)

    def facade(self, levels, cladding, accent, glass=True):
        m, y, top = self.shell, self.y-self.base, self.height
        pitch = top / levels
        for j,w in enumerate(walls(m,self.q)):
            if w.L<.002:
                continue
            door = j == self.edge
            spans = [(0,self.u-1.86),(self.u+1.86,w.L)] if door else [(0,w.L)]
            for a,b in spans:
                if b-a>.002:
                    w.bar(a,b,y-2.5,y+.28,-.12,.08,SLATE)
            if door:
                w.bar(self.u-1.86,self.u+1.86,y+3.1,y+pitch,-.15,.04,accent)
            for level in range(levels):
                bottom = y+level*pitch
                for a,b in (spans if level==0 else [(0,w.L)]):
                    if b-a<.002:
                        continue
                    glazed = (glass or door or j==(self.edge+1)%len(self.q)) and b-a>1.1
                    sill=bottom+(.28 if not level else .63)
                    head=bottom+pitch-.48
                    if not glazed:
                        w.bar(a,b,bottom,bottom+pitch,-.14,.02,cladding)
                        for x in np.arange(a+.8,b-.09,2.5):
                            w.bar(x,x+.05,bottom,bottom+pitch,-.01,.07,accent)
                        continue
                    w.bar(a,b,bottom,sill,-.13,.14,cladding)
                    w.bar(a,b,head,bottom+pitch,-.13,.14,accent)
                    cuts=np.linspace(a,b,max(2,round((b-a)/1.62)+1))
                    for k,(u,v) in enumerate(zip(cuts,cuts[1:])):
                        w.quad(u,v,sill,head,-.055,PANE if k%4 else (66,95,111),mat=2,light=m.pane())
                        w.bar(u,u+.064,sill,head,-.07,.116,STEEL if k%3 else SLATE,mat=1)
                    w.bar(a,b,head-.51,head-.45,-.04,.082,SLATE)
                    w.bar(a,b,sill-.06,sill+.04,-.04,.19,STEEL)
                if w.L>.35:
                    w.bar(0,w.L,bottom+pitch-.15,bottom+pitch,-.08,.32,accent)
            w.bar(0,w.L,y+top,y+top+.39,-.24,.15,cladding)
        cap(m,self.q,y+top,STEEL)
        self.lining()
        self.slab(self.outline,self.y+top-.12,SLATE,-1)

    def lining(self):
        for j,w in enumerate(walls(self.shell,self.q)):
            if w.L<.002:
                continue
            nx,nz=w.normal(0)
            spans=[(0,self.u-1.86,0),(self.u+1.86,w.L,0),(self.u-1.86,self.u+1.86,3.1)] if j==self.edge else [(0,w.L,0)]
            for a,b,h in spans:
                if b-a<.002:
                    continue
                pts=[w.at(u,self.y+v,-.16) for u,v in [(a,h),(a,self.height),(b,self.height),(b,h)]]
                self.face(pts,IVORY,(-nx,0,-nz),light=1)

    def write(self, name, status, district="Аеродром", address="", strip_origin=None):
        common=dict(district=district,status=status,address=address)
        write_ultra_asset(self.shell,name,self.shell.cx,self.shell.cz,self.q,freestanding=False,
                          extra=dict(gates=self.gates,noStairs=True,noSkirt=True,solids=self.shell.solids),
                          night_attr="_WINDOW_ID",**common)
        hall=dict(floors=self.levels,ceilings=self.ceilings,rooms=self.rooms,voids=self.voids,
                  shops=self.shops,lanes=self.lanes,treads=self.treads,
                  lighting=[*self.start,*self.t,self.lights or [list(self.outline.bounds)]])
        if strip_origin is not None:
            hall["stripOrigin"] = self.pt(*strip_origin)
        interior = dict(inside=True, hall=hall, solids=self.solids)
        if self.key not in ("jane", "arena_hotel"):
            interior["dig"] = [[self.loops(part)[0], self.y-.31]
                               for part in sh.get_parts(self.outline.buffer(-.44))]
        for kind,model,extra in [('inside',self,interior),
                                 ('steps',self.steps,dict(noShape=True))]:
            if model is not None:
                write_ultra_asset(model,'osm_square_'+self.key+'_'+kind,self.cx,self.cz,self.q,
                                  freestanding=True,elevation_mode="absolute",extra=extra,
                                  night_attr="_FIXTURE_ID",**common)
        print(self.key, self.y, self.start, self.t, self.n)
