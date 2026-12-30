"""Drawing, sound and input shared by the workshop and riverbank."""
from contextlib import contextmanager
from datetime import datetime
import math
from pathlib import Path
import random

import pyray as rl
import gl3d
from sandboxes.runtime.manager import text, box, settings_button, GOLD, MILK, GREEN, RED, INK

DARK = (16,32,41,245)
BLUE = (39,81,97,255)
ICE = (132,220,217,255)
STEEL = (167,187,190,255)
LIME = (166,219,129,255)
V = rl.Vector3
UP = V(0,1,0)
ROOT = Path(__file__).resolve().parents[2]


def line(x,y,u,v,size,color):
    rl.draw_line_ex((x,y),(u,v),size,color)


def dot(x,y,r,color):
    rl.draw_circle_v((x,y),r,color)


def ring(x,y,r,width,color,fraction=1.):
    if fraction>0:
        rl.draw_ring((x,y),r-width,r,-90,-90+360*min(1,fraction),80,color)


def near(ui,x,y,r):
    return math.hypot(ui.x-x,ui.y-y)<=r


def hint(x,y,label,color=GOLD,w=205):
    x = max(w/2+6,min(1274-w/2,x))
    y = max(84,min(604,y))
    box(x-w/2,y,w,34,DARK)
    text(label,x,y+6,17,color,True,w-12,True)


def cylinder(a,b,r,color,r2=None,n=16):
    rl.draw_cylinder_ex(V(*a),V(*b),r,r if r2 is None else r2,n,color)


def cube(x,y,z,w,h,d,color):
    rl.draw_cube(V(x,y,z),w,h,d,color)


def ball(x,y,z,r,color):
    rl.draw_sphere_ex(V(x,y,z),r,7,10,color)


class Activity:
    loops = cues = ()
    def __init__(self,sim,data,site,seed):
        self.sim,self.data,self.site = sim,data,site
        self.rng = random.Random(seed)
        self.seed = seed
        self.time = self.delay = self.speech = 0.
        self.guide = True
        self.volume = 0.
        self.streams,self.samples = {},{}
        self.models = []
        self.leave = False
        self.target = rl.load_render_texture(1280,720)
        rl.set_texture_filter(self.target.texture,rl.TEXTURE_FILTER_BILINEAR)
        self.atlas = gl3d.ped_atlas(2)
        from .ajvar.cast import Hands
        self.hands = Hands(getattr(sim,"lik",0),self.atlas)
        self.setting = rl.load_shader_from_memory(rl.ffi.NULL,Path(__file__).with_name("setting.fs").read_text())
        self.material = rl.load_shader_from_memory("""#version 330
            in vec3 vertexPosition;
            in vec4 vertexColor;
            uniform mat4 mvp;
            out vec3 P;
            out vec4 tint;
            void main(){
                gl_Position=mvp*vec4(vertexPosition,1.);
                float scale=length(vec3(mvp[0].x,mvp[1].x,mvp[2].x))*640.;
                P=vec3(gl_Position.xy*vec2(640.,360.),vertexPosition.z*scale);
                tint=vertexColor;
            }""",Path(__file__).with_name("material.fs").read_text())
        self.settings = {}
        self.drops = []

    def spray(self,x,y,n,color):
        for i in range(n):
            angle = i*2.4+self.time
            speed = 42+106*abs(math.sin(i*17.))
            self.drops.append([x,y,speed*math.sin(angle),-speed,0.,color])

    def effects(self,dt):
        for p in self.drops:
            p[0] += p[2]*dt
            p[1] += p[3]*dt
            p[3] += 493*dt
            p[4] += dt
            if p[4]<.6:
                line(p[0],p[1],p[0]+p[2]*.019,p[1]+p[3]*.019,1.9,p[5])
                dot(p[0],p[1],1.,MILK)
        self.drops = [p for p in self.drops if p[4]<.6]

    def scenery(self):
        river = hasattr(self,"still")
        key = ("lake" if self.still else "quay") if river else "service"
        if key not in self.settings:
            tx = rl.load_texture(str(ROOT/"assets"/"activities"/(key+".png")))
            rl.set_texture_filter(tx,rl.TEXTURE_FILTER_BILINEAR)
            self.settings[key] = tx
        tx = self.settings[key]
        scene = (self.time,float(river),getattr(self,"rain",0.),float(not 5<=getattr(self,"hour",12)<20))
        if river:
            event = (*self.float_xy(),float(self.state in ("wait","fight","net")),0.)
        else:
            event = (455,521,418,34) if self.stage in (0,8) else (474,599,214,21)
        for shader,name,args in ((self.setting,"scene",scene),(self.material,"scene",scene),(self.setting,"event",event)):
            rl.set_shader_value(shader,rl.get_shader_location(shader,name),rl.ffi.new("float[]",args),rl.SHADER_UNIFORM_VEC4)
        rl.begin_shader_mode(self.setting)
        rl.draw_texture_pro(tx,(0,0,tx.width,tx.height),(0,0,1280,720),(0,0),0,rl.WHITE)
        rl.end_shader_mode()

    def prepare(self,volume):
        self.volume = volume
        if not volume or not rl.is_audio_device_ready():
            return
        for key in self.loops+self.cues:
            path = str(ROOT/"assets"/"activities"/(key+".wav"))
            if key in self.loops:
                stream = rl.load_music_stream(path)
                stream.looping = True
                rl.set_music_volume(stream,0.)
                rl.play_music_stream(stream)
                self.streams[key] = stream
            else:
                self.samples[key] = rl.load_sound(path)

    def play(self,key,level=.52):
        if key in self.samples:
            sample = self.samples[key]
            rl.set_sound_volume(sample,self.volume*level)
            rl.set_sound_pitch(sample,.96+.08*math.sin(11*self.time))
            rl.play_sound(sample)

    def mix(self,**levels):
        for key,stream in self.streams.items():
            rl.update_music_stream(stream)
            rl.set_music_volume(stream,self.volume*levels.get(key,0))

    def model(self,arrays,actor=False):
        model = gl3d.make_model(*arrays[:3])
        if actor:
            gl3d.set_texture(model,self.atlas)
        else:
            model.materials[0].shader = self.material
        self.models.append(model)
        return model

    def close(self):
        for stream in self.streams.values():
            rl.stop_music_stream(stream)
            rl.unload_music_stream(stream)
        for sample in self.samples.values():
            rl.unload_sound(sample)
        for model in self.models:
            gl3d.free_model(model)
        rl.unload_model(self.hands.model)
        rl.unload_texture(self.atlas)
        for tex in self.settings.values():
            rl.unload_texture(tex)
        rl.unload_shader(self.setting)
        rl.unload_shader(self.material)
        rl.unload_render_texture(self.target)

    def say(self,msg,duration=3.4):
        self.message = msg
        self.speech = duration

    def scenery_enabled(self):
        return True

    @contextmanager
    def world(self,cam=None):
        if cam is None:
            cam = rl.Camera3D(V(640,360,2400),V(640,360,0),UP,720,rl.CAMERA_ORTHOGRAPHIC)
        rl.end_mode_2d()
        rl.begin_texture_mode(self.target)
        rl.clear_background(rl.BLANK)
        if self.scenery_enabled():
            self.scenery()
        clip = rl.rl_get_cull_distance_near(),rl.rl_get_cull_distance_far()
        rl.rl_set_clip_planes(.05,5000.)
        rl.begin_mode_3d(cam)
        rl.begin_shader_mode(self.material)
        try:
            yield
        finally:
            rl.end_shader_mode()
            rl.end_mode_3d()
            rl.rl_set_clip_planes(*clip)
            rl.end_texture_mode()
            rl.begin_mode_2d(self.ui.camera)
            rl.draw_texture_rec(self.target.texture,(0,0,1280,-720),(0,0),rl.WHITE)

    def snapshot(self):
        from PIL import Image,ImageDraw,ImageFont
        img = rl.load_image_from_texture(self.target.texture)
        try:
            photo = Image.frombytes("RGBA",(1280,720),bytes(rl.ffi.buffer(img.data,1280*720*4)))
            if not self.scenery_enabled():
                # Read the city first, before any HUD, then compose the foreground rig.
                photo = Image.alpha_composite(self.city_photo,photo)
            card = Image.new("RGB",(1344,870),"#f6edd6")
            card.paste(photo.transpose(Image.Transpose.FLIP_TOP_BOTTOM),(32,32))
            draw = ImageDraw.Draw(card)
            from .ajvar import art
            draw.text((40,779),"СКОПЈЕ 242   /   "+self.title,font=ImageFont.truetype(str(art.FONTS[1]),34),fill="#144855")
            draw.text((1300,795),self.record,font=ImageFont.truetype(str(art.FONTS[1]),25),anchor="rm",fill="#8d3527")
            path = ROOT/"selfies"/"Mini"/(datetime.now().strftime("%Y%m%d-%H%M%S-%f")+".jpg")
            path.parent.mkdir(parents=True,exist_ok=True)
            card.save(path,quality=95)
            self.say(str(path),6.)
        except OSError:
            self.say("Сликата не се зачува. Пробај пак со P.")
        finally:
            rl.unload_image(img)

    def frame(self,ui,dt):
        self.ui = ui
        if not self.scenery_enabled() and self.done and rl.is_key_pressed(rl.KEY_P):
            from PIL import Image,ImageOps
            rl.rl_draw_render_batch_active()
            frame = rl.load_image_from_screen()
            try:
                raw = Image.frombytes("RGBA",(frame.width,frame.height),bytes(rl.ffi.buffer(frame.data,frame.width*frame.height*4)))
                self.city_photo = ImageOps.fit(raw,(1280,720)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            finally:
                rl.unload_image(frame)
        key = rl.is_key_pressed
        if key(rl.KEY_ESCAPE):
            if self.done or self.leave:
                return False
            self.leave = True
        if self.leave:
            self.mix()
            box(330,247,620,286,DARK)
            text("Да ја прекинеш играта?",640,281,34,MILK,True,560,True)
            if ui.button(378,375,242,55,"Продолжи") or key(rl.KEY_ENTER):
                self.leave = False
            elif ui.button(659,375,242,55,"Излези   Esc",RED):
                return False
            settings_button(ui,519,446,242,55)
            return True
        if key(rl.KEY_H):
            self.guide = not self.guide
        self.time += dt
        self.speech -= dt
        self.delay -= dt
        self.tick(ui,dt)
        self.paint(ui)
        self.effects(dt)
        if self.done and key(rl.KEY_P):
            self.snapshot()
        box(18,16,1244,59,DARK)
        text(self.title,40,26,34,GOLD,"cond",290)
        text(self.status,345,33,20,MILK,True,668)
        text("H  помош    Esc  назад",1030,36,16,ICE,True,214)
        if self.speech>0:
            hint(640,84,self.message,MILK,760)
        if self.guide or self.done:
            box(18,648,1244,56,DARK)
            text(self.tip,640,663,20,MILK,True,1200,True)
        return True
