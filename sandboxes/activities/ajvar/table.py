"""Stove orbit and close cameras, model cache and kitchen choreography."""
import math
from pathlib import Path
import numpy as np
import pyray as rl
import actions
import gl3d
from . import art, cast, yard
from . import models as M
from .models import I, rot, along, STEEL, IRON, WOOD, CREAM, BRASS, BLACK, RED

ffi=rl.ffi
ROAST=((-86,-103,-.42),(89,-109,3.54),(-5,0,-.10),(-95,100,3.65),(95,104,-.51))
FEED=[(110+(i%2)*12,183+33*i) for i in range(5)]
POT=(394,158)
MOUTH=(362,106)
CRANK=(616,219)
ANGLE=(38,67,26,43,50,12,8)
FRAMING=((1,0),(.87,57),(.8,48),(.80,32),(.86,49),(1,0),(1,0))


class Orbit:
    """Same pinhole camera in table units and metres, centred on the iron plate."""
    def __init__(self):
        self.pitch,self.yaw=23.,0.
        self.move(0,0)

    def move(self,vertical,horizontal):
        self.pitch=max(19.,min(52.,self.pitch+vertical))
        self.yaw=max(-32.,min(32.,self.yaw+horizontal))
        self.axes=rot(1,math.radians(self.yaw))@rot(0,-math.radians(self.pitch))
        self.eye=self.axes[:,2]*668

    def camera(self,background=False):
        target=yard.ORIGIN if background else np.zeros(3)
        pos=target+self.eye*(yard.SCALE if background else 1.)
        return rl.Camera3D(tuple(pos),tuple(target),(0,1,0),yard.FOV,rl.CAMERA_PERSPECTIVE)

    def screen(self,x,z,h=27):
        u,v,w=self.axes.T@([x,h,z]-self.eye)
        return 400-yard.FOCAL*u/w,250+yard.FOCAL*v/w

    def plane(self,x,y):
        ray=self.axes@np.array([x-400,250-y,-yard.FOCAL])
        p=self.eye+ray*((27-self.eye[1])/min(-.01,ray[1]))
        return p[0],p[2]


def local(stage,x,y):
    zoom,dy=FRAMING[stage]
    return (x-400)/zoom+400,(y-250-dy)/zoom+250


def screen(stage,x,y):
    zoom,dy=FRAMING[stage]
    return (x-400)*zoom+400,(y-250)*zoom+250+dy


def texture(im):
    buf=ffi.from_buffer(im.tobytes())
    raw=rl.Image(buf,im.width,im.height,1,rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
    tex=rl.load_texture_from_image(raw)
    rl.set_texture_filter(tex,rl.TEXTURE_FILTER_BILINEAR)
    return tex


def pepper_pick(batch,x,y):
    for i,(cx,cy,a) in enumerate(ROAST):
        p=batch.peppers[i]
        dx,dz=x-cx,y-cy
        t=(dx*math.cos(a)+dz*math.sin(a))/p.length+.5
        if not p.off and -.1<t<1.04 and abs(-dx*math.sin(a)+dz*math.cos(a)-p.curve(t)*(1-2*p.side))<p.width*(1.15-.4*t):
            return i
    return -1


def peel_targets(p):
    # The long axis is horizontal. Match the projected cross-section of the rotated mesh.
    s=1.51
    for i,(t,a,span) in enumerate(p.patches):
        u=a+p.angle
        if math.cos(u)<.1 or i in p.removed:
            continue
        x=402+(t-.5)*p.length*s
        y=221+s*(p.curve(t)*math.cos(p.angle)+.81*p.width*(1.-.52*t)*math.sin(u))
        yield 'patch',i,x,y
    if math.cos(p.angle)>.77:
        if not p.core:
            yield 'core',0,402-.366*p.length*s,221+(math.cos(p.angle)*p.curve(.134)+.42*p.width*math.sin(p.angle))*s
        for i,(t,v) in enumerate(p.seeds):
            if i not in p.picked:
                yield 'seed',i,402+(t-.5)*p.length*s,221+((p.curve(t)+p.width*v)*math.cos(p.angle)+.42*p.width*math.sin(p.angle))*s


def pick_piece(p,x,y):
    choices=[]
    for kind,i,cx,cy in peel_targets(p):
        if kind=='patch':
            span=p.patches[i][2]
            dist=math.hypot((cx-x)/(p.length*span*1.21),(cy-y)/37)
            priority=2
        else:
            dist=math.hypot(cx-x,cy-y)/(10 if kind=='seed' else 14)
            priority=int(kind=='core')
        if dist<1:
            choices.append((priority,dist,kind,i,cx,cy))
    return min(choices)[2:] if choices else None


class Table:
    def __init__(self,hero,world_path=None):
        self.world_path=world_path
        self.models={}
        self.labels={}
        self.batch=None
        self.shader=rl.load_shader_from_memory(*(Path(__file__).with_name('table.'+ext).read_text() for ext in ('vs','fs')))
        self.loc={k:rl.get_shader_location(self.shader,k) for k in ('rows[0]','skin[0]','fx','view')}
        if min(self.loc.values())<0:
            rl.unload_shader(self.shader)
            raise RuntimeError("Ajvar table shader failed")
        self.target=rl.load_render_texture(1440,900)
        rl.set_texture_filter(self.target.texture,rl.TEXTURE_FILTER_BILINEAR)
        self.yard=rl.load_render_texture(1440,900)
        self.atlas=gl3d.ped_atlas(2)
        self.hands=None
        self.visitors={}
        self.flow=None
        self.wall=None
        try:
            self.hands=cast.Hands(hero,self.atlas)
            self.label(("Домашен ајвар","Од нашето маало",0,0))
        except Exception:
            self.close()
            raise

    def close(self):
        for model in self.models.values():
            rl.unload_model(model)
        for model,_ in self.visitors.values():
            rl.unload_model(model)
        if self.hands:
            rl.unload_model(self.hands.model)
        for t in (self.atlas,self.flow,self.wall,*self.labels.values()):
            if t is not None:
                rl.unload_texture(t)
        rl.unload_render_texture(self.target)
        rl.unload_render_texture(self.yard)
        rl.unload_shader(self.shader)

    def label(self,design):
        key=tuple(design)
        if key not in self.labels:
            if len(self.labels)>=16:
                rl.unload_texture(self.labels.pop(next(iter(self.labels))))
            self.labels[key]=texture(art.label(*design))
        return self.labels[key]

    def vec(self,name,values):
        rl.set_shader_value_v(self.shader,self.loc[name],ffi.new("float[]",values),rl.SHADER_UNIFORM_VEC4,len(values)//4)

    def at(self,x,y,h=0.):
        return np.array([x-400,h,(y-250+self.c*h)/self.s])

    def model(self,key,make,pt,basis=I,fx=(0,0,0,0),tex=None):
        if key not in self.models:
            mesh=make()
            model=mesh.model()
            model.materials[0].shader=self.shader
            self.models[key]=model
        model=self.models[key]
        if tex is not None:
            gl3d.set_texture(model,tex)
        self.draw(model,pt,basis,fx)

    def draw(self,model,pt,basis,fx):
        self.vec('rows[0]',[float(a) for row,d in zip(basis,pt) for a in (*row,d)])
        self.vec('fx',list(map(float,fx)))
        rl.draw_model(model,(0,0,0),1.,rl.WHITE)

    def solid(self,kind,pt,dims,c,mat=0,R=I,fx=(0,0,0,0),tex=None):
        def make():
            m=M.Mesh()
            if kind=='ball':
                m.turn([(math.cos(a),math.sin(a)) for a in np.linspace(-1.57,1.57,11)],c,mat,sides=18)
            elif kind=='box':
                m.box((0,0,0),(1,1,1),c,mat)
            elif kind=='disc':
                m.turn([(0,0),(1,0)],c,mat,sides=54)
            else:
                m.turn([(0,0),(1,0),(1,.02),(1,.98),(1,1),(0,1)],c,mat,sides=32)
            return m
        self.model((kind,c,mat),make,pt,R*np.array(dims),fx,tex)

    def rod(self,a,b,r,c,mat=2):
        if math.dist(a,b)>.01:
            self.solid("bar",a,(r,1,r),c,mat,along(a,b))

    def shade(self,pt,w,d,k=.5):
        self.solid("disc",pt,(w,1,d),BLACK,11,fx=(k,0,0,0))

    def wood(self):
        self.solid("box",(0,-252,0),(1500,16,6000),(148,80,43),1)
        self.shade((5,-242,0),340,315,.65)

    def produce(self,i,x,y,h,R,size,peel=False):
        p=self.batch.peppers[i]
        mask=[]
        for j,patch in enumerate(p.patches):
            hit=peel and self.game.hover and self.game.hover[:2]==('patch',j)
            mask.extend([*patch,1. if j in p.removed else -1. if hit else 0.])
        self.vec("skin[0]",mask)
        pos=np.array([x,h,y]) if self.game.stage==0 else self.at(x,y,h)
        self.model(('pepper',i),lambda:M.pepper(p),pos,R*size,
                   (p.heat[0],p.heat[1],p.phase,(3+float(self.game.guide and peel) if p.core else 1+float(self.game.guide and peel)) if p.off and self.game.stage>0 else 0))
        if not p.off or not p.core:
            self.model(('stem',i),lambda:M.stem(p),pos,R*size)

    def firebox(self,base,size,openness,heat):
        self.shade(base+np.array((19,-245,33))*size,365*size,315*size,.68)
        self.model('stove',M.stove,base,I*size,(heat,0,0,0))
        hinge=base+np.array([-73,-97,245])*size
        self.model("door",M.door,hinge,rot(1,-openness*2.52)*size)

    def logs(self):
        for i in range(5):
            pos=self.at(63+(i%3)*36,382+(i%3)*14-i*6,-166+i*12)
            self.shade(pos-[0,14,0],58,96,.5)
            self.model(('log',i),lambda:M.split_log(i),pos,rot(1,-.38-.12*i)@rot(2,2+i*4)*.77)

    def roast(self):
        g=self.game
        self.firebox(np.zeros(3),1.,0,float(g.started))
        for i in range(5):
            pos=np.array([-402+41*(i%3),-219+33*(i//3),16+(i%3)*31])
            self.shade(pos-[0,21,0],62,131,.48)
            self.model(('log',i),lambda:M.split_log(i),pos,rot(1,-.38-.12*i)@rot(2,2+i*4)*.85)
        self.shade((373,-241,48),158,119)
        self.model("basin",M.enamel,(367,-157,42),I*.96)
        for i,(x,y,a) in enumerate(ROAST):
            p=self.batch.peppers[i]
            if p.off:
                self.produce(i,352+15*(i%2),4+i*21,-195+i*9,rot(1,-.28+i*.15),.76)
                continue
            lift=72*p.lift+19*math.sin(p.turn)
            R=rot(1,-a)@rot(0,p.side*math.pi+p.turn+p.lift*2.7)
            self.shade((x+10,1,y-4),110,49,.86-.62*p.lift)
            self.produce(i,x,y,27+lift,R,.96)
        if g.started:
            x,z=g.orbit.plane(*g.cursor)
            if g.hot>=0:
                x,z,_=ROAST[g.hot]
            elif math.hypot(x,z)>220:
                x,z=177,88
            h=31+(72*self.batch.peppers[g.hot].lift if g.hot>=0 else 0)
            end=np.array([x,h,z])
            wrist=rot(1,math.radians(g.orbit.yaw))
            grip=end+wrist@[138,61,163]
            for side in (-1,1):
                tip=end+wrist@np.array((-.65,0,.72))*side*(26 if g.lift>=0 else 41)
                self.rod(tip,grip,4,STEEL)
                self.solid('ball',tip,(8,13,16),STEEL,2,wrist@rot(1,.64))
            self.rod(grip-wrist@[22,10,26],grip+wrist@[33,17,40],12,WOOD,9)
            self.hands.hold(1,grip,curl=float(g.lift>=0),size=796)

    def peel(self):
        g=self.game
        p=self.batch.peppers[self.batch.pepper]
        self.solid('box',(0,-76,94),(997,23,426),(134,78,43),1)
        self.solid('box',(0,-59,76),(714,38,314),(201,139,82),9)
        self.shade(self.at(402,249,-38),206,85,.52)
        R=rot(0,p.angle+math.pi/2-math.radians(67))
        self.produce(self.batch.pepper,402,221,47,R,1.51,True)
        for kind,i,x,y in peel_targets(p):
            if kind=='core':
                self.solid('ball',self.at(x,y,73),(13,8,14),(247,159,61),0)
            elif kind=='seed':
                self.solid('ball',self.at(x,y,77),(4.5,2.4,6),CREAM,0,rot(1,2.4*i))
        for j,(kind,k,x,y,t) in enumerate(g.scraps):
            a=j*2.399
            f=min(1.,(g.time-t)*3.1)
            tx=585+math.sin(a)*math.sqrt(j%46)*14
            ty=387+math.cos(a)*math.sqrt(j%46)*7
            life=math.sin(math.pi*f)
            pos=self.at(x+(tx-x)*f,y+(ty-y)*f-75*life,175*(1-f)+15+3*(j%12))
            if kind=="patch":
                self.model(("curl",k),lambda:M.curl(k),pos,rot(1,a)@rot(2,life*3))
            else:
                self.solid('ball',pos,(5,3,6) if kind=='seed' else (18,5,11),
                           CREAM if kind=='seed' else M.GREEN,0,rot(1,a)@rot(2,life*3))
        self.hands.hold(-1,self.at(402-p.length*.755-24,221,64),curl=.8,twist=12*math.sin(p.angle))
        x,y=g.cursor
        f=max(0.,1.-(g.time-g.tap)*4)
        self.hands.hold(1,self.at(x,y-38*math.sin(math.pi*f),112),point=True,curl=f,size=970)

    def grind(self):
        g=self.game
        b=self.batch
        pulse=math.sin(g.time*23)*min(1.,g.spin*6)
        anchor=self.at(362,252,4)
        self.solid('box',(0,-150,101),(1140,35,800),(151,96,59),1)
        self.shade(anchor-[0,131,0],187,155)
        self.model("mill",M.mill,anchor+[0,pulse*3,0],rot(2,.012*pulse))
        self.shade(self.at(304,438,-131),146,106,.71)
        basin=self.at(117,251,-23)
        self.shade(basin-[0,109,0],206,195)
        self.model("basin",M.enamel,basin,rot(0,.39)*1.24)
        for i,(x,y) in enumerate(FEED):
            if b.peppers[i].fed or i==g.drag:
                continue
            self.produce(i,x,y,14+i*9,rot(0,.55)@rot(1,.085*math.sin(i*3)),.69)
        for i in range(int(b.turns*16)):
            x=291+math.sin(i*2.4)*math.sqrt(i)*8
            y=407+math.cos(i*2.4)*math.sqrt(i)*2.3-i*.26
            self.solid('ball',self.at(x,y,34+i*.29),(14,8,14),RED,6)
        self.model('basin',M.enamel,self.at(304,396,24),I*.88)
        if g.spin:
            for i in range(9):
                f=(g.time*2+i/9)%1
                self.solid('ball',self.at(279+16*math.cos(i*5),305+89*f,72),(6,9,6),RED,6)
        knob=self.at(CRANK[0]+103*math.cos(b.angle),CRANK[1]+103*math.sin(b.angle),101)
        self.rod(anchor+[140,0,0],self.at(*CRANK,83),13,STEEL)
        self.rod(self.at(*CRANK,83),knob,12,STEEL)
        self.rod(knob,knob+[49,0,32],19,WOOD,9)
        if g.drag is not None:
            self.produce(g.drag,*g.cursor,279,rot(2,-.66),.78)
            self.hands.hold(1,self.at(*g.cursor,327),curl=.6)
        elif g.drop and g.time-g.drop[1]<.42:
            f=(g.time-g.drop[1])/.42
            self.produce(g.drop[0],362,61+f*72,211-f*150,rot(2,-1.3),.67*(1-f))
        else:
            self.hands.hold(1,knob+[32,0,18],curl=.6)

    def liquid(self,base,size):
        b=self.batch
        p=b.pot
        pixels=np.dstack((p.oil*.69,.5+.28*p.level,.5+p.speed[0]/198,.5+p.speed[1]/198))
        pixels=np.ascontiguousarray(np.clip(pixels*255,0,255),'B')
        buf=ffi.cast("void *",ffi.from_buffer(pixels))
        if self.flow is None:
            self.flow=rl.load_texture_from_image(rl.Image(buf,*pixels.shape[:2],1,rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8))
            rl.set_texture_filter(self.flow,rl.TEXTURE_FILTER_BILINEAR)
        else:
            rl.update_texture(self.flow,buf)
        def soup():
            m=M.Mesh()
            a,r=np.meshgrid(np.linspace(0,math.tau,97),np.linspace(.001,1,44))
            points=np.stack((np.sin(a)*r,r*0,np.cos(a)*r),-1)
            m.surface(points,RED,5,uv=.5+.5*points[:,:,[0,2]])
            return m
        self.model("soup",soup,base+np.array((0,-75+34*p.liquid,0))*size,np.diag([177,177,177])*size,
                   (1,b.burn/5,min(1,b.temp/80),b.flakes),self.flow)

    def pot(self,fill=False):
        g=self.game
        size=.84 if fill else 1.
        base=self.at(*( (232,185) if fill else POT))
        if fill:
            self.solid("box",(0,-125,69),(1130,26,596),(159,96,52),1)
            self.shade(base-[0,109,0],239,211)
        else:
            hinge=base-[0,122,0]
            self.firebox(hinge,.83,g.swing,min(1,self.batch.fuel))
        self.model("pan",M.pan,base,I*size)
        self.liquid(base,size)
        if fill:
            return
        self.logs()
        f=(g.time-g.wood)/.68
        if 0<=f<1:
            start=self.at(106,378,-116)
            entry=hinge+[0,-79,221]
            end=hinge+[0,-79,84]
            approach=min(1.,f*1.8)
            pos=start+(entry-start)*approach+(end-entry)*max(0.,(f-.55)/.45)
            self.model(('log',0),lambda:M.split_log(0),pos,rot(1,-.7*(1-f))*.85)
            self.hands.hold(-1,pos+[0,0,98],curl=.65)
        kick=(g.time-g.kick)/.68
        if 0<=kick<1:
            t=math.sin(math.pi*kick)
            foot=hinge+[210-240*t,-228+176*t,490-223*t]
            self.model("shoe",M.shoe,foot,rot(1,.29)@rot(0,.15))
        x,z=g.tip
        a=base+[x*150,-37,z*150]
        b=a+[249-55*x,199,398-85*z]
        # Wide, flat end remains in the pot, the handle tracks the wrist.
        shaft=along(a,b)
        length=math.dist(a,b)
        self.model("paddle",M.paddle,a,shaft*np.array([length*1.85,1,length*1.6]))
        self.hands.hold(1,a*.22+b*.78,curl=.45)
        if g.oiling:
            px,pz=g.oilspot
            stop=base+[px*167,-11,pz*167]
            neck=stop+[-15,98,0]
            self.rod(neck,stop,4,BRASS,0)
            self.rod(neck,neck+[-43,27,0],10,BRASS)
            self.rod(neck+[-43,27,0],neck+[-122,58,0],28,(158,137,25),14)
            self.hands.hold(-1,neck+[-84,46,0],curl=.48)

    def jar(self,base,scale,design,fill=.95,angle=0.,flakes=0,tilt=0.):
        def glass():
            m=M.Mesh()
            m.turn([(0,0),(65,0),(74,4),(77,13),(77,153),(73,164),(65,171),(66,185),(69,192),
                    (63,194),(60,186),(61,173)],(188,220,223),10,sides=72)
            return m
        def paper():
            m=M.Mesh()
            for a in (0,math.pi):
                m.turn([(77.7,27),(77.7,137)],CREAM,7,basis=rot(1,a),sides=58,arc=2.74)
            return m
        def lid():
            m=M.Mesh()
            m.turn([(0,184),(68,184),(71,187),(71,201),(68,204),(0,204)],BRASS,2,sides=64)
            for i in range(48):
                a=i*math.tau/48
                m.bar((71*math.sin(a),189,71*math.cos(a)),(71*math.sin(a),199,71*math.cos(a)),1.6,BRASS,2,6)
            return m
        R=rot(1,angle)*scale
        if fill>.001:
            def preserve():
                m=M.Mesh()
                m.turn([(0,0),(66,0),(72,.035),(73,.09),(73,.91),(71,.972),(69,1),
                        (62,.993),(48,.993),(0,.993)],RED,6,sides=72)
                return m
            self.model("preserve",preserve,base+[0,6*scale,0],
                       np.diag([1.,166*fill,1.])*scale,(tilt,0,0,flakes))
        self.model('glass',glass,base,R)
        if design:
            self.model('lid',lid,base,R)
            self.model('paper',paper,base,R,tex=self.label(design))

    def fill(self):
        g=self.game
        b=self.batch
        self.pot(True)
        bottom=self.at(618,367,-105)
        self.shade(bottom,108,97)
        self.jar(bottom,1,None,b.fill,flakes=b.flakes,tilt=b.jar_wave)
        for x,y,t,v in b.drips[-42:]:
            f=min(1.,(g.time-t)*3)
            self.solid("ball",self.at(x,y+100*f,180-276*f),(7+v*130,5,8),RED,6)
        x,y=b.centre
        a=self.at(x,y,18 if g.held and math.hypot((x-232)/135,(y-204)/102)<1 else 186)
        end=a+[161,85,134]
        def bowl():
            m=M.Mesh()
            m.turn([(0,-36),(25,-32),(46,-17),(50,-2),(49,3),(45,0),(38,-17),(22,-28),(0,-31)],STEEL,2)
            return m
        pour=float(not g.held and b.ladle>0)
        self.model("ladle",bowl,a,rot(2,b.tilt*.46+pour*.82))
        if b.ladle:
            self.solid("ball",a+[0,-22+b.ladle*82,0],(43,7,43),RED,6,rot(2,-b.tilt*.47),fx=(0,0,0,b.flakes))
            if not g.held:
                self.rod(a+[-17,-24,0],self.at(x,y+66,119),6,RED,6)
        self.rod(a+[38,0,0],end,6,STEEL)
        self.rod(.4*a+.6*end,end,12,WOOD,9)
        self.hands.hold(1,.17*a+.83*end,curl=.6)

    def pantry(self):
        from PIL import Image
        g=self.game
        if self.wall is None:
            with Image.open(art.ASSETS/"pantry.webp") as im:
                self.wall=texture(im.convert("RGBA"))
        def back():
            m=M.Mesh()
            m.surface(np.array([[[-400,-250,0],[400,-250,0]],[[-400,250,0],[400,250,0]]]),CREAM,13)
            return m
        self.model('back',back,(0,-14,-102),tex=self.wall)
        wood=(154,89,44)
        for x in (-364,364):
            self.solid("box",(x,0,-12),(38,580,207),wood,9)
        for k,y in enumerate((112,270,427)):
            self.solid('box',(0,250-y,-16),(723,20,192),wood,1)
            self.solid('box',(0,242-y,79),(723,7,6),(90,49,32),9)
            for x in (-318,318):
                self.solid('box',(x,215-y,3),(14,58,138),wood,9,rot(0,.35))
        for i in range(9):
            pt=np.array([-300+i*74,148.,-17])
            self.shade(pt,43,45)
            self.jar(pt,.38+(i%3)*.035,("Зимница","Од маало",i*3,0,i%5))
        for i in (-1,1):
            for j in range(3):
                pt=np.array([i*(245+39*j),-167.,0])
                self.solid('bar',pt,(18,75+10*j,18),(93,110,38) if i<0 else RED,14)
                self.solid('bar',pt+[0,75+10*j,0],(12,21,12),BRASS,2)
        jars=g.data.get("jars",[])
        for j,idx in enumerate(g.page()):
            pt=np.array([-266+j*133,-10.,0.])
            active=idx==g.index
            if active:
                self.solid('disc',pt+[0,3,0],(65,1,58),BRASS)
                pt[1]+=8+3*math.sin(g.time*3)
            self.shade(pt,59,46)
            self.jar(pt,.64 if active else .57,jars[idx]['design'],angle=g.rotation if active else 0,
                     flakes=jars[idx].get('flakes',0))
        if jars:
            self.jar(np.array([0.,-163.,17.]),.66,jars[g.index]['design'],angle=g.rotation)

    def toast(self):
        g=self.game
        f=min(1.,(g.time-g.bite)*1.6) if g.bite>=0 else 0.
        base=self.at(389,246+f*151,37)
        R=rot(2,.09+f*.23)* (1+f*.65)
        self.model("bread",M.loaf,base,R)
        for x,z in sorted(g.spread):
            self.solid('ball',base+R@np.array([x*32,39,z*32]),(28,6,27),RED,6,R,fx=(0,0,0,g.data["jars"][g.index].get("flakes",0)))
        self.hands.hold(-1,base+R@[-152,15,54],curl=.5)
        if g.bite<0:
            end=self.at(*g.cursor,165)
            self.solid('ball',end,(46,7,17),STEEL,2,rot(1,-.38))
            grip=end+[172,32,89]
            self.rod(end+[39,0,16],grip,11,WOOD,9)
            self.hands.hold(1,grip,curl=.6)
        else:
            self.hands.hold(1,base+R@[145,8,74],curl=.4)

    def character(self,who,frame):
        key=(who,frame)
        if key not in self.visitors:
            model,h=cast.visitor(who,self.atlas,frame)
            model.materials[0].shader=self.shader
            self.visitors[key]=(model,h)
        return self.visitors[key]

    def visitor(self):
        g=self.game
        k=g.guest
        who=g.who
        if k<=0:
            return
        frame=actions.code(actions.STAND,"bigwave" if who=="Мали" else "wave",8+2*(int(g.time*9)%8))
        model,h=self.character(who,frame)
        side=-1 if who in ('Баба','Студент') else 1
        top=np.array([side*(531-202*k),0.,0.])+[0,self.s*840+self.c*74,self.c*840-self.s*74]
        basis=rot(0,-math.asin(self.s))@rot(2,side*.18)@rot(1,-math.pi*.5-side*.37)
        zoom,dy=FRAMING[g.stage]
        top[0]/=zoom
        basis*=386/h/zoom
        self.draw(model,top-basis[:,1]*h,basis,(g.time,h*.65,side,0))

    def render(self,game,target,printing=False):
        if game.batch is not self.batch:
            for i in range(5):
                for key in (('pepper',i),('stem',i)):
                    if key in self.models:
                        rl.unload_model(self.models.pop(key))
            self.batch=game.batch
        self.game=game
        stage=5 if printing else game.stage
        theta=math.radians(56 if stage==6 and game.eating else ANGLE[stage])
        self.s,self.c=math.sin(theta),math.cos(theta)
        zoom,dy=FRAMING[stage]
        look=np.array([0,self.c,-self.s])*dy/zoom
        cam=rl.Camera3D(tuple(look+[0,self.s*1750,self.c*1750]),tuple(look),(0,1,0),500/zoom,rl.CAMERA_ORTHOGRAPHIC)
        near,far=rl.rl_get_cull_distance_near(),rl.rl_get_cull_distance_far()
        exterior=stage<6 and not printing
        if exterior:
            yard.draw(self,game.time)
        rl.begin_texture_mode(target)
        rl.clear_background((68,38,26,255))
        if exterior:
            rl.draw_texture_rec(self.yard.texture,(0,0,1440,-900),(0,0),rl.WHITE)
        rl.rl_set_clip_planes(.1,5500.)
        rl.begin_mode_3d(game.orbit.camera() if stage==0 else cam)
        rl.rl_disable_backface_culling()
        try:
            if stage==0:
                self.vec("view",[*game.orbit.eye[:2],game.time,game.orbit.eye[2]])
            else:
                self.vec("view",[self.s,self.c,game.time,0 if exterior else -2])
            if not exterior:
                self.wood()
            if stage==5:
                if printing:
                    self.solid('box',(0,0,-520),(1200,850,14),(113,63,38),1)
                self.solid('box',(0,-218,0),(1300,20,1200),(181,102,57),1)
                self.shade((0,-206,0),227,185)
                self.jar(np.array([0.,-206.,0.]),2.02,game.design,game.batch.fill,
                         game.rotation,game.batch.flakes)
            elif stage==6:
                self.toast() if game.eating else self.pantry()
            else:
                (self.roast,self.peel,self.grind,self.pot,self.fill)[stage]()
            self.hands.draw()
            if stage==0:
                rl.end_mode_3d()
                rl.begin_mode_3d(cam)
                self.vec("view",[self.s,self.c,game.time,-2])
            if not printing:
                self.visitor()
        finally:
            rl.rl_enable_backface_culling()
            rl.end_mode_3d()
            rl.rl_set_clip_planes(near,far)
            rl.end_texture_mode()

    def draw_frame(self,game):
        rl.end_mode_2d()
        try:
            self.render(game,self.target)
        finally:
            rl.begin_mode_2d(game.camera)
        rl.draw_texture_pro(self.target.texture,(0,0,1440,-900),(40,119,800,500),(0,0),0,rl.WHITE)

    def export(self,game,path):
        path.parent.mkdir(parents=True,exist_ok=True)
        target=rl.load_render_texture(2400,1500)
        try:
            self.render(game,target,True)
            im=rl.load_image_from_texture(target.texture)
            try:
                rl.image_flip_vertical(im)
                if not rl.export_image(im,str(path)):
                    raise OSError("Jar export failed")
            finally:
                rl.unload_image(im)
        finally:
            rl.unload_render_texture(target)
