"""Solo pressure washing. All spray and paint coordinates are in the car's local space."""
import math

import numpy as np
import pyray as rl

import characterart
import font
import gl3d
import wash_audio
import wash_flow
import wash_finish

V = rl.Vector3
UP = V(0, 1, 0)
CYAN = rl.Color(61, 231, 248, 255)
DARK = rl.Color(8, 24, 43, 235)
PLANS = ((45, 150), (90, 300), (150, 500))
TARGET = .90


def garages(world, cam):
    """Standard bay for players who skipped the optional Ultra download."""
    for name, (x, z, a) in world.wash_bays.items():
        if name in world.ultra_bays or (cam.target.x-x)**2 + (cam.target.z-z)**2 > 260**2:
            continue
        rl.rl_push_matrix()
        rl.rl_translatef(x, world.ground_y(x,z), z)
        rl.rl_rotatef(-math.degrees(a), 0,1,0)
        rl.draw_cube(V(0,3.8,0), 8.5,.28,6.4, DARK)
        for side in (-1,1):
            rl.draw_cube(V(0,1.55,side*2.96),8,4,.14,rl.DARKBLUE)
            rl.draw_cube(V(0,2.1,side*2.96),8,1.65,.17,rl.SKYBLUE)
            rl.draw_cube(V(side*4,3.5,0),.3,.46,6.3,CYAN)
            for i in range(-4,5,2):
                rl.draw_cube(V(i,1.6,side*2.96),.23,4,.3,rl.LIGHTGRAY)
            rl.draw_cube(V(-2,1.3,side*2.7),.7,1.3,.4,rl.GRAY)
        rl.rl_pop_matrix()


def markers(sim, cam, sw, sh):
    fx, fz = sim.focus()[:2]
    for x,z,_ in sim.w.wash_bays.values():
        if (x-fx)**2+(z-fz)**2 > 85**2:
            continue
        pos = V(x,sim.w.ground_y(x,z)+5+.18*math.sin(rl.get_time()*4),z)
        if rl.vector3_dot_product(rl.vector3_subtract(pos,cam.position),rl.vector3_subtract(cam.target,cam.position)) <= 0:
            continue
        q = rl.get_world_to_screen_ex(pos,cam,sw,sh)
        if 0 < q.x < sw and 0 < q.y < sh:
            rl.draw_poly(q,3,18,90,DARK)
            rl.draw_poly(q,3,13,90,CYAN)


class Coating:
    """10 cm cells shared across seams, trim and rims. Score the exposed skin only."""
    def __init__(self, pos):
        self.dirt = np.ones((32,32,72), np.float32)
        self.foam = np.zeros_like(self.dirt)
        self.wet = np.zeros_like(self.dirt)
        self.film = np.zeros_like(self.dirt)
        self.grid = np.indices(self.dirt.shape, dtype=np.float32)
        # Sample a surface once per visible grid column from above and the four sides.
        tri = pos.reshape(-1,3,3)
        p = np.vstack((pos,tri.mean(1)))
        x,y,z = np.floor(p*10+[36,1,16]).astype(int).T
        skin = np.zeros_like(self.foam,bool)
        skin[z.clip(0,31),y.clip(0,31),x.clip(0,71)] = True
        outer = np.zeros_like(skin)
        for axis in range(3):
            for sign in ((-1,) if axis == 1 else (-1,1)):
                view = [slice(None)]*3
                view[axis] = slice(None,None,sign)
                a = skin[tuple(view)]
                outer[tuple(view)] |= a & (a.cumsum(axis)==1)
        self.skin = outer
        self.surface = np.nonzero(outer)
        self.pixels = np.full((*self.dirt.shape,4),255,np.uint8)
        self.pixels[...,1:3] = 0
        self.pixels[...,3] = 128
        # Adjacent runnels have different speeds so foam fingers form under a patch.
        self.mobility = .52+.92*np.random.default_rng(242).random(72)
        self.stripped = 0.
        self.routing(outer)
        self.rng = np.random.default_rng()

    def routing(self, outer):
        # Descend the bodywork, crossing one-cell seams. On roofs flow out to the sides.
        cells = np.column_stack(self.surface)
        z,y,x = self.surface
        dest = cells.copy()
        remaining = np.ones(len(z),bool)
        side = np.where(z<16,-1,1)
        for vertical,across in ((-1,0),(-1,1),(-1,-1),(0,1)):
            a,b = z+across*side,y+vertical
            ok = remaining & (b>=0) & (a>=0) & (a<32) & outer[a.clip(0,31),b,x]
            dest[ok,0],dest[ok,1] = a[ok],b[ok]
            remaining[ok] = False
        self.edges = remaining
        self.down = tuple(dest[~remaining].T)
        self.outlets = (cells[remaining,::-1]+.5-[36,1,16])*.1
        self.outlets[:,1] = np.maximum(.06,self.outlets[:,1])
        self.pool = np.zeros((len(self.outlets),2))

    def advance(self,dt):
        dt = min(dt,.1)
        for i,(field,speed) in enumerate(((self.wet,4.6),(self.foam,1.05))):
            moving = np.maximum(field[self.surface]-.12,0)*speed*dt*self.mobility[self.surface[2]]
            field[self.surface] -= moving
            np.add.at(field,self.down,moving[~self.edges])
            self.pool[:,i] += moving[self.edges]
            field *= math.exp(-dt*(.39 if i==0 else .024))
        self.pixels[...,1] = np.minimum(255,self.foam*255)
        self.pixels[...,2] = np.minimum(255,self.wet*255)
        mass = self.pool.sum(axis=1)
        drops = mass>.35
        if drops.any():
            f = self.pool[drops,1]/mass[drops]
            self.pool[drops] -= self.pool[drops]*(.35/mass[drops,None])
            return self.outlets[drops]+self.rng.uniform(-.035,.035,(len(f),3)),f

    def spray(self, hit, soap, dt):
        z,y,x = self.grid
        d2 = (z-15.5-10*hit.z)**2+(y-.5-10*hit.y)**2+(x-35.5-10*hit.x)**2
        radius2 = 10.24 if soap else 8.41
        mask = d2 < radius2
        self.film[mask] = np.maximum(0,self.film[mask])
        strength = dt*np.minimum(1,(radius2-d2[mask])/(radius2*.58))
        self.wet[mask] = np.minimum(1.7,self.wet[mask]+strength*8)
        if soap:
            falloff = np.clip((radius2-d2[mask])/(radius2*.85),0,1)
            self.foam[mask] = np.minimum(1.6,self.foam[mask]+strength*10*falloff**2)
        else:
            before = self.foam[self.surface].sum()
            rate = np.where(self.foam[mask]>.05,3.,1.)
            self.dirt[mask] = np.maximum(0,self.dirt[mask]-strength*rate)
            self.foam[mask] = np.maximum(0,self.foam[mask]-strength*2.7)
            self.stripped = float(before-self.foam[self.surface].sum())
        self.pixels[...,0] = self.dirt*255
        self.pixels[...,1] = np.minimum(255,self.foam*255)
        return 1-float(self.dirt[self.surface].mean())


VS = """#version 330
in vec3 vertexPosition;
in vec2 vertexTexCoord;
in vec4 vertexColor;
uniform mat4 mvp;
out vec3 p;
out vec3 paint;
out vec2 uv;
void main(){
    p=vertexPosition;
    paint=vertexColor.rgb;
    uv=vertexTexCoord;
    gl_Position=mvp*vec4(p,1.);
}"""

COMMON = """#version 330
in vec3 p;
in vec3 paint;
in vec2 uv;
uniform sampler2D texture0;
uniform vec3 eye;
uniform float time;
out vec4 color;
float noise(vec2 v){
    vec3 a=fract(v.xyx*.1031);
    a+=dot(a,a.yzx+33.33);
    return fract((a.x+a.y)*a.z);
}
float bubbles(vec2 v){
    vec2 k=floor(v);
    vec2 u=fract(v)-.5;
    float d=length(u+.14*(vec2(noise(k),noise(k+8.))-.5));
    return smoothstep(.26,.39,d)*(1.-smoothstep(.39,.46,d))*noise(k+16.);
}
"""

FS = COMMON + """
uniform sampler2D texture1;
uniform float reveal;
vec4 sliceAt(vec3 q,float z){
    return texture(texture1,vec2(q.x,q.y+32.*z)/vec2(72,1024));
}
void main(){
    if(uv.x==0. && uv.y==-1.) { color=vec4(paint,1.); return; }
    vec3 q=clamp(p*10.+vec3(36,1,15.5),vec3(.5,.5,0),vec3(71.5,31.5,30.99));
    vec4 coat=mix(sliceAt(q,floor(q.z)),sliceAt(q,ceil(q.z)),fract(q.z));
    vec3 n=normalize(cross(dFdx(p),dFdy(p)));
    vec2 st=vec2(p.x+p.z,p.y+.51*p.z);
    float grain=noise(floor(st*173.));
    // Orange peel clearcoat, raised dry silt and isolated beads on rinsed panels.
    vec2 cell=st*71.;
    vec2 d=fract(cell)-.5+.32*(vec2(noise(floor(cell)),noise(floor(cell)+7.))-.5);
    float bead=(1.-smoothstep(.05,.24,length(d)))*step(.69,noise(floor(cell)+12.))*coat.b;
    vec3 micro=vec3(grain-.5,noise(floor(st*211.))-.5,noise(floor(st*87.))-.5);
    n=normalize(n+micro*(.009+.21*coat.r+.09*coat.g)+vec3(d.x,d.y,d.x)*bead*2.7);
    vec3 r=reflect(normalize(p-eye),n);
    float lane=floor(st.x*42.);
    float seed=noise(vec2(lane,3.8));
    float path=fract(st.x*42.+.09*sin(17.*p.y+lane))-.5;
    float tail=fract(p.y*(2.5+seed)+time*(.8+seed)+seed);
    float run=(1.-smoothstep(.01,.13,abs(path)))*(1.-smoothstep(.01,.42,tail))
              *smoothstep(.28,.92,seed)*(1.-abs(n.y));
    float wet=coat.b;
    float finish=coat.a*2.-1.;
    float panel=smoothstep(.85,1.,uv.x)*(1.-step(1.6,uv.x));
    float wax=max(0.,-finish)*panel;
    float shine=max(0.,finish)*panel;
    vec3 clean=paint;
    if(uv.x>2.5) clean*=texture(texture0,uv-vec2(3,0)).rgb;
    float spec=uv.x<.1?.11:.53;
    vec3 fill=normalize(vec3(0.,3.75,sign(p.z)*1.9)-p);
    clean*=.76+.18*n.y+.32*max(0.,dot(fill,n));
    clean+=vec3(.11,.17,.21)*max(0.,r.y)*spec;
    vec2 ceiling=p.xz+(3.75-p.y)*r.xz/max(.01,r.y);
    float lamp=(1.-smoothstep(.09,.27,abs(abs(ceiling.y)-1.9+wet*.09*run)))
              *(1.-smoothstep(3.,3.45,abs(ceiling.x)))*step(.01,r.y);
    float glint=pow(max(0.,dot(r,fill)),26.);
    clean+=vec3(.82,.94,1.)*(lamp+.45*glint)*(spec+.3*wet);
    vec2 wall=p.xy+r.xy*(8.-abs(p.z))/max(.05,abs(r.z));
    float strip=exp(-6.*abs(wall.y-2.4));
    float reflection=.65+.35*cos(wall.x*3.3);
    clean=clean*(1.+shine*.12)+shine*(vec3(.12,.19,.24)*reflection+
          vec3(.88,.96,1.)*(strip*.75+lamp*.46+.42*glint));
    clean=mix(clean,vec3(.96,.88,.76),wax*(.49+.08*sin(92.*st.x+3.*sin(24.*st.y))+.20*grain));
    float streak=sin(p.x*23.+p.y*6.+sin(p.z*18.))+sin(p.z*12.+p.y*17.);
    vec3 mud=vec3(.34,.235,.14)*(.82+.24*n.y+.37*grain+.073*streak);
    float grime=clamp(.19+.42*(1.-smoothstep(.07,.87,p.y))+.21*grain+.071*streak,.04,.96);
    vec3 base=mix(clean,mud,grime*coat.r);
    base+=smoothstep(.24,.91,wet)*(.20*run+.065*bubbles(st*39.));
    float mark=reveal*smoothstep(.03,.25,coat.r);
    base=mix(base,vec3(1.,.51,.06),mark*(.45+.17*sin(46.*(p.x+p.y+p.z)+time*3.)));
    float foam=smoothstep(.065,.48,coat.g*(1.+.38*run+.25*streak)+.10*(grain-.5));
    vec3 froth=vec3(.67,.75,.81)+.13*grain+.1*n.y-.19*bubbles(st*32.);
    base+=bead*vec3(.39,.55,.63)*(.5+glint);
    vec3 rgb=mix(base,froth,foam*(1.-.6*mark));
    vec3 bright=max(vec3(0.),rgb-.78);
    color=vec4(min(rgb,vec3(.78))+.22*bright/(.22+bright),1.);
}"""

FLOOR = COMMON + """
uniform sampler2D texture1;
void main(){
    vec2 pt=p.xz;
    float grit=noise(floor(pt*241.));
    vec2 grout=abs(fract(pt)-.5);
    float seam=smoothstep(.484,.5,max(grout.x,grout.y));
    vec3 base=vec3(.34,.38,.4)*(.93+.16*grit-.28*seam+.065*noise(floor(pt)));
    vec3 surface=texture(texture0,clamp(pt/16.+.5,.003,.997)).rgb;
    vec2 wet=surface.rg;
    base*=1.-.27*surface.b;
    float ripple=sin(pt.x*42.+sin(pt.y*13.)+time*5.)*.03;
    float erosion=noise(floor(pt*28.))*grit;
    float scale=.067*(1.-wet.x)+.021;
    vec3 bump=normalize(vec3((grit-.5)*scale+ripple,1.,(erosion-.22)*scale));
    base*=1.-.21*erosion-.16*seam;
    vec3 r=reflect(normalize(p-eye),bump);
    float gleam=pow(abs(sin(6.*r.z+3.*r.x+ripple)),39.);
    base=mix(base,base*.57+vec3(.09,.17,.21)+gleam*.41,smoothstep(.01,.45,wet.x+.21*surface.b));
    base=mix(base,vec3(.72,.79,.84)+grit*.1-.22*bubbles(pt*28.),
             smoothstep(.02,.48,wet.y*(.72+.65*grit)));
    vec2 uvShadow=vec2(pt.x,-pt.y)/18.+.5;
    float lit=0.;
    for(int i=-2;i<=2;i++)
        for(int j=-2;j<=2;j++)
            lit+=texture(texture1,uvShadow+vec2(i,j)*.0024).r*.04;
    float pool=exp(-.073*dot(pt,pt));
    base*=(.65+.54*pool)*(.34+.66*lit);
    base+=vec3(.045,.054,.06)*lit*exp(-2.*pow(abs(abs(pt.y)-1.9),2.));
    color=vec4(base,1.);
}"""


# Each anchor stays on its triangle as the camera moves. Growing foam crowns
# stretch downwards under gravity before the coating sheds free-falling drops.
SUDS_VS = """#version 330
in vec3 vertexPosition;
in vec2 vertexTexCoord;
in vec4 vertexColor;
uniform mat4 mvp;
uniform sampler2D texture0;
uniform vec3 eye;
uniform float time;
out vec2 disc;
out float tone;
void main(){
    vec3 p=vertexPosition;
    vec3 q=clamp(p*10.+vec3(36,1,16),vec3(.5,.5,.5),vec3(71.5,31.5,31.5));
    float load=texture(texture0,vec2(q.x,q.y+32.*floor(q.z))/vec2(72,1024)).g;
    float phase=fract(time*(.14+.16*vertexColor.g)+vertexColor.b);
    float mass=smoothstep(.04,.94,load);
    float radius=(.012+.031*vertexColor.r)*mass*(1.-smoothstep(.85,1.,phase));
    vec3 view=normalize(eye-p);
    vec3 right=normalize(cross(vec3(0,1,0),view));
    vec3 up=cross(view,right);
    disc=vertexTexCoord;
    float sag=phase*phase*mass;
    p.y-=min(max(0.,p.y-.04),sag*.098);
    p+=radius*(disc.x*right+disc.y*up*(1.+sag*.65)+view*.33);
    tone=.93+.07*vertexColor.g-.07*sag;
    gl_Position=mvp*vec4(p,1.);
}"""
SUDS_FS = """#version 330
in vec2 disc;
in float tone;
out vec4 color;
void main(){
    float d=dot(disc,disc);
    if(d>1.) discard;
    vec3 n=vec3(disc,sqrt(1.-d));
    float light=dot(n,vec3(-.32,.52,.73));
    vec3 c=mix(vec3(.58,.71,.79),vec3(1.,1.,1.),.49+.51*light);
    color=vec4(c*tone+.16*pow(max(0.,light*1.05),15.),1.);
}"""


def suds_model(pos):
    tri = pos.reshape(-1,3,3)
    a,b,c = tri.transpose(1,0,2)
    area = np.linalg.norm(np.cross(b-a,c-a),axis=1)
    rng = np.random.default_rng(242)
    n = min(60000,int(700*area.sum()))
    face = rng.choice(len(area),n,p=area/area.sum())
    u,v = rng.random((2,n,1))
    u = np.sqrt(u)
    points = (1-u)*a[face]+u*((1-v)*b[face]+v*c[face])
    uv = np.tile([[-1,-1],[1,-1],[1,1],[-1,-1],[1,1],[-1,1]],(n,1))
    seeds = rng.integers(0,256,(n,4),dtype=np.uint8)
    return gl3d.make_model(points.repeat(6,0),uv,seeds.repeat(6,0))


def vehicle_arrays(car):
    # Same paint selection, burn fraction and driven detail as Renderer.car_model.
    with gl3d.carmesh.detail("max"):
        return gl3d.car_arrays(car.kind,car.color,car.dents,min(1.,car.burn/6.)*.5,player=car.color<0)


class Wash:
    def __init__(self, sim, volume=0.):
        self.sim = sim
        car = sim.car
        pos,uv,col = vehicle_arrays(car)
        self.body = gl3d.upload_car(car.kind,car.color,(pos,uv,col))
        self.name = gl3d.V.NAMES[car.kind]
        self.flow = wash_flow.Spray()
        self.audio = wash_audio.BayAudio(volume)
        washable = pos[~((uv[:,0]==0)&(uv[:,1]==-1))]
        self.coat = Coating(washable)
        self.finish = wash_finish.Finish(self.coat,pos,uv)
        self.towel = None
        self.detail = False
        self.notice = ""
        self.notice_time = 0.
        self.pos = np.ascontiguousarray(pos,np.float32)
        self.mesh = rl.Mesh()
        self.mesh.vertexCount = len(pos)
        self.mesh.triangleCount = len(pos)//3
        self.mesh.vertices = rl.ffi.cast("float *",rl.ffi.from_buffer(self.pos))
        img = rl.gen_image_color(72,1024,rl.Color(255,0,0,128))
        self.texture = rl.load_texture_from_image(img)
        rl.set_texture_filter(self.texture,rl.TEXTURE_FILTER_BILINEAR)
        rl.unload_image(img)
        self.shader = rl.load_shader_from_memory(VS,FS)
        self.body.materials[0].shader = self.shader
        self.shader.locs[rl.SHADER_LOC_MAP_SPECULAR] = rl.get_shader_location(self.shader,"texture1")
        self.body.materials[0].maps[1].texture = self.texture
        self.floor = rl.load_model_from_mesh(rl.gen_mesh_plane(18,18,1,1))
        img = rl.gen_image_color(224,224,rl.BLACK)
        self.pool = rl.load_texture_from_image(img)
        rl.unload_image(img)
        rl.set_texture_filter(self.pool,rl.TEXTURE_FILTER_BILINEAR)
        self.concrete = rl.load_shader_from_memory(VS,FLOOR)
        self.floor.materials[0].shader = self.concrete
        gl3d.set_texture(self.floor,self.pool)
        self.shadows = rl.load_render_texture(768,768)
        rl.set_texture_filter(self.shadows.texture,rl.TEXTURE_FILTER_BILINEAR)
        self.concrete.locs[rl.SHADER_LOC_MAP_SPECULAR] = rl.get_shader_location(self.concrete,"texture1")
        self.floor.materials[0].maps[1].texture = self.shadows.texture
        self.suds = suds_model(washable)
        self.bubbles = rl.load_shader_from_memory(SUDS_VS,SUDS_FS)
        self.suds.materials[0].shader = self.bubbles
        gl3d.set_texture(self.suds,self.texture)
        self.uniforms = [(sh,rl.get_shader_location(sh,"eye"),rl.get_shader_location(sh,"time"))
                         for sh in (self.shader,self.concrete,self.bubbles)]
        self.heroes = {}
        self.angle = math.pi/2
        self.walk = self.score = 0.
        self.radius = max(3.35,float(abs(pos[:,0]).max())+1.05)
        self.left = None
        self.result = ""
        self.complete = self.inspect = self.reveal = False
        self.dirt_hint = rl.get_shader_location(self.shader,"reveal")

    def close(self):
        for model,_ in self.heroes.values():
            gl3d.free_model(model)
        if self.towel:
            self.towel.close()
        self.audio.close()
        gl3d.free_model(self.suds)
        rl.unload_shader(self.bubbles)
        rl.unload_render_texture(self.shadows)
        rl.unload_model(self.floor)
        rl.unload_texture(self.pool)
        rl.unload_shader(self.concrete)
        gl3d.free_model(self.body)
        rl.unload_shader(self.shader)
        rl.unload_texture(self.texture)

    def hero(self, frame):
        if frame not in self.heroes:
            arrays, grip = gl3d.ped_visual(100+self.sim.lik,1,frame,0,1)
            self.heroes[frame] = gl3d.make_model(*arrays), grip[0]
        return self.heroes[frame]

    def frame(self, w, h, dt, present=None):
        if rl.is_key_pressed(rl.KEY_ESCAPE):
            return False
        if self.result:
            self.hold -= dt
            if self.hold <= 0:
                return False
        if self.complete and rl.is_key_pressed(rl.KEY_SPACE):
            self.inspect = not self.inspect
            if self.inspect:
                self.notice,self.notice_time = "A / D  врти    P  слика    Space  назад    Esc  излез",3.
        self.notice_time -= dt
        if self.left is not None and rl.is_key_pressed(rl.KEY_H):
            self.reveal = not self.reveal
            self.notice,self.notice_time = ("Портокалово  •  тука остана кал." if self.reveal else "Проверката е исклучена."),2.
        if self.complete and not self.inspect and rl.is_key_pressed(rl.KEY_F):
            self.detail = not self.detail
            if self.towel is None:
                self.towel = wash_finish.Towel(self.sim.lik,np.abs(self.pos[:,[0,2]]).max(axis=0))
        if self.detail and not self.inspect and rl.is_key_pressed(rl.KEY_R):
            self.finish.load = 0.
            self.notice,self.notice_time = "Крпата е исцедена.",1.4
        active = self.left is not None and not self.result
        down = rl.is_key_down
        move = int(down(rl.KEY_D) or down(rl.KEY_RIGHT) or down(rl.KEY_PERIOD)) - int(
            down(rl.KEY_A) or down(rl.KEY_LEFT) or down(rl.KEY_COMMA))
        if not active:
            move = 0
        self.angle -= move*dt*1.12
        self.walk += move*dt*12
        c,s = math.cos(self.angle),math.sin(self.angle)
        radius = self.radius
        # Look past the hero's right shoulder, keeping the roof and tyres in frame.
        eye = V(c*(radius+3.1)-s*1.95,3.05,s*(radius+3.1)+c*1.95)
        if self.inspect:
            eye = V(c*(radius+2),1.25,s*(radius+2))
        elif self.detail:
            eye = V(c*(radius+1.6),2.65,s*(radius+1.6))
        cam = rl.Camera3D(eye,V(0,.74 if self.inspect or self.detail else .54,0),UP,49,rl.CAMERA_PERSPECTIVE)
        mouse = rl.get_mouse_position()
        ray = rl.get_screen_to_world_ray_ex(mouse,cam,w,h)
        hit = rl.get_ray_collision_mesh(ray,self.mesh,rl.matrix_identity())
        if hit.hit:
            aim,normal = hit.point,hit.normal
        else:
            bay = rl.BoundingBox(V(-8.34,.015,-8.34),V(8.34,5.,8.34))
            impact = rl.get_ray_collision_box(ray,bay)
            aim,normal = impact.point,impact.normal
            if rl.vector3_dot_product(normal,ray.direction)>0:
                normal = rl.vector3_negate(normal)
        soap = rl.is_mouse_button_down(rl.MOUSE_BUTTON_RIGHT)
        held = soap or rl.is_mouse_button_down(rl.MOUSE_BUTTON_LEFT)
        firing = active and not self.inspect and not self.detail and held
        if self.detail and not self.inspect and hit.hit:
            self.finish.stroke(aim,normal,held and not move,soap,dt)
        else:
            self.finish.lift()
        if firing:
            # The camera can see over a roof that blocks the actual lance.
            _,(x,y,z) = self.hero(characterart.GUN2_WALK_BASE+int(self.walk)%8 if move else characterart.GUN2_IDLE)
            hand = V(c*(radius-x)+s*z,y,s*(radius-x)-c*z)
            direction = rl.vector3_normalize(rl.vector3_subtract(aim,hand))
            front = rl.get_ray_collision_mesh(rl.Ray(hand,direction),self.mesh,rl.matrix_identity())
            if front.hit and front.distance+.04 < rl.vector3_distance(hand,aim):
                hit,aim,normal = front,front.point,front.normal
                mouse = rl.get_world_to_screen_ex(aim,cam,w,h)
        if firing and hit.hit:
            self.score = self.coat.spray(aim,soap,min(dt,.1) if self.complete else min(self.left,dt,.1))
        if self.left is not None:
            self.finish.encode()
            runoff = self.coat.advance(dt)
            self.flow.step(dt,aim,normal,firing,soap,runoff,self.coat.stripped)
            self.coat.stripped = 0.
            self.audio.update(dt,firing,soap,hit.hit,max(-1,min(1,2*mouse.x/w-1)),self.flow.floor.drain,
                              self.finish.speed,self.finish.buff)
            for tex,data in ((self.texture,self.coat.pixels),(self.pool,self.flow.floor.pixels)):
                rl.update_texture(tex,rl.ffi.cast("void *",rl.ffi.from_buffer(data)))
        if active and not self.complete:
            self.left = max(0,self.left-dt)
            if self.score >= TARGET:
                self.complete = True
                self.reward = ""
                if self.sim.wanted and self.sim.wanted.level:
                    self.sim.wanted.wash_car()
                    self.reward = "   −1 ѕвезда"
            elif not self.left:
                self.hold = 2.
                self.result = "Времето истече"
        if self.detail and not self.inspect:
            self.towel.update(self.finish,c,s,dt)
        self.shadow_pass(c,s,move)
        if self.inspect and rl.is_key_pressed(rl.KEY_P):
            try:
                file = wash_finish.photo(lambda: self.scene(eye,c,s,move,aim,False,False),w,h,cam)
                self.notice = f"Слика   {file}"
            except OSError:
                self.notice = "Сликата не се зачува. Обиди се повторно."
            self.notice_time = 5.
        if present is not None:
            present.begin()
        try:
            self.draw(w,h,cam,c,s,move,aim,firing,soap,mouse,hit.hit)
        finally:
            if present is not None:
                present.end(False,False)
        return True

    def draw(self,w,h,cam,c,s,move,aim,firing,soap,mouse,on_car):
        rl.clear_background(rl.Color(43,65,81,255))
        rl.begin_mode_3d(cam)
        try:
            self.scene(cam.position, c, s, move, aim, firing, soap)
        finally:
            rl.end_mode_3d()
        if self.notice_time>0:
            rl.draw_rectangle(0,h-40,w,40,DARK)
            font.draw_text(font.fit(self.notice,18,w-32),16,h-31,18,CYAN)
        if self.inspect:
            return
        if self.left is None:
            self.menu(w,h)
        else:
            rl.draw_rectangle(0,0,w,78,DARK)
            if self.complete:
                tool = "F  Млаз" if self.detail else "F  Крпа и восок"
                status = f"{int(self.score*100)}%   Без тајмер{self.reward}    {tool}    Space  разгледај"
                if self.detail:
                    status = f"Сјај {int(100*self.finish.coverage)}%    Крпа {int(100*self.finish.load)}%    R  исцеди    F  млаз    Space  разгледај"
            else:
                status = self.result or f"{self.name}     {math.ceil(self.left)} сек.    {int(self.score*100)}% / 90%"
            font.draw_text(font.fit(status,24,w-44),22,9,24,CYAN)
            help_text = ("A / D  врти   Лев  суши и полирај   Десен  восок на суво   Esc  излез" if self.detail else
                         "A / D  движење     Десен клик  пена ×3     Лев клик  вода    H  кал    Esc  излез")
            font.draw_text(font.fit(help_text,18,w-36),22,43,18,rl.WHITE)
            if self.detail and on_car:
                x,y = max(0,min(w-242,int(mouse.x)-120)),max(78,int(mouse.y)-90)
                rl.draw_rectangle(x,y,242,30,DARK)
                font.draw_text(self.finish.hint,x+10,y+5,16,CYAN)
            elif self.reveal and on_car:
                x,y,z = np.floor(np.array([aim.x,aim.y,aim.z])*10+[36,1,16]).astype(int).clip(0,[71,31,31])
                mud = math.ceil(float(self.coat.dirt[z,y,x])*100)
                u,v = min(w-122,int(mouse.x)+22),max(78,int(mouse.y)-36)
                rl.draw_rectangle(u,v,118,30,DARK)
                font.draw_text(f"Кал {mud}%" if mud else "Чисто",u+8,v+4,17,rl.ORANGE if mud else CYAN)
            rl.draw_rectangle(0,74,int(w*self.score),4,CYAN)
            rl.draw_circle_lines(int(mouse.x),int(mouse.y),12,CYAN if on_car else rl.WHITE)

    def menu(self,w,h):
        x,y = w//2-242,h//2-152
        rl.draw_rectangle(x,y,484,304,DARK)
        font.draw_text(f"АВТОПЕРАЛНА   •   {self.name}",x+24,y+18,21,CYAN)
        font.draw_text(f"Имаш {self.sim.money} ден.     Esc  назад",x+24,y+58,19,rl.WHITE)
        for i,(seconds,cost) in enumerate(PLANS):
            row = y+96+45*i
            ok = self.sim.money >= cost
            rl.draw_rectangle(x+24,row,436,39,rl.Color(23,66,87,255))
            font.draw_text(f"[{i+1}]    {seconds} сек.     {cost} ден.",x+42,row+7,22,rl.WHITE if ok else rl.GRAY)
            if ok and rl.is_key_pressed(rl.KEY_ONE+i):
                self.sim.money -= cost
                self.left = seconds
                break
        font.draw_text("Исчисти 90% за една ѕвезда помалку.",x+24,y+249,20,CYAN)

    def shadow_pass(self,c,s,move):
        # A downward orthographic silhouette, softened in the floor shader.
        frame = characterart.GUN2_WALK_BASE+int(self.walk)%8 if move else characterart.GUN2_IDLE
        model,_ = self.hero(frame)
        rl.begin_texture_mode(self.shadows)
        rl.clear_background(rl.WHITE)
        rl.begin_mode_3d(rl.Camera3D(V(0,14,0),V(0,0,0),V(0,0,-1),18,rl.CAMERA_ORTHOGRAPHIC))
        self.body.materials[0].shader = model.materials[0].shader
        try:
            rl.draw_model(self.body,V(0,0,0),1,rl.BLACK)
            if not self.inspect and self.detail:
                self.towel.actor(True)
            elif not self.inspect:
                rl.draw_model_ex(model,V(c*self.radius,0,s*self.radius),UP,180-math.degrees(self.angle),V(1,1,1),rl.BLACK)
        finally:
            self.body.materials[0].shader = self.shader
            rl.end_mode_3d()
            rl.end_texture_mode()

    def scene(self, eye, c, s, move, aim, firing, soap):
        rl.set_shader_value(self.shader,self.dirt_hint,rl.ffi.new("float[]",[float(self.reveal and not self.inspect)]),rl.SHADER_UNIFORM_FLOAT)
        for shader,loc,clock in self.uniforms:
            rl.set_shader_value(shader,loc,rl.ffi.new("float[]",[eye.x,eye.y,eye.z]),rl.SHADER_UNIFORM_VEC3)
            rl.set_shader_value(shader,clock,rl.ffi.new("float[]",[self.flow.clock]),rl.SHADER_UNIFORM_FLOAT)
        rl.draw_model(self.floor,V(0,0,0),1,rl.WHITE)
        steel = rl.Color(44,63,77,255)
        rl.draw_cube(V(0,5.1,0),17,.18,17,steel)
        for z in (-1.9,1.9,-6.8,6.8):
            for x in (-2.85,2.85):
                rl.draw_cube(V(x,4.42,z),.045,1.2,.045,steel)
            rl.draw_cube(V(0,3.87,z),6.6,.15,.4,steel)
            for d in (-.11,.11):
                rl.draw_cube(V(0,3.75,z+d),6.4,.09,.13,(243,253,255,255))
        for i in range(4):
            rl.rl_push_matrix()
            rl.rl_rotatef(i*90.,0,1,0)
            rl.draw_cube(V(0,2.5,8.6),17.3,5,.2,steel)
            for j in range(-4,5):
                x = j*1.9
                rl.draw_cube(V(x,1.1,8.46),1.87,1.66,.08,rl.Color(21,123,150,255))
                rl.draw_cube(V(x,3.3,8.46),1.86,2.4,.08,rl.Color(140,184,200,255))
                rl.draw_cube(V(x,2.86,8.4),1.88,.065,.08,rl.WHITE)
                rl.draw_cube(V(x,2.69,8.4),1.88,.03,.08,rl.WHITE)
                rl.draw_cube(V(x,.52,8.4),1.88,.06,.08,CYAN)
                rl.draw_cube(V(x+.95,2.5,8.38),.09,5,.18,steel)
            rl.draw_cube(V(0,1.98,8.38),17,.06,.15,CYAN)
            for j in range(-8,9):
                rl.draw_cube(V(j*.95,1.05,8.4),.012,1.73,.02,steel)
            for j in range(1,7):
                rl.draw_cube(V(0,.17+j*.26,8.4),17,.012,.02,steel)
            for x in (-5.7,0,5.7):
                rl.draw_cube(V(x,2.42,8.26),3.2,.22,.37,steel)
                rl.draw_cube(V(x,2.4,8.05),3,.085,.06,(245,255,255,255))
            # Stainless coin box, pressure gauge, selector keys and coiled feed.
            rl.draw_cube(V(1.7,1.23,8.05),.86,1.28,.45,steel)
            rl.draw_cube(V(1.7,1.23,7.81),.77,1.18,.05,rl.LIGHTGRAY)
            rl.draw_cube(V(1.7,1.59,7.77),.6,.24,.05,rl.BLACK)
            for j,col in enumerate((CYAN,rl.YELLOW,rl.RED)):
                rl.draw_cube(V(1.51+j*.19,1.25,7.75),.12,.1,.07,col)
                rl.draw_cube(V(1.51+j*.19,1.58,7.73),.1,.035,.04,CYAN)
            rl.draw_cube(V(1.7,.91,7.76),.34,.07,.07,steel)
            for j in range(3):
                rl.draw_circle_3d(V(2.6,1.05+j*.035,7.94),.41,V(1,0,0),0,rl.BLACK)
            rl.rl_pop_matrix()
        for k in (-1,1):
            rl.draw_cube(V(0,0,k*1.6),6,.01,.19,steel)
            for j in range(-24,25):
                rl.draw_cube(V(j*.12,.008,k*1.6),.04,.01,.18,rl.GRAY)
            rl.draw_cube(V(0,0,k*1.87),6,.01,.035,rl.YELLOW)
        rl.draw_model(self.body,V(0,0,0),1,rl.WHITE)
        if self.coat.foam.max()>.04:
            rl.draw_model(self.suds,V(0,0,0),1,rl.WHITE)
        frame = characterart.GUN2_WALK_BASE+int(self.walk)%8 if move else characterart.GUN2_IDLE
        if self.inspect or self.detail:
            if not self.inspect:
                self.towel.draw(self.finish,eye)
            self.flow.draw(None,None,False,False)
            return
        model,(x,y,z) = self.hero(frame)
        base = V(c*self.radius,0,s*self.radius)
        rl.draw_model_ex(model,base,UP,180-math.degrees(self.angle),V(1,1,1),rl.WHITE)
        hand = V(base.x-c*x+s*z,y,base.z-s*x-c*z)
        axis = rl.vector3_normalize(rl.vector3_subtract(aim,hand))
        tip = rl.vector3_add(hand,rl.vector3_scale(axis,.76))
        def along(d):
            return rl.vector3_add(hand,rl.vector3_scale(axis,d))
        for a,b,r,color in ((-.09,.21,.062,steel),(.02,.17,.066,rl.ORANGE),(.21,.62,.019,rl.LIGHTGRAY),
                            (.23,.3,.04,rl.GOLD),(.6,.68,.035,steel),(.68,.74,.044,rl.ORANGE),(.74,.76,.03,steel)):
            rl.draw_cylinder_ex(along(a),along(b),r,r,10,color)
        last = along(-.07)
        for j in range(1,23):
            t = j/22
            pt = V(hand.x+c*t*1.3+s*(.4*math.sin(7*t)+2.25*t*t),
                   .026+max(0,1-2*t)**2*hand.y+max(0,2*t-1)**3*5,
                   hand.z+s*t*1.3-c*(.4*math.sin(7*t)+2.25*t*t))
            rl.draw_cylinder_ex(last,pt,.021,.021,6,rl.BLACK)
            last = pt
        self.flow.draw(tip,aim,firing,soap)
