"""Title-only car picker. Run the same Wash as a city bay with a temporary car."""
import math
from types import SimpleNamespace

import pyray as rl
import characters
import carpaint
import carwash
import gl3d
import vehicles as V
from sandboxes.runtime.manager import box, text, MILK, GOLD, GREEN, RED, INK

NAVY = (15, 33, 49, 255)
SLATE = (33, 59, 77, 255)
ICE = (171, 209, 224, 255)
ROWS = 10


# Curated neighbourhood favourites first. Include fleet and special variants
# that the regular traffic pool omits, then keep the rest searchable by name.
LOCAL = ("Zastava Yugo", "Golf Dvojka", "Zastava 101 Skala", "Fico", "Lada Niva",
         "Mercedes 190", "Zastava Koral", "Golf Trojka Gastarbajter", "Fiat Punto",
         "Opel Astra G", "Golf Petka TDI", "Passat B5 Karavan", "BMW E36 Bavarka",
         "Mercedes 124 Taksist", "Skoda Octavia Taksi", "Renault 4 Katrca", "Fiat 126 Peglica",
         "Kombi", "Lada 1500", "Audi 80 Bachok", "Opel Kadett", "Peugeot 206",
         "Burek Dostava", "Taxi Zlatna Zolta", "Makedonska Posta", "Policiska Skoda")
RANK = {name:i for i,name in enumerate(LOCAL)}
CARS = sorted((k for k in range(V.N) if V.STYLE[k] in gl3d.CAR_SHELLS),
              key=lambda k:(RANK.get(V.IDS[k],len(LOCAL)),V.IDS[k].startswith("x"),V.NAMES[k]))


def matches(query):
    words = query.casefold().split()
    return [k for k in CARS if all(w in f"{V.NAMES[k]} {V.IDS[k]}".casefold() for w in words)]


def swatch(i):
    return 585+i%10*64,454+i//10*58,58,50


class Scene:
    def __init__(self, sim, data, site, seed):
        self.query = ""
        self.cars = matches("")
        self.index = self.offset = self.scroll = 0
        self.finish = self.tint = self.hero = 0
        self.wash = self.model = self.selection = None
        self.angle = 1.05
        self.preview = rl.load_render_texture(640,300)
        self.shader = rl.load_shader_from_memory(carwash.VS,carwash.FS)
        self.shader.locs[rl.SHADER_LOC_MAP_SPECULAR] = rl.get_shader_location(self.shader,"texture1")
        image = rl.gen_image_color(1,1,rl.Color(0,0,0,128))
        self.clean = rl.load_texture_from_image(image)
        rl.unload_image(image)

    BACK = "Избери друга кола"

    def back(self):
        self.wash.close()
        self.wash = None

    def prepare(self, volume):
        self.volume = volume

    def close(self):
        if self.wash:
            self.wash.close()
        gl3d.free_model(self.model)
        rl.unload_texture(self.clean)
        rl.unload_shader(self.shader)
        rl.unload_render_texture(self.preview)

    def car(self):
        # Explicit finish codes bypass the random traffic palette without touching saved paint.
        color = 60+self.finish*carpaint.N_VARIATIONS+self.tint
        return SimpleNamespace(kind=self.cars[self.index],color=color,dents=[],burn=0.)

    def render_preview(self, dt):
        car = self.car()
        if self.selection != (car.kind,car.color):
            arrays = carwash.vehicle_arrays(car)
            model = gl3d.upload_car(car.kind,car.color,arrays)
            model.materials[0].shader = self.shader
            model.materials[0].maps[1].texture = self.clean
            gl3d.free_model(self.model)
            self.model = model
            self.selection = car.kind,car.color
            lo,hi = arrays[0].min(axis=0),arrays[0].max(axis=0)
            self.target = rl.Vector3(*((lo+hi)*.5))
            self.distance = max((hi[0]-lo[0])*1.34,(hi[1]-lo[1])*2.65)
            self.angle = 1.05
        self.angle += dt*.24
        eye = rl.Vector3(self.distance*math.cos(self.angle),self.target.y+self.distance*.32,
                         self.distance*math.sin(self.angle))
        rl.set_shader_value(self.shader,rl.get_shader_location(self.shader,"eye"),
                            rl.ffi.new("float[]",[eye.x,eye.y,eye.z]),rl.SHADER_UNIFORM_VEC3)
        rl.begin_texture_mode(self.preview)
        rl.clear_background(NAVY)
        rl.begin_mode_3d(rl.Camera3D(eye,self.target,carwash.UP,31,rl.CAMERA_PERSPECTIVE))
        try:
            rl.draw_model(self.model,rl.Vector3(),1,rl.WHITE)
        finally:
            rl.end_mode_3d()
            rl.end_texture_mode()

    def frame(self, ui, dt):
        # The host draws in virtual coordinates. Both 3D passes need a native viewport.
        rl.end_mode_2d()
        try:
            if self.wash:
                if rl.is_key_pressed(rl.KEY_ESCAPE) and not (self.wash.result or self.wash.complete):
                    return "pause"
                if not self.wash.frame(rl.get_screen_width(),rl.get_screen_height(),dt):
                    self.wash.close()
                    self.wash = None
                return True
            if rl.is_key_pressed(rl.KEY_ESCAPE):
                return False
            self.filter(ui,dt)
            if self.cars:
                self.render_preview(dt)
        finally:
            rl.begin_mode_2d(ui.camera)
        return self.picker(ui)

    def filter(self, ui, dt):
        query = self.query
        while code := rl.get_char_pressed():
            if chr(code).isprintable() and len(query)<32:
                query += chr(code)
        if rl.is_key_pressed(rl.KEY_BACKSPACE) or rl.is_key_pressed_repeat(rl.KEY_BACKSPACE):
            query = query[:-1]
        if ui.click and ui.hit(485,110,50,48):
            query = ""
        if self.query != query:
            self.query = query
            self.cars = matches(query)
            self.offset = self.index = self.scroll = 0
        if not self.cars:
            return
        key = rl.is_key_pressed
        step = int(key(rl.KEY_DOWN))-int(key(rl.KEY_UP))
        step += ROWS*(int(key(rl.KEY_PAGE_DOWN))-int(key(rl.KEY_PAGE_UP)))
        if step:
            self.index = (self.index+step)%len(self.cars)
            self.offset = max(self.index-ROWS+1,min(self.offset,self.index))
        self.offset -= rl.get_mouse_wheel_move()*3
        self.offset = max(0,min(self.offset,len(self.cars)-ROWS))
        self.scroll += (self.offset-self.scroll)*(1-math.exp(-18*dt))
        if abs(self.scroll-self.offset)<.005:
            self.scroll = self.offset
        if ui.click and ui.hit(52,170,483,450):
            for i,y in self.visible_rows():
                if ui.hit(52,y,483,40):
                    self.index = i
        self.tint = (self.tint+int(key(rl.KEY_RIGHT))-int(key(rl.KEY_LEFT)))%carpaint.N_VARIATIONS
        if ui.click:
            for x,change in ((583,-1),(1169,1)):
                if ui.hit(x,394,54,43):
                    self.finish = (self.finish+change)%carpaint.N_MATERIALS
            for i in range(carpaint.N_VARIATIONS):
                if ui.hit(*swatch(i)):
                    self.tint = i

    def visible_rows(self):
        start = int(self.scroll)
        for i in range(start,min(start+ROWS+1,len(self.cars))):
            yield i,round(170+45*(i-self.scroll))

    def picker(self, ui):
        rl.draw_rectangle(0,0,1280,720,NAVY)
        text("АВТОПЕРАЛНА",52,28,52,MILK,"cond")
        box(52,110,483,48,SLATE)
        text(self.query or "Пиши за да најдеш кола…",67,121,20,MILK if self.query else ICE,False,407)
        if self.query:
            text("×",510,116,26,GOLD,True,38,True)
        ox,oy = ui.camera.offset.x,ui.camera.offset.y
        rl.begin_scissor_mode(round(ox+52*ui.scale),round(oy+170*ui.scale),round(483*ui.scale),round(450*ui.scale))
        for i,y in self.visible_rows():
            active = self.index == i
            if active or ui.hit(52,y,483,40):
                box(52,y,483,40,GREEN if active else SLATE)
            text(V.NAMES[self.cars[i]],66,y+7,20,GOLD if active else MILK,active,455)
        rl.end_scissor_mode()
        if ui.button(52,642,145,48,"Назад",RED):
            return False
        if not self.cars:
            text("Нема резултати. Смени го пребарувањето.",55,188,19,GOLD,True,480)
            return True
        if ui.button(219,642,60,48,"<",SLATE):
            self.offset = max(0,self.offset-ROWS)
        if ui.button(475,642,60,48,">",SLATE):
            self.offset = min(max(0,len(self.cars)-ROWS),self.offset+ROWS)
        top = round(self.scroll)
        text(f"{top+1}–{min(top+ROWS,len(self.cars))} / {len(self.cars)}",377,654,18,ICE,True,188,True)
        text(V.NAMES[self.cars[self.index]],903,50,31,MILK,True,640,True)
        rl.draw_texture_rec(self.preview.texture,(0,0,640,-300),(583,90),rl.WHITE)
        ui.button(583,394,54,43,"<",SLATE)
        ui.button(1169,394,54,43,">",SLATE)
        text(f"{self.finish+1:02} / {carpaint.N_MATERIALS}    {carpaint.MATERIALS[self.finish].name}",
             903,404,19,ICE,True,520,True)
        for i,rgb in enumerate(carpaint.PALETTES[self.finish]):
            x,y,w,h = swatch(i)
            hot = ui.hit(x,y,w,h)
            if hot or i==self.tint:
                box(x-3,y-3,64,56,GOLD if i==self.tint else MILK)
            box(x,y,58,50,(*rgb,255))
        if ui.button(583,574,54,43,"<",SLATE):
            self.hero = (self.hero-1)%len(characters.LIKOVI)
        if ui.button(1169,574,54,43,">",SLATE):
            self.hero = (self.hero+1)%len(characters.LIKOVI)
        text(f"Лик     {characters.LIKOVI[self.hero][1]}",903,584,19,MILK,True,510,True)
        if ui.button(583,635,640,55,"Почни со миење    /    150 сек.    ·    Enter") or rl.is_key_pressed(rl.KEY_ENTER):
            sim = SimpleNamespace(car=self.car(),lik=self.hero,wanted=None)
            self.wash = carwash.Wash(sim,self.volume)
            self.wash.left = carwash.PLANS[-1][0]
        return True
