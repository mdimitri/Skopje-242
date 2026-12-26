"""Solo pressure washing. All spray and paint coordinates are in the car's local space."""
import math

import numpy as np
import pyray as rl

import characterart
import font
import gl3d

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
        self.foam = np.zeros_like(self.dirt, bool)
        self.grid = np.indices(self.dirt.shape, dtype=np.float32)
        # Sample a surface once per visible grid column from above and the four sides.
        tri = pos.reshape(-1,3,3)
        p = np.vstack((pos,tri.mean(1)))
        x,y,z = np.floor(p*10+[36,1,16]).astype(int).T
        skin = np.zeros_like(self.foam)
        skin[z.clip(0,31),y.clip(0,31),x.clip(0,71)] = True
        outer = np.zeros_like(skin)
        for axis in range(3):
            for sign in ((-1,) if axis == 1 else (-1,1)):
                view = [slice(None)]*3
                view[axis] = slice(None,None,sign)
                a = skin[tuple(view)]
                outer[tuple(view)] |= a & (a.cumsum(axis)==1)
        self.surface = np.nonzero(outer)
        self.pixels = np.full((*self.dirt.shape,4),255,np.uint8)
        self.pixels[...,1] = 0

    def spray(self, hit, soap, dt):
        z,y,x = self.grid
        d2 = (z-15.5-10*hit.z)**2+(y-.5-10*hit.y)**2+(x-35.5-10*hit.x)**2
        mask = d2 < 36
        if soap:
            self.foam[mask] = True
        else:
            rate = np.where(self.foam[mask],3.,1.)
            self.dirt[mask] = np.maximum(0,self.dirt[mask]-dt*rate*np.minimum(1,(36-d2[mask])/14))
            self.foam[self.dirt == 0] = False
        self.pixels[...,0] = self.dirt*255
        self.pixels[...,1] = self.foam*255
        return 1-float(self.dirt[self.surface].mean())


VS = """#version 330
in vec3 vertexPosition;
in vec4 vertexColor;
uniform mat4 mvp;
out vec3 p;
out vec3 paint;
void main(){
    p=vertexPosition;
    paint=vertexColor.rgb;
    gl_Position=mvp*vec4(p,1.);
}"""
FS = """#version 330
in vec3 p;
in vec3 paint;
uniform sampler2D texture0;
uniform vec3 eye;
out vec4 color;
vec2 sliceAt(vec3 q,float z){
    return texture(texture0,vec2(q.x,q.y+32.*z)/vec2(72,1024)).rg;
}
void main(){
    vec3 q=clamp(p*10.+vec3(36,1,15.5),vec3(.5,.5,0),vec3(71.5,31.5,30.99));
    vec2 coat=mix(sliceAt(q,floor(q.z)),sliceAt(q,ceil(q.z)),fract(q.z));
    vec3 n=normalize(cross(dFdx(p),dFdy(p)));
    vec3 r=reflect(normalize(p-eye),n);
    float noise=fract(sin(dot(floor(p*86.),vec3(41.3,13.7,9.1)))*4123.);
    vec3 clean=paint*(.88+.23*n.y)+vec3(.11,.17,.21)*max(0.,r.y);
    clean+=vec3(.82,.94,1.)*pow(abs(sin(5.*r.z+3.*r.x)),65.)*.64;
    float streak=sin(p.x*23.+p.y*6.+sin(p.z*18.))+sin(p.z*12.+p.y*17.);
    vec3 mud=vec3(.36,.245,.15)*(.78+.36*n.y+.36*noise+.08*streak);
    vec3 base=mix(clean,mud,(.74+.13*noise)*coat.r);
    float foam=smoothstep(.15,.83,coat.g+.23*(noise-.5));
    color=vec4(mix(base,vec3(.76,.87,.94)+noise*.11+.09*n.y,foam),1.);
}"""


class Wash:
    def __init__(self, sim):
        self.sim = sim
        car = sim.car
        pos,uv,col = gl3d.car_arrays(car.kind,car.color,car.dents,car.burn,player=True)
        self.body = gl3d.make_model(pos,uv,col)
        self.coat = Coating(pos)
        self.pos = np.ascontiguousarray(pos,np.float32)
        self.mesh = rl.Mesh()
        self.mesh.vertexCount = len(pos)
        self.mesh.triangleCount = len(pos)//3
        self.mesh.vertices = rl.ffi.cast("float *",rl.ffi.from_buffer(self.pos))
        img = rl.gen_image_color(72,1024,rl.Color(255,0,0,255))
        self.texture = rl.load_texture_from_image(img)
        rl.set_texture_filter(self.texture,rl.TEXTURE_FILTER_BILINEAR)
        rl.unload_image(img)
        self.shader = rl.load_shader_from_memory(VS,FS)
        self.body.materials[0].shader = self.shader
        gl3d.set_texture(self.body,self.texture)
        self.eye = rl.get_shader_location(self.shader,"eye")
        self.heroes = {}
        self.angle = math.pi/2
        self.walk = self.score = 0.
        self.radius = max(3.35,float(abs(pos[:,0]).max())+1.05)
        self.left = None
        self.result = ""

    def close(self):
        for model,_ in self.heroes.values():
            gl3d.free_model(model)
        gl3d.free_model(self.body)
        rl.unload_shader(self.shader)
        rl.unload_texture(self.texture)

    def hero(self, frame):
        if frame not in self.heroes:
            arrays, grip = gl3d.ped_visual(100+self.sim.lik,1,frame,0,1)
            self.heroes[frame] = gl3d.make_model(*arrays), grip[0]
        return self.heroes[frame]

    def frame(self, w, h, dt):
        if rl.is_key_pressed(rl.KEY_ESCAPE):
            return False
        if self.result:
            self.hold -= dt
            if self.hold <= 0:
                return False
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
        cam = rl.Camera3D(eye,V(0,.54,0),UP,49,rl.CAMERA_PERSPECTIVE)
        mouse = rl.get_mouse_position()
        ray = rl.get_screen_to_world_ray_ex(mouse,cam,w,h)
        hit = rl.get_ray_collision_mesh(ray,self.mesh,rl.matrix_identity())
        aim = hit.point if hit.hit else rl.vector3_add(eye,rl.vector3_scale(ray.direction,6))
        soap = rl.is_mouse_button_down(rl.MOUSE_BUTTON_RIGHT)
        firing = active and (soap or rl.is_mouse_button_down(rl.MOUSE_BUTTON_LEFT))
        if active:
            if firing and hit.hit:
                self.score = self.coat.spray(aim,soap,min(self.left,dt,.1))
                rl.update_texture(self.texture,rl.ffi.cast("void *",rl.ffi.from_buffer(self.coat.pixels)))
            self.left = max(0,self.left-dt)
            if self.score >= TARGET or not self.left:
                self.hold = 2.
                self.result = "Времето истече"
                if self.score >= TARGET:
                    self.result = "Чиста кола!"
                    if self.sim.wanted and self.sim.wanted.level:
                        self.sim.wanted.wash_car()
                        self.result += "   −1 ѕвезда"
        rl.clear_background(rl.Color(43,65,81,255))
        rl.begin_mode_3d(cam)
        try:
            self.scene(eye, c, s, move, aim, firing, soap)
        finally:
            rl.end_mode_3d()
        if self.left is None:
            self.menu(w,h)
        else:
            rl.draw_rectangle(0,0,w,78,DARK)
            font.draw_text(self.result or f"{math.ceil(self.left)} сек.    {int(self.score*100)}% / 90%",22,9,26,CYAN)
            font.draw_text("A / D  движење     Десен клик  пена ×3     Лев клик  вода     Esc  излез",22,43,18,rl.WHITE)
            rl.draw_rectangle(0,74,int(w*self.score),4,CYAN)
            rl.draw_circle_lines(int(mouse.x),int(mouse.y),12,CYAN if hit.hit else rl.WHITE)
        return True

    def menu(self,w,h):
        x,y = w//2-242,h//2-152
        rl.draw_rectangle(x,y,484,304,DARK)
        font.draw_text("РАЧНО МИЕЊЕ",x+24,y+18,28,CYAN)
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

    def scene(self, eye, c, s, move, aim, firing, soap):
        rl.draw_cube(V(0,-.075,0),18,.12,18,rl.Color(80,104,121,255))
        for i in range(-7,8):
            rl.draw_line_3d(V(i,-.01,-8),V(i,-.01,8),rl.DARKGRAY)
            rl.draw_line_3d(V(-8,-.01,i),V(8,-.01,i),rl.DARKGRAY)
        steel = rl.Color(44,63,77,255)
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
            rl.rl_pop_matrix()
        for k in (-1,1):
            rl.draw_cube(V(0,0,k*1.6),6,.01,.19,steel)
            for j in range(-24,25):
                rl.draw_cube(V(j*.12,.008,k*1.6),.04,.01,.18,rl.GRAY)
            rl.draw_cube(V(0,0,k*1.87),6,.01,.035,rl.YELLOW)
        rl.draw_cube(V(0,0,0),3.7,.012,1.48,rl.Color(35,47,59,255))
        rl.set_shader_value(self.shader,self.eye,rl.ffi.new("float[]",[eye.x,eye.y,eye.z]),rl.SHADER_UNIFORM_VEC3)
        rl.draw_model(self.body,V(0,0,0),1,rl.WHITE)
        frame = characterart.GUN2_WALK_BASE+int(self.walk)%8 if move else characterart.GUN2_IDLE
        model,(x,y,z) = self.hero(frame)
        base = V(c*self.radius,0,s*self.radius)
        rl.draw_model_ex(model,base,UP,180-math.degrees(self.angle),V(1,1,1),rl.WHITE)
        hand = V(base.x-c*x+s*z,y,base.z-s*x-c*z)
        axis = rl.vector3_normalize(rl.vector3_subtract(aim,hand))
        tip = rl.vector3_add(hand,rl.vector3_scale(axis,.76))
        rl.draw_cylinder_ex(hand,tip,.046,.026,10,rl.LIGHTGRAY)
        rl.draw_cylinder_ex(hand,rl.vector3_add(hand,rl.vector3_scale(axis,.23)),.076,.063,10,rl.ORANGE)
        rl.draw_sphere(tip,.052,rl.BLACK)
        if firing:
            rl.draw_cylinder_ex(tip,aim,.009,.075,10,rl.WHITE if soap else CYAN)
            for i in range(20):
                a = i*2.4+rl.get_time()*12
                r = .05+(i*.13+rl.get_time()*2)% .29
                rl.draw_sphere_ex(V(aim.x+r*math.cos(a),aim.y+.13*math.sin(3*a),aim.z+r*math.sin(a)),
                                  .026 if soap else .013,3,4,rl.WHITE)
