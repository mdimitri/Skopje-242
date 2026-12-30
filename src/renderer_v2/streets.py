"""City-scale ground albedo and a camera-local stream of original RoadNet faces."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import math
import time
import zlib

import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt
import pyray as rl
import raylib as RL
import gl3d
import startcache
from pathwear import TOPS as PAVING
import yardground
from frame_native import bind_graphics


def land_colour(world):
    """Two-metre footprint. Integrate sixteen half-metre road samples per texel."""
    from bake import GROUND
    hx,hz = int(world.hx),int(world.hy)
    def xy(p):
        return ((p[0]+hx)*.5,(p[1]+hz)*.5)

    # Start with exactly the same land use order as the local terrain pass.
    def areas(image,built):
        draw = ImageDraw.Draw(image,"RGBA")
        for a in world.areas:
            if (a["kind"] in ("residential","commercial","industrial")) != built:
                continue
            vertices = list(map(xy,a["v"]))
            idx = a["tri"]
            colour = tuple(world.area_style[a["kind"]][1])
            for i in range(0,len(idx),3):
                draw.polygon([vertices[idx[i+j]] for j in range(3)],colour)

    mask = Image.new("L",(hx,hz),1)
    draw = ImageDraw.Draw(mask)
    for block in yardground.blocks(world).geometries:
        for poly in getattr(block,"geoms",[block]):
            if not poly.is_empty:
                draw.polygon(list(map(xy,poly.exterior.coords)),0)
    distance = distance_transform_edt(np.asarray(mask)).astype(np.float32)*2
    terrain = Image.new("RGB",(hx,hz),GROUND)
    areas(terrain,True)
    base = np.array(terrain)
    xs = np.arange(1-hx,hx,2.)
    for j in range(0,hz,96):
        dst = base[j:j+96]
        zs = np.arange(1-hz+j*2,1-hz+(j+len(dst))*2,2.)
        def noise(size,seed):
            return yardground._grid_noise(xs,zs,size,seed)
        edge = np.clip((yardground.REACH+8*(noise(9,1)-.5)-distance[j:j+96])/2.5,0,1)
        wear = .55*noise(7.5,2)+.3*noise(2.3,3)+.15*noise(.9,4)
        fraction = (edge*np.clip((.62-wear)/.09,0,1))[:,:,None]
        dst[:] = dst*(1-fraction)+yardground.LAWN*fraction
    terrain = Image.fromarray(base)
    draw = ImageDraw.Draw(terrain)
    for beds in getattr(world,"_yard_beds",{}).values():
        for bed,_ in beds:
            for poly in getattr(bed,"geoms",[bed]):
                if not poly.is_empty:
                    draw.polygon(list(map(xy,poly.exterior.coords)),yardground.LAWN)
    areas(terrain,False)
    for line in world.wlines:
        draw.line(list(map(xy,line["pts"])),(86,146,198),max(1,round(line["w"]*.5)))
    base = np.array(terrain)
    # Use the same grass and exposed soil response as gl3d.DETAIL_FS. Keep
    # these colours out of the UI map and apply live lighting in farview.
    for j in range(0,hz,96):
        dst = base[j:j+96]
        rgb = dst.astype(np.float32)
        green = np.clip((rgb[:,:,1]-np.maximum(rgb[:,:,0],rgb[:,:,2]))/32,0,1)
        soil = np.clip((41-np.linalg.norm(rgb-GROUND,axis=2))/28,0,1)
        zs = np.arange(1-hz+j*2,1-hz+(j+len(dst))*2,2.)
        dry = yardground._grid_noise(xs,zs,33.,7)[:,:,None]
        grass = (rgb*[.76,.74,.64]+[5.,0.,0.])*([.86,.94,.80]+dry*[.26,.06,-.04])
        rgb += green[:,:,None]*(grass-rgb)
        rgb += .88*soil[:,:,None]*([117.,105.,87.]+dry*[36.,33.,25.]-rgb)
        dst[:] = np.clip(rgb,0,255)
    palette = np.zeros((256,4),np.uint16)
    # Footprint averages of the street shader below, before daylight and haze.
    palette[6] = (86,86,84,1)
    palette[7:23] = (151,147,135,1)
    palette[35] = (76,106,45,1)
    for (x,z),raw in world.road_surface_tiles.items():
        i,j = hx//2+150*x,hz//2+150*z
        u,v = max(0,i),max(0,j)
        dst = base[v:j+150,u:i+150]
        if i+150<=0 or j+150<=0 or not dst.size:
            continue
        data = np.frombuffer(zlib.decompress(raw),np.uint8).reshape(150,4,150,4)
        samples = palette[data[v-j:v-j+len(dst),:,u-i:u-i+dst.shape[1]]].sum((1,3),dtype=np.uint16)
        dst[:] = (dst*(16-samples[:,:,3:])+samples[:,:,:3]+8)//16
    return base


def land(world):
    sig = world.manifest_sig()
    key = (hashlib.sha256(sig).digest(),getattr(world,"ultra_key",None),
           startcache.code_key(land_colour,yardground.blocks,yardground._grid_noise),
           tuple(sorted(getattr(world,"_yard_keys",{}).items()))) if sig else None
    data = startcache.load_arrays("terrain_colour",key) if key else None
    if data is None:
        data = land_colour(world)
        if key:
            startcache.save_arrays("terrain_colour",key,data)
    return data


def texture(colour):
    h,w,_ = colour.shape
    image = rl.Image(rl.ffi.from_buffer(colour),w,h,1,rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8)
    tex = rl.load_texture_from_image(image)
    rl.gen_texture_mipmaps(tex)
    rl.set_texture_filter(tex,rl.TEXTURE_FILTER_TRILINEAR)
    rl.set_texture_filter(tex,rl.TEXTURE_FILTER_ANISOTROPIC_4X)
    rl.set_texture_wrap(tex,rl.TEXTURE_WRAP_CLAMP)
    return tex

# RoadNet material IDs encoded by the baked vertex paint.
TOPS = PAVING+((109,135,80),(236,233,216))


def surfaces(world,key):
    from bake import _median_grass
    from roadwear import ASPHALT
    ch = world.chunks[key]
    p,_,c = world.mesh_arrays(*ch["m"][3])
    rgb = c[::3,:3]
    road = (rgb[:,1]>30)&(rgb[:,1]<70)
    for k in (0,2):
        road &= np.abs(rgb[:,k]-rgb[:,1]*ASPHALT[k])<2.1
    keep = road.copy()
    for r,g,b in TOPS:
        keep |= (rgb[:,0]==r)&(rgb[:,1]==g)&(rgb[:,2]==b)
    # No street material can claim any portion of a building or plinth.
    for _,_,spans in ch.get("lod",()):
        for m,start,n in spans:
            if m==3:
                keep[start//3:(start+n)//3]=False
    ids = np.flatnonzero(keep)
    tri = p.reshape(-1,3,3)[ids]
    a,b = tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]
    area = np.abs(a[:,0]*b[:,2]-a[:,2]*b[:,0])
    # Small roadside fixtures reuse pavement colours. Keep flat source
    # triangles, including small slivers at junctions and pedestrian ramps.
    ids = ids[(area>1e-6)&(np.ptp(tri[:,:,1],axis=1)<.25+np.sqrt(np.maximum(
        (a*a).sum(1),(b*b).sum(1)))*.65)]
    if not len(ids):
        return None
    ids = ids[np.argsort(rgb[ids,0]==236,kind="stable")]
    pos = p.reshape(-1,3,3)[ids].reshape(-1,3)
    col = c.reshape(-1,3,4)[ids].reshape(-1,4)
    col = _median_grass(world,pos,col)
    return pos,np.zeros((len(pos),2),np.float32),col


# Match the regular pass's clip depth. Give the painted 11 mm strip an
# extra depth quantum when the physical separation falls below Z precision.
VS = gl3d.DETAIL_VS.replace("gl_Position.w;","""gl_Position.w;
             if(vertexColor.r>.92) gl_Position.z-=1.5e-7*gl_Position.w;""")
FS = """#version 330
in vec3 wp;
in vec4 fragColor;
out vec4 finalColor;
""" + gl3d.BUMP_FN + gl3d.STREET_BASE + """
void main(){
    vec3 area=cross(dFdx(wp),dFdy(wp));
    vec3 n=normalize(area);
    if(n.y<0.) n=-n;
    vec4 surface=streetAverage(fragColor.rgb,sqrt(length(area)));
    vec3 c=streetLight(surface.rgb,n,n,surface.a);
    finalColor=vec4(airAt(c,distance(wetView,wp),wp),1.);
}"""


class Streets:
    """Near meshes own the street whenever present. No work on road topology."""
    def __init__(self,world):
        self.world = world
        self.shader = rl.load_shader_from_memory(VS,FS)
        if self.shader.id==rl.rl_get_shader_id_default():
            raise RuntimeError("street material failed to link")
        gl3d._sun_register(self.shader)
        self.driver = bind_graphics(RL)
        self.identity = RL.MatrixIdentity()
        self.pool = ThreadPoolExecutor(2,"road-visual")
        self.resident = OrderedDict()
        self.pending = {}
        self.wanted = ()

    def select(self,keys,near,fr):
        # The plan is already near to far. Keep the highest-projection
        # chunks ready first, including next to a moving streaming edge.
        side = self.world.chunk
        radius = min(900.,fr.lod_fpx*1.12)
        x,_,z = fr.p
        self.wanted = [k for k in keys if len(k)==2 and k not in near and
                       math.hypot((k[0]+.5)*side-x,(k[1]+.5)*side-z)<radius and
                       3 in self.world.chunks.get(k,{}).get("m",{})]
        active = set(self.wanted)
        for k in self.pending.keys()-active:
            self.pending.pop(k).cancel()

    def advance(self):
        for k in self.wanted:
            if len(self.pending)>=8:
                break
            if k not in self.resident and k not in self.pending:
                self.pending[k] = self.pool.submit(surfaces,self.world,k)
        end = time.perf_counter()+.00065
        for k,fut in list(self.pending.items()):
            if not fut.done():
                continue
            del self.pending[k]
            arrays = fut.result()
            model = gl3d.make_model(*arrays) if arrays else None
            if model:
                model.materials[0].shader = self.shader
                gl3d.bind_lamp_maps(model.materials[0])
                if gl3d.SHADOW_TEX is not None:
                    model.materials[0].maps[3].texture = gl3d.SHADOW_TEX
            self.resident[k] = model
            if len(self.resident)>192:
                gl3d.free_model(self.resident.popitem(last=False)[1])
            if time.perf_counter()>=end:
                break

    def draw(self,visible):
        models = []
        for key in visible:
            if key in self.resident:
                model = self.resident[key]
                if model is not None:
                    models.append(model)
                self.resident.move_to_end(key)
        if models:
            if self.driver:
                self.driver.meshes(models,self.identity)
            else:
                for m in models:
                    RL.DrawMesh(m.meshes[0],m.materials[0],self.identity)
        return len(models)

    def close(self):
        self.pool.shutdown(cancel_futures=True)
        for model in self.resident.values():
            gl3d.free_model(model)
        rl.unload_shader(self.shader)
