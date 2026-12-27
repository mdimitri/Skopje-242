"""Panel-by-panel towel, wax and buffing work in the manual wash."""
import math
from pathlib import Path
from datetime import datetime

import numpy as np
import pyray as rl
import gl3d
import characterart as art
import heromesh

V = rl.Vector3


class Finish:
    def __init__(self, coat, pos, uv):
        self.coat = coat
        self.film = coat.film  # negative = wax haze, positive = buffed
        self.paint = np.zeros_like(coat.skin)
        panels = pos[(uv[:,0]>=.99)&(uv[:,0]<1.5)]
        if len(panels):
            x,y,z = np.floor(panels*10+[36,1,16]).astype(int).T
            self.paint[z.clip(0,31),y.clip(0,31),x.clip(0,71)] = True
        self.paint &= coat.skin
        self.last = None
        self.load = self.speed = self.coverage = 0.
        self.buff = self.wax = False
        self.hint = ""
        self.contact = None
        self.turn = 0.

    def lift(self):
        self.last = self.contact = None
        self.speed = 0.

    def stroke(self, point, normal, held, wax, dt):
        c = self.coat
        self.contact = point,normal
        p = np.array([point.x,point.y,point.z])
        x,y,z = np.floor(p*10+[36,1,16]).astype(int).clip(0,[71,31,31])
        cell = z,y,x
        dirty = c.dirt[cell]>.08 or c.foam[cell]>.12
        wet = c.wet[cell]>.09
        self.buff = wax or self.film[cell]<-.01 or not wet
        self.hint = ("Исплакни со млазот" if dirty else
                     "Исуши со крпата" if wet else
                     "Втриј со крпата" if self.film[cell]<-.03 else
                     "Свети!" if self.film[cell]>.75 else "Нанеси восок")
        if self.load>.88 and not wax:
            self.hint = "R  Исцеди ја крпата"
        self.speed = 0.
        prev = self.last
        self.last = p if held else None
        switched = self.wax != wax
        self.wax = wax
        if not held or switched or prev is None or dt<=0:
            return
        distance = float(np.linalg.norm(p-prev))
        if distance<.001 or distance>.86:
            return
        self.speed = min(1.,distance/(dt*1.35))
        self.turn += 9*distance
        passes = math.ceil(distance/.095)
        for i in range(1,passes+1):
            self.rub(prev+(p-prev)*(i/passes),distance/passes,wax)
        self.coverage = float(np.maximum(0,self.film[self.paint]).mean()) if self.paint.any() else 0.

    def rub(self, p, travel, wax):
        c = self.coat
        center = p[::-1]*10+[15.5,.5,35.5]
        region = tuple(slice(max(0,int(n)-3),max(0,int(n)+5)) for n in center)
        d2 = sum((g[region]-n)**2 for g,n in zip(c.grid,center))
        weight = np.maximum(0,1-d2/10.)*travel
        film,wet = self.film[region],c.wet[region]
        clean = (c.dirt[region]<=.08)&(c.foam[region]<.12)
        dry = wet<=.09
        if wax:
            # Laying wax on a wet panel beads up and will not bond.
            apply = weight*clean*dry*(film<=0)
            film[:] = np.maximum(-1,film-apply*4.8)
        else:
            amount = weight*(1-.82*self.load)
            soak = np.minimum(wet,amount*6)
            wet -= soak
            self.load = min(1.,self.load+float(soak[c.skin[region]].sum())*.0017)
            coated = clean & dry & (film<0)
            # Convert only the wax actually present into polished clearcoat.
            haze = film[coated]+amount[coated]*2.7
            film[coated] = np.where(haze>=0,1.,haze)

    def encode(self):
        self.coat.pixels[...,3] = 128+127*self.film


def polish_pose(hero, target, phase, speed, stride):
    """Pose the full hero in sculpt space, with local +Z towards the panel."""
    arch = art.hero_arch(100+hero)
    index = art.DESIGNS[arch]
    scale = art.scale(arch)
    bones = art._pose(index,1,12)
    def pose(g,W):
        side,height,depth = target
        wave = math.sin(phase)*speed
        drop = min(.43*scale,max(0.,(1.05*scale-height)*.65))
        lean = min(43.,max(5.,(1.42*scale-height)*38+9)+wave*4)
        pivot = W["torso"][1]
        bend = heromesh._rot(lean,9+12*wave,5*wave)
        for key in ("torso","head","arm-1","arm1"):
            rot,p = W[key]
            turn = heromesh._rot(lean+8,-10+wave*6,0) if key=="head" else bend
            W[key] = turn@rot,pivot+bend@(p-pivot)
        for key,(rot,p) in W.items():
            W[key] = rot,p-np.array([0,drop,0])
        for sign in ("-1","1"):
            step = int(sign)*stride
            ankle = W["foot"+sign][1]+np.array([step*.09,drop+.055*max(0,step),int(sign)*.065])
            g.leg(W,sign,ankle)
        g.arm(W,"-1",(-side,height,depth),(-.64,-.75+.28*wave,-.52))
        g.arm(W,"1",(.28*scale,.92*scale-drop,.18+.06*wave),(.85,-.6,-.6))
    return heromesh.mesh(art._CAST[index][0],bones,12,1,.88*scale,1,False,False,False,work_pose=pose)


class Towel:
    def __init__(self,hero,extent):
        self.hero = hero
        self.extent = extent
        self.model = self.base = None
        self.step = 0.

    def close(self):
        gl3d.free_model(self.model)

    def update(self,work,c,s,dt):
        forward = np.array([-c,0.,-s])
        right = np.array([s,0.,-c])
        if work.contact:
            p,n = work.contact
            target = np.array([p.x,p.y,p.z])-forward*.082
        else:
            target = -forward*min(self.extent[0]/max(.01,abs(c)),self.extent[1]/max(.01,abs(s)))
            target[1] = 1.
        scale = art.scale(art.hero_arch(100+self.hero))
        desired = target-right*.37*scale-forward*.48*scale
        desired[1] = 0.
        limits = np.array([self.extent[0]+.29,0.,self.extent[1]+.29])
        if abs(desired[0])<limits[0] and abs(desired[2])<limits[2]:
            desired -= forward*min((limits[k]+math.copysign(1,forward[k])*desired[k])/abs(forward[k])
                                   for k in (0,2) if abs(forward[k])>.001)
        if self.base is None:
            self.base = desired
        delta = desired-self.base
        dist = float(np.linalg.norm(delta))
        move = min(max(0.,dist-.105),dt*4.5)
        self.base += delta*move/max(.001,dist)
        self.step += move*10
        stride = math.sin(self.step)*min(1.,move/max(.001,dt))
        self.yaw = 180-math.degrees(math.atan2(s,c))
        offset = target-self.base
        local = (offset@right,target[1],offset@forward)
        arrays,grip = polish_pose(self.hero,local,work.turn,work.speed,stride)
        self.hand = self.base+forward*grip[0][0]+right*grip[0][2]+np.array([0,grip[0][1],0])
        if self.model is None:
            self.model = gl3d.make_model(*arrays)
        else:
            for index,a in ((0,arrays[0]),(3,arrays[2])):
                buf = np.ascontiguousarray(a)
                rl.update_mesh_buffer(self.model.meshes[0],index,rl.ffi.cast("void *",buf.ctypes.data),buf.nbytes,0)

    def actor(self,shadow=False):
        rl.draw_model_ex(self.model,V(*self.base),V(0,1,0),self.yaw,V(1,1,1),rl.BLACK if shadow else rl.WHITE)

    def draw(self,work,eye):
        self.actor()
        if not work.contact:
            return
        point,normal = work.contact
        n = np.array([normal.x,normal.y,normal.z])
        toward = np.array([eye.x-point.x,eye.y-point.y,eye.z-point.z])
        if n@toward<0:
            n = -n
        toward /= np.linalg.norm(toward)
        n = n+.33*toward
        n /= np.linalg.norm(n)
        right = np.cross([0,1,0],toward)
        down = np.cross(right,n)
        down /= max(.001,np.linalg.norm(down))
        right = np.cross(n,down)
        origin = np.array([point.x,point.y,point.z])+n*.027
        def at(x,y,z):
            return V(*(origin+x*right+y*n+z*down))
        if work.wax:
            rl.draw_cylinder_ex(at(0,0,0),at(0,.035,0),.145,.136,22,(232,164,50,255))
            rl.draw_cylinder_ex(at(0,.035,0),at(0,.047,0),.135,.13,22,(255,218,122,255))
        else:
            for j in range(19):
                x = (j-9)*.018
                fold = .008*math.cos(j*1.6)+.012*work.speed*math.sin(work.turn+j*.31)
                shade = .98-.29*work.load+.06*math.cos(j*1.6)
                rgb = (247,234,189) if j in (1,17) else (66,196,205)
                color = tuple(int(v*shade) for v in rgb)+(255,)
                rl.draw_cylinder_ex(at(x,fold,-.112),at(x,.009,.085),.017,.018,6,color)
                rl.draw_cylinder_ex(at(x,.009,.085),at(x,fold-.009,.134),.018,.012,6,color)
        # A telescoping grip bridges the roof centre and high panel reaches.
        if np.linalg.norm(self.hand-origin)>.10:
            rl.draw_cylinder_ex(V(*self.hand),at(0,.026,0),.018,.021,8,(43,55,64,255))
        rl.draw_cylinder_ex(at(0,.025,0),at(0,.078,0),.044,.034,9,(49,71,81,255))


def photo(draw, w, h, cam):
    """Render a fresh HUD-free frame in both window and HDR presentation modes."""
    from PIL import Image
    path = Path(__file__).resolve().parents[1]/"selfies"/"Avtoperalna"
    path.mkdir(parents=True,exist_ok=True)
    file = path/(datetime.now().strftime("%Y%m%d-%H%M%S-%f")+".jpg")
    target = rl.load_render_texture(w,h)
    try:
        rl.begin_texture_mode(target)
        rl.clear_background(rl.BLACK)
        rl.begin_mode_3d(cam)
        try:
            draw()
        finally:
            rl.end_mode_3d()
            rl.end_texture_mode()
        img = rl.load_image_from_texture(target.texture)
        try:
            pixels = bytes(rl.ffi.buffer(img.data,w*h*4))
            Image.frombytes("RGBA",(w,h),pixels).transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert("RGB").save(file,quality=95)
        finally:
            rl.unload_image(img)
    finally:
        rl.unload_render_texture(target)
    return file
