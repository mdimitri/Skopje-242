"""Build the numbered self-service garages for the Ultra publisher."""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import geo
from washlots import LOTS

STEEL, INK, MILK = (155, 176, 190), (22, 38, 55), (230, 246, 248)
AQUA, AMBER = (41, 231, 253), (255, 180, 39)
DIGITS = ("abcdef", "bc", "abged", "abgcd", "fgbc", "afgcd", "afgcde", "abc", "abcdefg", "abcdfg")


def garage(number):
    faces = []
    accent = ((0, 146, 183), (16, 164, 136), (45, 99, 185), (211, 74, 42))[number % 4]

    def quad(a, b, c, d, color, mat=0, light=0):
        faces.append(((a,b,c,d), color, mat, light))

    def box(x,y,z,w,h,d,color,mat=0,light=0):
        a,b = x-w/2,x+w/2
        l,r = z-d/2,z+d/2
        t = y+h
        for u,v,i,j in ((a,l,a,r),(a,r,b,r),(b,r,b,l),(b,l,a,l)):
            quad((u,y,v),(i,y,j),(i,t,j),(u,t,v),color,mat,light)
        quad((a,t,l),(a,t,r),(b,t,r),(b,t,l),color,mat,light)
        quad((a,y,l),(b,y,l),(b,y,r),(a,y,r),color,mat,light)

    def tube(x,y,z,r,depth,color,n=24):
        ring = [(x+r*math.cos(i*math.tau/n),y+r*math.sin(i*math.tau/n)) for i in range(n)]
        for (u,v),(a,b) in zip(ring, ring[1:]+ring[:1]):
            quad((u,v,z),(a,b,z),(a,b,z+depth),(u,v,z+depth),color,1)
        for k in range(1,n//2):
            for h,ids in ((z,(k-1,-k,k*-1-1,k)),(z+depth,(k,-k-1,-k,k-1))):
                quad(*[(*ring[i],h) for i in ids],color,1)

    roof = 3.65 + .08*(number%3)
    box(0,roof,0,8.6,.24,6.45,INK)
    for k in range(33):
        box(k*.26-4.16,roof+.24,0,.045,.055,6.36,STEEL,1)
    for side in (-1,1):
        z = side*2.96
        box(0,-.55,z,8.2,1.35,.22,INK)
        box(0,.8,z,8.15,.12,.25,accent)
        box(0,roof-.18,z,8.4,.23,.33,STEEL,1)
        for i in range(8):
            x = i-3.5
            box(x,.92,z,.97,2.4,.08,(66+3*i,133+3*i,157+3*i),2)
            for y in (1.21,1.33,2.84,3.32):
                box(x,y,z,1,.045,.11,MILK)
            for j in range(5):
                box(x-.4+.2*j,.07,z,.17,.6,.24,accent)
        for i in range(-4,5):
            box(i,-.45,z,.15 if i%2==0 else .065,roof+.45,.26,STEEL,1)
        for x in (-4,4):
            box(x,-.45,z,.32,roof+.44,.32,accent)
            for k in range(5):
                box(x,.12+.18*k,z,.34,.09,.34,AMBER)
        for x in (-2.6,0,2.6):
            box(x,roof-.1,side*1.65,2.35,.1,.24,STEEL,1)
            box(x,roof-.12,side*1.65,2.21,.025,.17,MILK,0,1)
        # Reels, hanging loops, stainless lance and wall-mounted payment console.
        for dz,r,col in ((-.14,.39,INK),(-.08,.32,AMBER),(.08,.39,accent),(.14,.12,STEEL)):
            tube(1.45,2.45,side*2.55+dz,r,.065,col)
        for k in range(26):
            a = math.tau*k/26
            box(1.45+.12*math.sin(a),2.45+.12*math.cos(a),side*2.55,.026,.026,.43,INK)
        for x in (1.1,1.8):
            box(x,.72,side*2.55,.05,1.78,.05,INK)
        for k in range(25):
            a = math.pi*k/24
            box(1.45+.35*math.cos(a),.72-.35*math.sin(a),side*2.55,.065,.065,.05,INK)
        box(.86,.64,side*2.56,.055,1.63,.055,STEEL,1)
        box(.86,.98,side*2.56,.11,.34,.13,AMBER)
        box(-2.6,.58,side*2.72,.87,1.53,.39,STEEL,1)
        box(-2.6,.7,side*2.5,.75,1.32,.08,INK)
        box(-2.6,1.62,side*2.45,.56,.27,.03,AQUA,0,2)
        for i in range(3):
            for j in range(3):
                box(-2.8+.2*j,.88+i*.22,side*2.44,.14,.12,.04,(MILK,AMBER,accent)[i])
        # Illuminated fascia with unique seven-segment bay number.
        x = side*4.18
        box(x,roof-.56,0,.25,.83,6.5,accent)
        box(x,roof-.52,0,.27,.74,2.05,INK)
        for j,digit in enumerate(f"{number:02}"):
            for key,dy,dz in zip("abcdefg",(.26,.13,-.13,-.26,-.13,.13,0),(0,.14,.14,0,-.14,-.14,0)):
                if key in DIGITS[int(digit)]:
                    box(x+side*.15,roof-.19+dy-(.025 if not dz else .11),side*(.29-.58*j-dz),
                        .05,.05 if not dz else .22,.25 if not dz else .05,AQUA,0,3)
        for k in range(3):
            for sign in (-1,1):
                box(x+side*.13,roof-.39+k*.21,sign*2.15,.04,.055,1.7-.28*k,MILK,0,3)
        box(0,-.04,side*1.83,7.88,.085,.36,INK)
        for i in range(66):
            box(i*.119-3.87,.045,side*1.83,.045,.02,.34,STEEL,1)
    return faces


def encode(faces):
    points, colors, mats, lights = map(np.asarray, zip(*faces))
    normals = np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0])
    normals /= np.linalg.norm(normals,axis=1)[:,None]
    doc = dict(asset=dict(version="2.0"),scene=0,scenes=[dict(nodes=[0])],nodes=[dict(mesh=0)],
               materials=[dict(name=n) for n in ("Enamel","Aluminium","Glass")],accessors=[],bufferViews=[])
    blob = bytearray()

    def stream(data, index=False):
        a = np.asarray(data, dtype="<u4" if index else "<f4")
        i = len(doc["accessors"])
        doc["bufferViews"].append(dict(buffer=0,byteOffset=len(blob),byteLength=a.nbytes))
        doc["accessors"].append(dict(bufferView=i,componentType=5125 if index else 5126,count=len(a),
                                     type="SCALAR" if a.ndim==1 else "VEC3",
                                     min=np.atleast_1d(a.min(0)).tolist(),max=np.atleast_1d(a.max(0)).tolist()))
        blob.extend(a.tobytes())
        return i

    attrs = dict(POSITION=stream(points.reshape(-1,3)), NORMAL=stream(normals.repeat(4,0)),
                 COLOR_0=stream((((colors/255+.055)/1.055)**2.4).repeat(4,0)), _FIXTURE_ID=stream(lights.repeat(4)))
    primitives = []
    for m in range(3):
        idx = np.flatnonzero(mats==m)[:,None]*4 + [0,1,2,0,2,3]
        if not len(idx):
            continue
        primitives.append(dict(attributes=attrs, material=m, indices=stream(idx.ravel(),True)))
    doc["meshes"] = [dict(primitives=primitives,extras=dict(nightLighting=dict(version=1,attribute="_FIXTURE_ID",count=3)))]
    doc["buffers"] = [dict(byteLength=len(blob))]
    header = json.dumps(doc,separators=(",",":")).encode()
    header += b" "*(-len(header)%4)
    return struct.pack("<4sIII4s",b"glTF",2,28+len(header)+len(blob),len(header),b"JSON")+header+struct.pack("<I4s",len(blob),b"BIN\0")+blob


if __name__ == "__main__":
    for i,(x,z,a,ax,az) in enumerate(LOTS,1):
        stem = f"osm_wash_{i:03}"
        folder = Path("assets/buildings")/stem
        folder.mkdir(exist_ok=True)
        faces = garage(i)
        raw = encode(faces)
        # Invert the city projection for the loader's spherical manifest coordinates.
        k = geo.M_LON/math.cos(math.radians(geo.LAT0))/geo.M_LAT
        c,s = math.cos(a),math.sin(a)
        ring = [[(x+c*u-s*v)/k,-z-s*u-c*v] for u,v in ((-4,-3),(4,-3),(4,3),(-4,3))]
        asset = dict(name=stem+".glb", osm=stem, address=f"Автоперална {i:02}", bytes=len(raw),
                     triangles=len(faces)*2, sha256=hashlib.sha256(raw).hexdigest(),
                     site=dict(id=i,stem=stem,x=x/k,north=-z,angle=-a,ring=ring),
                     projection=dict(originLat=geo.LAT0,originLon=geo.LON0,radius=math.degrees(geo.M_LAT)))
        (folder/asset["name"]).write_bytes(raw)
        (folder/"manifest.json").write_text(json.dumps([asset],indent=2,ensure_ascii=False)+"\n",encoding="utf8")
