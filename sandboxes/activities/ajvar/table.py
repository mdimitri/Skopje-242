"""Stove orbit and close cameras, model cache and kitchen choreography."""
import math
from pathlib import Path
import numpy as np
import pyray as rl
from PIL import Image, ImageDraw, ImageFont, ImageOps
import characterart
from .batch import JAR, POT, BITES
import gl3d
from . import art, cast, yard
from . import models as M
from .models import I, rot, along, STEEL, IRON, WOOD, CREAM, BRASS, BLACK, RED

ffi=rl.ffi
ROAST=((-86,-103,-.42),(89,-109,3.54),(-5,0,-.10),(-95,100,3.65),(95,104,-.51))
BASIN=(367,42,-157)  # x, z, rim height
FEED=[(116+(i%2)*12,220+27*i) for i in range(5)]
POT_Y=106
MOUTH=(362,91)
CRANK=(616,220)
ANGLE=(38,67,26,43,50,12,8)
FRAMING=((1,0),(.87,57),(.8,48),(1,0),(.86,49),(1,0),(.60,0),(1,0))


def landing_height(sx,b):
    level=-8+.84*(-75+34*b.pot.liquid)
    return level+(88-level)*min(1.,max(0.,(sx-354)/106))


def bowl_height(b,held):
    if b.in_pot and held and not b.pouring:
        rise=min(1.,max(0.,(math.dist(b.centre,POT)-73)/65))
        return 181.-(153.-landing_height(200,b))*(1.-rise*rise*(3.-2.*rise))
    return 181.


class Orbit:
    """Same pinhole camera in table units and metres, centred on the iron plate."""
    def __init__(self):
        self.pitch,self.yaw=23.,0.
        self.move(0,0)

    def move(self,vertical,horizontal,roasting=False):
        self.pitch=max(19.,min(52.,self.pitch+vertical))
        self.yaw=max(-32.,min(32.,self.yaw+horizontal))
        self.axes=rot(1,math.radians(self.yaw))@rot(0,-math.radians(self.pitch))
        self.eye=self.axes[:,2]*(668+max(0,self.yaw)*4 if roasting else 668)

    def camera(self,background=False):
        target=yard.ORIGIN if background else np.zeros(3)
        pos=target+self.eye*(yard.SCALE if background else 1.)
        return rl.Camera3D(tuple(pos),tuple(target),(0,1,0),yard.FOV,rl.CAMERA_PERSPECTIVE)

    def screen(self,x,z,h=27):
        u,v,w=self.axes.T@([x,h,z]-self.eye)
        return 400-yard.FOCAL*u/w,250+yard.FOCAL*v/w

    def plane(self,x,y,height=27):
        ray=self.axes@np.array([x-400,250-y,-yard.FOCAL])
        p=self.eye+ray*((height-self.eye[1])/min(-.01,ray[1]))
        return p[0],p[2]


def local(stage,x,y):
    zoom,dy=FRAMING[stage]
    return (x-400)/zoom+400,(y-250-dy)/zoom+250


def screen(stage,x,y):
    zoom,dy=FRAMING[stage]
    return (x-400)*zoom+400,(y-250)*zoom+250+dy


RIM_BASE=np.array([0.,-324.,208.])
RIM_SCALE=1.94


def rim_spots():
    for i in range(24):
        a=i*math.tau/24
        yield i,RIM_BASE+np.array([66*math.sin(a),194,66*math.cos(a)])*RIM_SCALE


def texture(im):
    buf=ffi.from_buffer(im.tobytes())
    raw=rl.Image(buf,im.width,im.height,1,rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
    tex=rl.load_texture_from_image(raw)
    rl.set_texture_filter(tex,rl.TEXTURE_FILTER_BILINEAR)
    return tex


def pepper_pick(batch,x,y):
    for i,p in enumerate(batch.peppers):
        cx,cy,a=ROAST[p.slot]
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
    def __init__(self,hero,court=None):
        self.court=court
        self.models={}
        self.labels={}
        self.batch=None
        self.shader=rl.load_shader_from_memory(*(Path(__file__).with_name('table.'+ext).read_text() for ext in ('vs','fs')))
        self.loc={k:rl.get_shader_location(self.shader,k) for k in ('rows[0]','skin[0]','fx','view','recipe')}
        if min(self.loc.values())<0:
            rl.unload_shader(self.shader)
            raise RuntimeError("Ajvar table shader failed")
        self.shimmer=rl.load_shader_from_memory(ffi.NULL,"""#version 330
in vec2 fragTexCoord;
uniform sampler2D texture0;
uniform vec4 heat, door;
out vec4 finalColor;
void main(){
    vec2 uv=fragTexCoord;
    vec2 p=(uv-heat.xy)*vec2(4.,3.8);
    float t=heat.z;
    vec2 d=(uv-door.xy)*vec2(7.5,6.8);
    float plume=heat.w*exp(-dot(p,p)*1.6)*door.z;
    plume+=door.w*heat.w*heat.w*exp(-dot(d,d)*1.25);
    float w=sin(77.*uv.x+9.*uv.y-3.*t);
    uv.x+=plume*.0033*sin(uv.y*111.-6.*t+2.*w);
    uv.y+=plume*.003*cos(93.*uv.x+37.*uv.y-5.*t+w);
    finalColor=texture(texture0,uv)+vec4(.061,.019,.001,0.)*plume;
}""")
        self.heat_loc=rl.get_shader_location(self.shimmer,"heat")
        self.door_loc=rl.get_shader_location(self.shimmer,"door")
        self.target=rl.load_render_texture(1440,900)
        rl.set_texture_filter(self.target.texture,rl.TEXTURE_FILTER_BILINEAR)
        self.yard=rl.load_render_texture(1440,900)
        self.atlas=gl3d.ped_atlas(2)
        self.hero=hero
        self.hands=None
        self.visitors={}
        self.flow=None
        self.wall=self.smear=None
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
        for t in (self.atlas,self.flow,self.wall,self.smear,*self.labels.values()):
            if t is not None:
                rl.unload_texture(t)
        rl.unload_shader(self.shimmer)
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

    def recipe(self,jar=None):
        b=self.batch
        if jar is None:
            self.vec("recipe",[b.flakes,b.pits,b.brown,0])
        else:
            self.vec("recipe",[jar.get("flakes",0),jar.get("pits",0),jar.get("brown",0),0])

    def at(self,x,y,h=0.):
        if self.game.stage==6:
            return np.array([x-400,h,(y-250+self.c*h)/self.s])
        sx,sy=screen(self.game.stage,x,y)
        d=yard.FOCAL/FRAMING[self.game.stage][0]-.48*h
        return self.orbit.eye+self.orbit.axes@np.array([sx-400,250-sy,-yard.FOCAL])*(d/yard.FOCAL)

    def bench(self,h):
        self.solid("box",(0,h-24,68),(1050,46,560),(152,93,55),1)
        self.solid("box",(0,h-11,337),(1048,20,19),(105,59,32),9)
        for side in (-1,1):
            self.solid("box",(side*461,h-156,197),(52,276,54),(121,74,43),9)
        self.model("towel",M.towel,(338,h+3,160))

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

        g=self.game
        f=min(1.,(g.time-g.wood)/.68)
        opening=base+np.array([0,-95,245])*size
        if g.carrying:
            x,y=g.cursor
            pos=g.orbit.eye+g.orbit.axes@np.array([x-400,250-y,-yard.FOCAL])*.83
            self.model(('log',0),lambda:M.split_log(0),pos,rot(1,-.32)*.65)
            self.hands.hold(-1,pos+[0,0,66],curl=.76)
        elif f<1 or g.door>=2:
            start=opening+[0,0,85]
            pos=start+(opening-start)*min(1.,f*1.8)
            pos[2]-=max(0.,(f-.55)/.45)*107*size
            self.model(('log',0),lambda:M.split_log(0),pos,rot(1,-.7*(1-f))*.85*size)
            if f<1:
                self.hands.hold(-1,pos+[0,0,98],curl=.65)
            else:
                self.model(('log',1),lambda:M.split_log(1),opening+[-51*size,-9,4],rot(1,math.pi/2)*.68*size)
        if (g.door==2 and f>.52) or g.time-g.match<.68:
            strike=max(0.,1.-(g.time-g.match)/.68)
            reach=(1.-f)/.48 if g.door==2 else 1.-strike
            reach=reach*reach*(3.-2.*reach)
            pt=opening+[28+168*reach,10+49*reach,20+40*reach]
            grip=pt+[70,-5,50]
            self.rod(pt,grip,4,CREAM,9)
            self.rod(pt+[34,0,24],grip,10,RED,2)
            self.solid("ball",pt,(5,6,5),RED)
            if strike:
                self.solid("ball",pt+[0,11,0],(7,15,7),BRASS,21,fx=(1,0,0,0))
            self.hands.hold(1,grip,curl=.65,size=647)
        kick=(g.time-g.kick)/.68
        if 0<=kick<1:
            t=math.sin(math.pi*kick)
            foot=base+np.array([210-240*t,-228+176*t,490-223*t])*size
            self.model("shoe",M.shoe,foot,rot(1,.29)@rot(0,.15))

    def logs(self):
        for i in range(5-int(self.game.carrying or self.game.door>=2)):
            pos=np.array([-409+39*(i%3),-198+32*(i//3),24+(i%3)*29])
            self.shade(pos-[0,14,0],58,96,.5)
            self.model(('log',i),lambda:M.split_log(i),pos,rot(1,-.38-.12*i)@rot(2,2+i*4)*.77)

    def roast(self):
        g=self.game
        self.firebox(np.zeros(3),1.,g.swing,g.fire)
        for i in range(5-g.logs-int(g.carrying or g.door>=2)):
            pos=np.array([-402+41*(i%3),-219+33*(i//3),16+(i%3)*31])
            self.shade(pos-[0,21,0],62,131,.48)
            self.model(('log',i),lambda:M.split_log(i),pos,rot(1,-.38-.12*i)@rot(2,2+i*4)*.85)
        self.shade((373,-241,48),158,119)
        bx,bz,rim=BASIN
        self.model("basin",M.enamel,(bx,rim,bz),I*.96)
        for i,p in enumerate(self.batch.peppers):
            x,y,a=ROAST[p.slot]
            if p.off:
                f=p.fall
                h=rim-49+10*i
                self.produce(i,bx+(i%2-.5)*18,bz+(i-2)*24,h+(99-h)*f*(2-f),
                             rot(1,-.28+i*.15)@rot(0,f*2.7),.76+.2*f)
                continue
            lift=72*p.lift+19*math.sin(p.turn)
            R=rot(1,-a)@rot(0,p.side*math.pi+p.turn+p.lift*2.7)
            if g.lift==i:
                x,y=g.carried
            else:
                self.shade((x+10,1,y-4),110,49,.86-.62*p.lift)
            self.produce(i,x,y,27+lift,R,.96)
        if g.started and not g.tending:
            x,z=g.orbit.plane(*g.cursor)
            if g.lift>=0:
                x,z=g.carried
            elif g.hot>=0:
                x,z,_=ROAST[self.batch.peppers[g.hot].slot]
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
        self.bench(-105)
        self.shade((0,-102,108),410,268,.58)
        self.solid('box',(0,-85,111),(622,38,386),(201,139,82),9)
        self.shade((0,-64,118),199,82,.61)
        juice=min(1.,.04+len(g.scraps)*.022)
        for i in range(10):
            a=2.4*i
            r=juice*(128 if i==0 else 8+20*(i%3==0))
            self.solid("disc",(117*math.sin(a),-63,157+65*math.cos(a)),(r,1,.56*r),
                       (171,51,13),27,rot(1,a),fx=(i,0,0,0))
        self.model("basin",M.enamel,(-365,-33,-43),I*.81)
        for i in range(self.batch.pepper+1,len(self.batch.peppers)):
            self.produce(i,90+(i%2)*8,182+i*10,-190,rot(1,.17*i),.57)
        R=rot(0,p.angle+math.pi/2-math.radians(self.orbit.pitch))
        self.produce(self.batch.pepper,402,221,47,R,1.51,True)
        if not p.core and math.cos(p.angle)>.77:
            for side in (-1,1):
                prev=None
                for j in range(13):
                    t=.14+j*.033
                    v=side*(.14+.09*math.sin(7*t)+.024*math.cos(31*t))
                    xx=402+(t-.5)*p.length*1.51
                    yy=221+((p.curve(t)+p.width*v)*math.cos(p.angle)+.42*p.width*math.sin(p.angle))*1.51
                    pt=self.at(xx,yy,108)
                    if prev is not None:
                        self.rod(prev,pt,4.2-.26*j,(249,178,101),0)
                    prev=pt
        for kind,i,x,y in peel_targets(p):
            if kind=='core':
                self.solid('ball',self.at(x,y,112),(13,8,14),(247,159,61),0)
            elif kind=='seed':
                pos=self.at(x,y,119)
                tilt=rot(0,.88)@rot(2,2.4*i)
                self.solid('ball',pos,(5.6,6.8,2.3),(224,148,48),0,tilt)
                self.solid('ball',pos+tilt@[0,0,1.3],(4.8,5.8,1.7),(255,230,149),0,tilt)
                self.solid('ball',pos+tilt@[0,-4,2.3],(1.,1.4,.9),(184,109,48),0,tilt)
        for j,(kind,k,x,y,t) in enumerate(g.scraps):
            a=j*2.399
            f=min(1.,(g.time-t)*3.1)
            tx=585+math.sin(a)*math.sqrt(j%46)*14
            ty=387+math.cos(a)*math.sqrt(j%46)*7
            life=math.sin(math.pi*f)
            sx,sy=screen(1,tx,ty)
            height=-52+2*(j%12)
            dx,dz=g.orbit.plane(sx,sy,height)
            pos=self.at(x,y,145)*(1-f)+np.array([dx,height,dz])*f+[0,77*life,0]
            if kind=="patch":
                self.model(("curl",k),lambda:M.curl(k),pos,rot(1,a)@rot(2,life*3))
            else:
                self.solid('ball',pos,(5,3,6) if kind=='seed' else (18,5,11),
                           CREAM if kind=='seed' else M.GREEN,0,rot(1,a)@rot(2,life*3))
        self.hands.hold(-1,self.at(402-p.length*.755-24,221,64),curl=.8,twist=12*math.sin(p.angle))
        x,y=g.cursor
        f=max(0.,1.-(g.time-g.tap)*4)
        self.hands.hold(1,self.at(x,y-38*math.sin(math.pi*f),191),point=True,curl=f,size=772)

    def grind(self):
        g=self.game
        b=self.batch
        pulse=math.sin(g.time*23)*min(1.,g.spin*6)
        anchor=np.array([-38.,-9.,53.])
        self.bench(-140)
        self.shade(anchor-[0,131,0],187,155)
        self.model("mill",M.mill,anchor+[0,pulse*3,0],rot(2,.012*pulse))
        self.shade((-98,-136,236),146,104,.71)
        basin=np.array([-319,-43,80])
        self.shade(basin-[0,109,0],206,195)
        self.model("basin",M.enamel,basin,rot(0,.23)*1.12)
        for i,(x,y) in enumerate(g.feed):
            if b.peppers[i].fed or i==g.drag:
                continue
            h=-66+i*29
            if i in g.fallen:
                sx,sy=screen(2,x,y)
                wx,wz=g.orbit.plane(sx,sy,-114)
                h=(yard.FOCAL/FRAMING[2][0]-np.dot(g.orbit.eye-[wx,-114,wz],g.orbit.axes[:,2]))/.48
                if g.drop and len(g.drop)==4 and g.drop[0]==i:
                    _,t,ax,ay=g.drop
                    f=min(1.,(g.time-t)/.37)
                    x,y=ax+(x-ax)*f,ay+(y-ay)*f*f-29*math.sin(math.pi*f)
                    h=279+(h-279)*f
            self.produce(i,x,y,h,rot(0,.55)@rot(1,.085*math.sin(i*3)),.69)
        self.model('basin',M.enamel,(-98,-72,246),I*.8)
        if b.turns:
            fill=b.turns/5
            top=-117+58*fill
            self.solid('ball',(-98,top-12,246),(85,18,85),RED,6)
            for k in range(23):
                r=67*math.sqrt(k/23)
                a=k*2.4
                self.solid('ball',(-98+r*math.sin(a),top+7-12*r/67,246+r*math.cos(a)),
                           (18+6*math.cos(k),7+3*math.sin(k),17),RED,6,rot(1,a))
            if g.spin:
                for k in range(8):
                    f=(g.time*4+k*.125)%1
                    self.solid('ball',(-123+11*math.sin(k*3),-13+(top+13)*f*f,166+65*f),(6,9,7),RED,6)
        for i,t in enumerate(g.spray):
            age=g.time-t
            # Deterministic trajectories from the rotating plate. Stray drops stick to the wood.
            a=2.4*i
            vx=math.cos(a)*(325 if i%4==0 else 127)
            vz=201+99*math.sin(5*a)
            vy=62+116*math.sin(a)
            impact=(vy+math.sqrt(vy*vy+2*1290*122))/1290
            f=min(age,impact)
            x=-123+vx*f
            z=165+vz*f
            y=-15+vy*f-645*f*f
            if math.hypot(x+98,z-246)<92 and y<-82:
                continue
            if z<342:
                r=3+i%5
                self.solid("ball",(x,y,z),(r,.92 if age>=impact else 1.42*r,r),RED,6)
        knob=self.at(CRANK[0]+103*math.cos(b.angle),CRANK[1]+103*math.sin(b.angle),101)
        self.rod(anchor+[140,0,0],self.at(*CRANK,83),13,STEEL)
        self.rod(self.at(*CRANK,83),knob,12,STEEL)
        self.rod(knob,knob+[49,0,32],19,WOOD,9)
        if g.drag is not None:
            self.produce(g.drag,g.cursor[0],g.cursor[1]-45,279,rot(2,-.66),.78)
            self.hands.hold(1,self.at(*g.cursor,327),curl=.6)
        elif g.drop and len(g.drop)==2 and g.time-g.drop[1]<.42:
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
                   (1,0,min(1,b.temp/80),0),self.flow)

    def pot(self,fill=False):
        g=self.game
        size=.84 if fill else 1.
        base=np.array([POT[0],-8.,POT[1]]) if fill else np.array([0.,POT_Y,0.])
        if fill:
            self.bench(-109)
            self.shade(base-[0,98,0],239,211)
        else:
            hinge=base-[0,122,0]
            self.firebox(hinge,.83,g.swing,g.fire)
        self.model("pan",M.pan,base,I*size)
        self.liquid(base,size)
        if fill:
            return
        self.logs()
        p=self.batch.pot
        for i,(dx,dz) in enumerate(p.drops):
            ix,iz=np.rint((np.array([dx,dz])+1)*(len(p.oil)-1)/2).astype(int)
            excess=p.oil[iz,ix]-p.amount
            if excess<.035:
                continue
            r=(3.8+i%6)*min(1.,excess*3)
            level=-75+34*p.liquid+11.9*p.level[iz,ix]
            pos=base+[177*dx,level+1.6,177*dz]
            self.solid("ball",pos,(r,1.8,r*.8),(255,190,28),2)
            self.solid("ball",pos+[-.3*r,1.5,0],(.27*r,.6,.17*r),CREAM,2)
        x,z=g.tip
        # A fixed-length paddle. Rest the blade against the bottom and shaft on the far rim.
        rest=g.rest
        a=base+np.array([150*x,-77,150*z])*(1-rest)+np.array([118,-98,-54])*rest
        direction=M.unit(np.array([.37-.27*x,1.,.34-.18*z])*(1-rest)+
                         np.array([.49,1.,-.12])*rest)
        length=319
        shaft=along(a,a+direction*length)
        self.model("paddle",M.paddle,a,shaft*np.array([length*1.57,1,length*1.56]))
        if not g.tending and not g.oiling:
            self.hands.hold(-1,a+direction*176,size=590,curl=.94,axis=direction,raised=True)
        if not g.tending:
            self.hands.hold(1,a+direction*259,size=645,curl=.94,axis=direction,raised=True)
        if g.oiling:
            px,pz=g.oilspot
            stop=base+[px*167,-11,pz*167]
            neck=stop+[-15,98,0]
            self.rod(neck,stop,4,BRASS,0)
            self.rod(neck,neck+[-43,27,0],10,BRASS)
            self.rod(neck+[-43,27,0],neck+[-122,58,0],28,(158,137,25),14)
            self.hands.hold(-1,neck+[-84,46,0],curl=.48)

    def jar(self,base,scale,design,fill=.95,angle=0.,tilt=0.,pitch=0.):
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
        R=rot(0,pitch)@rot(1,angle)*scale
        if fill>.001:
            def preserve():
                m=M.Mesh()
                m.turn([(0,0),(66,0),(72,.035),(73,.09),(73,.91),(71,.972),(69,1),
                        (62,.993),(48,.993),(0,.993)],RED,6,sides=72)
                return m
            self.model("preserve",preserve,base+R@[0,6,0],
                       R@np.diag([1.,166*fill,1.]),(tilt,0,0,0))
        self.model('glass',glass,base,R)
        if design:
            self.model('lid',lid,base,R)
            self.model('paper',paper,base,R,tex=self.label(design))

    def present_jar(self,design,fill,pantry=False):
        g=self.game
        scale=1.48 if pantry else 1.53
        pitch=g.tilt-(.07 if pantry else .26)
        pivot=np.array([0.,-79.,423.]) if pantry else np.array([0.,68.,166.])
        pivot[1]+=2.3*math.sin(2.2*g.time)
        wrist=rot(0,pitch)*scale
        base=pivot-wrist@[0,102,0]
        self.jar(base,scale,design,fill,g.rotation,pitch=pitch)
        # Alternate a supporting grip with a short sliding re-grip as the glass turns.
        for side in (-1,1):
            phase=4*g.rotation+(math.pi if side>0 else 0.)
            lift=(.5-.5*math.cos(phase))**2*g.regrip
            roll=.24*math.sin(phase)
            contact=wrist@rot(1,roll)
            point=[side*(78+21*lift),(39 if side<0 else 69)+17*lift,18-12*lift]
            axis=contact@np.array([.15*side*math.sin(phase),1.,.12*lift])
            self.hands.hold(side,base+contact@point,size=(993 if side<0 else 965)/.65,
                            curl=.93-.91*lift,axis=axis,jar=True)

    def residue(self,base,scale):
        g=self.game
        b=self.batch
        if not b.fill:
            return
        def lip():
            m=M.Mesh()
            m.turn([(60,187),(61,192),(63,195),(68,195),(70,192),(70,183),(67,179)],
                   RED,33,sides=12,arc=math.tau/24+.002)
            return m
        for i in g.rim:
            a=i*math.tau/24
            wet=1.-g.rubs[i]/(45 if b.overflow else 30)
            k=wet*(.66+.23*math.sin(5*a)+.11*math.sin(i*7.7))
            pose=rot(1,a)*scale
            self.model("lip",lip,base,pose,(k,i,b.overflow,b.fill))
            if k>.43 and (b.pits or i%3==0):
                self.solid("ball",base+pose@[2,195,65],np.array([2.4,.74,1.4])*scale,CREAM,0,rot(1,2.4*i))
            if b.overflow and math.cos(a)>.18:
                h=(9+min(92,b.overflow*530)*(.54+.46*math.cos(7*a)))*wet
                self.solid("ball",base+pose@[0,192-h*.5,71+min(7,h*.17)],
                           np.array([3+5*k,h*.55,4])*scale,RED,6,rot(1,a))

    def fill(self):
        g=self.game
        b=self.batch
        if g.wiping:
            self.jar(RIM_BASE,RIM_SCALE,None,b.fill)
            self.residue(RIM_BASE,RIM_SCALE)
            x,y=screen(4,*g.cursor)
            if not (175<x<605 and 125<y<445):
                x,y=623,332
            height=RIM_BASE[1]+194*RIM_SCALE
            cx,cz=self.orbit.plane(x,y,height)
            gap=abs(math.hypot(cx,cz-RIM_BASE[2])-66*RIM_SCALE)
            contact=np.array([cx,height,cz])
            cloth=contact+(self.orbit.eye-contact)*min(.37,.017+gap*.002)
            cloth[2]=max(65.,cloth[2])
            for j in range(4):
                offset=np.array([j*9-14,4*math.sin(j),j*3])
                self.solid("ball",cloth+offset,(14,10,31),CREAM,26,rot(1,.54))
            dirt=min(1.,sum(g.rubs)/500)
            if dirt:
                self.solid("ball",cloth+[-17,9,10],(12*dirt,3,21*dirt),RED,6)
            self.hands.hold(1,cloth+[26,20,10],size=630,curl=.5)
            self.hands.hold(-1,RIM_BASE+[-142,239,33],axis=np.array([0.,1.,0.]))
            return
        self.pot(True)
        bottom=np.array([JAR[0],-106.,JAR[1]])
        self.shade(bottom,108,97)
        self.jar(bottom,1,None,b.fill,tilt=b.jar_wave)
        self.residue(bottom,1.)
        for i,(x,z,t,v) in enumerate(b.drips[-56:]):
            f=min(1.,(g.time-t)*3)
            a=t*86
            r=5+v*310
            spread=13+19*math.sin(13*a)
            pos=np.array([x+spread*f*math.cos(a),144-249*f*f,z+spread*f*math.sin(a)])
            if f==1:
                self.solid("ball",pos-[0,1.5,0],(r*1.6,1.4,r*1.2),BRASS,27,rot(1,a))
            self.solid("ball",pos,(r,2+7*(1-f),r*.78),RED,6,rot(1,a))
            self.solid("ball",pos+[19*math.sin(a),1,15*math.cos(a)],(3,2,4),RED,6)
        x,z=b.centre
        a=np.array([x,bowl_height(b,g.held),z])
        if b.pouring:
            a+=np.array([32,0,0])
        end=a+[126,62,69]
        def bowl():
            m=M.Mesh()
            m.turn([(0,-36),(25,-32),(46,-17),(50,-2),(49,3),(45,0),(38,-17),(22,-28),(0,-31)],STEEL,2)
            return m
        pour=float(b.pouring)
        self.model("ladle",bowl,a,rot(2,b.tilt*.46+pour*.82))
        if b.ladle:
            self.solid("ball",a+[0,-22+b.ladle*82,0],(43,7,43),RED,6,rot(2,-b.tilt*.47))
            if b.pouring:
                foot=np.array([x,-92+164*b.fill if b.on_jar else -101,z])
                start=a+[-32,-32,0]
                prev=start
                for j in range(1,13):
                    f=j/12
                    wave=g.time*29-j*.89
                    pt=start+(foot-start)*f+[5*math.sin(wave)*f,0,4*math.cos(wave)]
                    self.rod(prev,pt,7+2*math.cos(wave),RED,6)
                    self.solid("ball",pt,(7,9,7),RED,6)
                    if j%3==0:
                        self.solid("ball",pt+[11*math.sin(wave),0,6],(2,4,2),BRASS,2)
                    prev=pt
        self.rod(a+[38,0,0],end,6,STEEL)
        self.rod(.4*a+.6*end,end,12,WOOD,9)
        self.hands.hold(1,.17*a+.83*end,curl=.6)

    def pantry(self):
        self.recipe({})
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
            self.recipe(jars[idx])
            self.jar(pt,.64 if active else .57,jars[idx]['design'],angle=g.rotation if active else 0)
        if jars:
            jar=jars[g.index]
            self.recipe(jar)
            self.present_jar(jar["design"],.95,True)

    def toast(self):
        g=self.game
        phase=min(1.,(g.time-g.bite)/.75) if g.bite>=0 else 0.
        f=math.sin(math.pi*phase)
        bites=g.bites+int(phase>=.5)
        if bites>=BITES:
            return
        base=self.at(389,246+f*151,37)
        R=rot(2,.09+f*.23)* (1+f*.65)
        self.solid("box",(0,-119,224),(1070,27,388),(132,77,43),1)
        self.shade((0,-103,133),225,149,.53)
        mask=g.spread.mask
        buf=ffi.cast("void *",ffi.from_buffer(mask))
        if self.smear is None:
            self.smear=rl.load_texture_from_image(rl.Image(buf,mask.shape[1],mask.shape[0],1,rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE))
            rl.set_texture_filter(self.smear,rl.TEXTURE_FILTER_BILINEAR)
        else:
            rl.update_texture(self.smear,buf)
        base+=R@[0,0,bites*22]
        self.recipe(g.data["jars"][g.index])
        self.model(("bread",bites),lambda:M.loaf(bites),base,R,tex=self.smear)
        self.hands.hold(-1,base+R@[-143,14,54-38*bites],curl=.5)
        if g.bite<0 and not bites:
            end=self.at(*g.cursor,165)
            self.solid('ball',end,(46,7,17),STEEL,2,rot(1,-.38))
            grip=end+[172,32,89]
            self.rod(end+[39,0,16],grip,11,WOOD,9)
            self.hands.hold(1,grip,curl=.6)
        else:
            self.hands.hold(1,base+R@[143,8,59-38*bites],curl=.4)

    def vapour(self,source,count,radius,rise,strength,colour):
        if strength<=0:
            return
        clock=self.game.time
        for i in range(count):
            phase=i*2.399
            age=(clock*(.32+.09*math.sin(phase))+i/count)%1
            r=radius*(.37+1.23*age)
            pos=source+np.array([radius*.46*math.sin(phase)+age*(39+26*math.sin(clock+phase)),
                                 age*rise,radius*.46*math.cos(phase)])
            fade=math.sin(age*math.pi)**.72*strength
            self.solid("disc",pos,(r,1,r*1.41),colour,28,self.orbit.axes@rot(0,math.pi/2),
                       fx=(fade,phase,age,0))

    def atmosphere(self):
        g=self.game
        steam=(255,239,210)
        if g.stage in (0,3) and g.fire:
            size=.83 if g.stage else 1.
            base=np.array([0.,POT_Y-122 if g.stage else 0.,0.])
            self.vapour(base+np.array([-211,224,-193])*size,16,63,148,.33*g.fire,(192,187,178))
            glow=.8+.15*math.sin(g.time*16)+.05*math.sin(g.time*37)
            self.solid("disc",base+np.array([0,-96,272])*size,(142,1,108),(255,106,13),29,
                       self.orbit.axes@rot(0,math.pi/2),fx=(1.65*g.fire*glow,0,0,0))
        if g.stage==0:
            for p in self.batch.peppers:
                x,z,_=ROAST[p.slot]
                if not p.off and p.lift<.1:
                    hot=p.heat[p.side]
                    strength=min(.39,.11*min(1.,g.elapsed/6)+hot*.27)*g.fire
                    self.vapour((x,33+72*p.lift,z),10,39,170,strength,
                                steam if hot<1.04 else (89,81,73))
                    self.vapour((x-18,38,z),4,19,123,.62*strength,(255,208,135))
        elif g.stage==1:
            self.vapour((-340,-6,-26),6,44,174,.13,steam)
        elif g.stage in (3,4):
            heat=max(0.,min(1.,(self.batch.temp-42)/35)) if g.stage==3 else .77
            base=(0,POT_Y-15,0) if g.stage==3 else (0,70,204) if g.wiping else (-207,-15,57)
            if g.stage==3:
                self.vapour(base,12,39,242,.23*heat,(255,199,119))
                if self.batch.temp>82:
                    self.vapour(base,16,63,224,.43,(104,82,72))
            for i in (-1,0,1):
                self.vapour((base[0]+i*71,base[1],base[2]-55*math.cos(i*4)),6,45,165,.16*heat,steam)

    def character(self,who,frame):
        key=(who,frame)
        if key not in self.visitors:
            model,h=cast.visitor(who,self.atlas,frame)
            model.materials[0].shader=self.shader
            self.visitors[key]=(model,h)
        return self.visitors[key]

    def render(self,game,target):
        if game.batch is not self.batch:
            for i in range(5):
                for key in (('pepper',i),('stem',i)):
                    if key in self.models:
                        rl.unload_model(self.models.pop(key))
            self.batch=game.batch
        self.game=game
        stage=game.stage
        self.hands.stain_fingers(len(game.scraps) if stage==1 else 0)
        theta=math.radians(56 if stage==6 and game.eating else ANGLE[stage])
        self.s,self.c=math.sin(theta),math.cos(theta)
        zoom,dy=FRAMING[7 if game.eating else stage]
        look=np.array([0,self.c,-self.s])*dy/zoom
        cam=rl.Camera3D(tuple(look+[0,self.s*1750,self.c*1750]),tuple(look),(0,1,0),500/zoom,rl.CAMERA_ORTHOGRAPHIC)
        near,far=rl.rl_get_cull_distance_near(),rl.rl_get_cull_distance_far()
        self.orbit=game.orbit
        exterior=stage<6
        yard.draw(self,game.time)
        rl.begin_texture_mode(target)
        rl.clear_background((68,38,26,255))
        rl.draw_texture_rec(self.yard.texture,(0,0,1440,-900),(0,0),rl.WHITE)
        rl.rl_set_clip_planes(.1,5500.)
        rl.begin_mode_3d(game.orbit.camera() if exterior else cam)
        rl.rl_disable_backface_culling()
        try:
            if exterior:
                self.vec("view",[*game.orbit.eye[:2],game.time,game.orbit.eye[2]])
            else:
                self.vec("view",[self.s,self.c,game.time,-2])
            if stage!=6:
                self.recipe()
            if stage==5:
                self.bench(-119)
                self.shade((0,-116,136),215,142)
                self.model("basin",M.enamel,(-306,-29,42))
                for i in range(3):
                    self.solid("bar",(252,-113+i*9,88),(52,8,52),BRASS,2)
                self.present_jar(game.design,game.batch.fill)
            elif stage==6:
                self.toast() if game.eating else self.pantry()
            else:
                (self.roast,self.peel,self.grind,self.pot,self.fill)[stage]()
            self.hands.draw()
            if exterior:
                rl.rl_disable_depth_mask()
                try:
                    self.atmosphere()
                finally:
                    rl.rl_enable_depth_mask()
        finally:
            rl.rl_enable_backface_culling()
            rl.end_mode_3d()
            rl.rl_set_clip_planes(near,far)
            rl.end_texture_mode()

    def draw_frame(self,game):
        rl.end_mode_2d()
        try:
            self.render(game,self.target)
            if game.stage not in game.snaps and not game.tending:
                if game.stage==0 and self.batch.roasted>=.31:
                    game.snaps[0]=self.snapshot(False)
                elif game.stage==3 and game.mixing and self.batch.pot.amount>.12:
                    game.snaps[3]=self.snapshot(True)
        finally:
            rl.begin_mode_2d(game.camera)
        hot=game.stage in (0,3) and game.fire>0
        if hot:
            x,y=game.orbit.screen(0,0,90 if game.stage==0 else 146)
            field=ffi.new("float[]",[x/800,1-y/500,game.time,game.fire])
            rl.set_shader_value(self.shimmer,self.heat_loc,field,rl.SHADER_UNIFORM_VEC4)
            scale=.83 if game.stage==3 else 1.
            dx,dy=game.orbit.screen(0,245*scale,-78)
            mask=ffi.new("float[]",[dx/800,1-dy/500,.22,2.])
            rl.set_shader_value(self.shimmer,self.door_loc,mask,rl.SHADER_UNIFORM_VEC4)
            rl.begin_shader_mode(self.shimmer)
        rl.draw_texture_pro(self.target.texture,(0,0,1440,-900),(40,119,800,500),(0,0),0,rl.WHITE)
        if hot:
            rl.end_shader_mode()

    @staticmethod
    def photo_pixels(target):
        im=rl.load_image_from_texture(target.texture)
        try:
            rl.image_flip_vertical(im)
            rl.image_format(im,rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
            pixels=bytes(ffi.buffer(im.data,im.width*im.height*4))
            return Image.frombytes("RGBA",(im.width,im.height),pixels).convert("RGB")
        finally:
            rl.unload_image(im)

    def snapshot(self,cooking):
        # A separate camera at the same stove. Nothing is written until the jar is saved.
        eye=np.array([(-1 if cooking else 1)*975.,514. if cooking else 377.,-246.])
        focus=np.array([0.,169. if cooking else 109.,157.])
        def camera(k,offset):
            return rl.Camera3D(tuple(eye*k+offset),tuple(focus*k+offset),(0,1,0),43,rl.CAMERA_PERSPECTIVE)
        target=rl.load_render_texture(960,960)
        back=rl.load_render_texture(960,960)
        near,far=rl.rl_get_cull_distance_near(),rl.rl_get_cull_distance_far()
        try:
            yard.draw(self,self.game.time,back,rl.Camera3D((0,2.4,-1.65),(.63 if cooking else -.63,1.2,-4.65),(0,1,0),43,rl.CAMERA_PERSPECTIVE))
            rl.begin_texture_mode(target)
            rl.clear_background(rl.BLACK)
            rl.draw_texture_rec(back.texture,(0,0,960,-960),(0,0),rl.WHITE)
            rl.rl_set_clip_planes(.1,5500.)
            rl.begin_mode_3d(camera(1.,0.))
            rl.rl_disable_backface_culling()
            try:
                self.vec("view",[eye[0],eye[1],self.game.time,eye[2]])
                self.recipe()
                self.pose_for_photo(cooking)
            finally:
                rl.rl_enable_backface_culling()
                rl.end_mode_3d()
                rl.rl_set_clip_planes(near,far)
                rl.end_texture_mode()
            return self.photo_pixels(target)
        finally:
            rl.unload_render_texture(back)
            rl.unload_render_texture(target)

    def pose_for_photo(self,cooking):
        frame=characterart.SNIP_BASE+2
        (pos,uv,col,norm),grip=gl3d.ped_visual(100+self.hero,0,frame,0,2,True)
        col=col.copy()
        col[:,3]=8
        player=gl3d.make_model(pos,uv,col,norm)
        player.materials[0].shader=self.shader
        gl3d.set_texture(player,self.atlas)
        basis=rot(1,math.pi/2)*(1.21 if cooking else 1.12)/yard.SCALE
        feet=np.array([0.,-238.,393.])
        try:
            self.shade(feet+[0,2,0],149,102)
            self.draw(player,feet,basis,(0,0,0,0))
        finally:
            rl.rl_draw_render_batch_active()
            rl.unload_model(player)
        hand=feet+basis@np.mean([grip[0],grip[2]],axis=0)
        self.model("stove",M.stove,np.zeros(3),I,(1,0,0,0))
        self.model("door",M.door,(-73,-97,245))
        self.shade((0,-236,0),310,285)
        if cooking:
            base=np.array([0.,122.,0.])
            self.model("pan",M.pan,base)
            self.liquid(base,1.)
            root=base+np.array([self.game.tip[0]*133,-64,self.game.tip[1]*133])
            length=np.linalg.norm(hand-root)+88
            self.model("paddle",M.paddle,root,along(root,root+M.unit(hand-root)*length)*[length*1.57,1,length*1.56])
        else:
            for i,p in enumerate(self.batch.peppers):
                x,z,a=ROAST[p.slot]
                if p.off and self.game.stage==0:
                    continue
                self.vec("skin[0]",[v for patch in p.patches for v in (*patch,0.)])
                R=rot(1,-a)@rot(0,p.side*math.pi)
                origin=(x,32,z)
                self.model(("pepper",i),lambda:M.pepper(p),origin,R,(p.heat[0],p.heat[1],p.phase,0))
                self.model(("stem",i),lambda:M.stem(p),origin,R)
            for side in (-1,1):
                self.rod(hand,[95+side*25,58,104],5,STEEL)
            self.rod(hand,hand+[0,19,24],12,WOOD,9)

    def mosaic(self,game,portrait):
        # Stage shortcuts in QC may have skipped one or both camera triggers.
        for stage in (0,3):
            if stage not in game.snaps:
                game.snaps[stage]=self.snapshot(stage==3)
        page=Image.new("RGB",(2048,2048),"#fff5df")
        draw=ImageDraw.Draw(page)
        page.paste(ImageOps.fit(portrait,(1144,1616),Image.Resampling.LANCZOS),(62,62))
        for i,stage in enumerate((0,3)):
            page.paste(ImageOps.fit(game.snaps[stage],(752,794),Image.Resampling.LANCZOS),(1234,62+i*822))
        draw.text((64,1706),"Skopje 242",font=ImageFont.truetype(str(art.FONTS[0]),158),fill="#962d1d")
        draw.text((1976,1781),"СЕЗОНА НА АЈВАР",anchor="ra",font=ImageFont.truetype(str(art.FONTS[1]),49),fill="#274838")
        draw.text((1976,1872),game.design[0],anchor="ra",font=ImageFont.truetype(str(art.FONTS[2]),42),fill="#713c2e")
        draw.rounded_rectangle((69,1974,1979,1982),4,fill="#d69347")
        return page

    def still_life(self,game,target,back,blur):
        eye=np.array([0.,307.,827.])
        focus=np.array([0.,41.,0.])
        def camera(scale,offset):
            return rl.Camera3D(tuple(eye*scale+offset),tuple(focus*scale+offset),(0,1,0),40,rl.CAMERA_PERSPECTIVE)
        yard.draw(self,game.time,back,camera(yard.SCALE,yard.ORIGIN))
        rl.gen_texture_mipmaps(ffi.addressof(back.texture))
        rl.set_texture_filter(back.texture,rl.TEXTURE_FILTER_TRILINEAR)
        rl.begin_texture_mode(target)
        rl.clear_background(rl.BLACK)
        rl.begin_shader_mode(blur)
        rl.draw_texture_rec(back.texture,(0,0,2048,-2048),(0,0),rl.WHITE)
        rl.end_shader_mode()
        near,far=rl.rl_get_cull_distance_near(),rl.rl_get_cull_distance_far()
        rl.rl_set_clip_planes(1.,5000.)
        rl.begin_mode_3d(camera(1.,0.))
        rl.rl_disable_backface_culling()
        try:
            self.vec("view",[eye[0],eye[1],game.time,eye[2]])
            self.solid("box",(0,-160,80),(1344,46,850),(152,93,57),1,fx=(1,0,0,0))
            self.model("linen",M.linen,(0,-131,0),rot(1,-.28))
            self.recipe()
            self.jar(np.array([0.,-131.,0.]),1.86,game.design,game.batch.fill)
            for i,(x,z,a) in enumerate(((226,75,.39),(265,-39,-.63),(-249,-92,2.4))):
                p=game.batch.peppers[i]
                self.shade((x,-125,z),96,46,.65)
                self.vec('skin[0]',[v for patch in p.patches for v in (*patch,0.)])
                self.model(('pepper',i),lambda:M.pepper(p),(x,-103,z),rot(1,a)*.88,
                           (.51,.86 if i==0 else .32,p.phase,0))
                self.model(('stem',i),lambda:M.stem(p),(x,-103,z),rot(1,a)*.88)
            for x,z in [(-204,32),(-270,74)]:
                self.shade((x,-126,z),66,47,.66)
                self.model('garlic',M.garlic,(x,-128,z),rot(1,x))
            spoon=np.array([-185.,-109.,158.])
            self.shade(spoon-[0,17,0],78,63,.68)
            self.model("serving spoon",M.serving_spoon,spoon,rot(1,1.21))
            self.solid("ball",spoon+[0,7,0],(31,13,43),RED,6,rot(1,1.21))
        finally:
            rl.rl_enable_backface_culling()
            rl.end_mode_3d()
            rl.rl_set_clip_planes(near,far)
            rl.end_texture_mode()

    def export(self,game,path):
        path.parent.mkdir(parents=True,exist_ok=True)
        blur=rl.load_shader_from_memory(ffi.NULL,Path(__file__).with_name('photo.fs').read_text())
        target=rl.load_render_texture(2048,2048)
        back=rl.load_render_texture(2048,2048)
        try:
            self.still_life(game,target,back,blur)
            page=self.mosaic(game,self.photo_pixels(target))
            page.save(path,format="JPEG",quality=96,subsampling=0,optimize=True)
        finally:
            rl.unload_shader(blur)
            rl.unload_render_texture(back)
            rl.unload_render_texture(target)
