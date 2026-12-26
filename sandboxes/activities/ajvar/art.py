"""Cookware shader, printable label artwork and off-screen jar photographs."""
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import pyray as rl

ROOT = Path(__file__).resolve().parents[3]
FONTS = ("Oswald-SemiBold.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf")
PALETTES = [
    ("#fff1c9", "#922f18", "#326647"), ("#3c5240", "#ffda79", "#fff4d2"),
    ("#8a2522", "#fff0bc", "#efbd68"), ("#172f43", "#f0b857", "#fff1d2"),
    ("#f0d093", "#39221f", "#9d3e2e"), ("#fff4dd", "#b53228", "#2d4662"),
    ("#301f31", "#ffaa64", "#fff3c9"), ("#efe5c3", "#294a42", "#b5792b"),
    ("#2c2523", "#f6dfb4", "#e75935"), ("#f1ae45", "#712421", "#35281a"),
]


def label(title, sub, logo, face):
    """Two hundred cut-paper seals. Petals, centre cut and border die vary independently."""
    paper, ink, trim = PALETTES[logo//20]
    im = Image.new("RGBA", (1000, 500), paper)
    d = ImageDraw.Draw(im)
    d.rectangle((12, 12, 987, 487), outline=ink, width=7)
    d.rectangle((26, 26, 973, 473), outline=trim, width=2)
    for x in range(49, 960, 32):
        for y in (54, 446):
            d.polygon([(x-11,y),(x,y-9),(x+11,y),(x,y+9)], fill=trim)
    n = logo % 20
    cx, cy = 500, 140
    die = logo//20
    for i in range(die+3):
        a = i*math.tau/(die+3)
        px, py = cx+74*math.cos(a), cy+74*math.sin(a)
        d.ellipse((px-4,py-4,px+4,py+4),fill=trim)
    for i in range(5+n%5):
        a = i*math.tau/(5+n%5)
        def point(r, b):
            return cx+r*math.cos(a+b), cy+r*math.sin(a+b)
        d.polygon([point(26,0),point(47,-.25),point(67,.03*die),point(47,.25)], fill=ink)
    d.ellipse((463,103,537,177), fill=trim, outline=paper, width=6)
    if n//5 == 0:
        d.polygon([(479,131),(497,119),(516,130),(507,152),(486,160),(494,141)], fill=paper)
    elif n//5 == 1:
        d.polygon([(475,151),(490,128),(499,139),(508,122),(525,151)], fill=paper)
    elif n//5 == 2:
        for i in (-1, 0, 1):
            d.ellipse((495+12*i,124+6*abs(i),505+12*i,153),fill=paper)
    else:
        d.line([(478,146),(478,132),(490,143),(500,122),(511,143),(522,132),(522,146),(478,146)],fill=paper,width=5)
    for line, y, size, style, color in [(title,266,114,face,ink),(sub,357,48,2,trim),("СКОПЈЕ   /   242",408,27,1,ink)]:
        path = ROOT/"assets"/"fonts"/FONTS[style]
        if not path.is_file():
            path = ROOT/"assets"/"fonts"/FONTS[-1]
        f = ImageFont.truetype(str(path), size)
        if f.getlength(line)>772:
            f = ImageFont.truetype(str(path), int(size*772/f.getlength(line)))
        d.text((500,y),line,fill=color,font=f,anchor="mm")
    return im


class Kitchen:
    def __init__(self):
        self.shader = rl.load_shader_from_memory(rl.ffi.NULL, Path(__file__).with_name("kitchen.fs").read_text())
        self.loc = {key: rl.get_shader_location(self.shader, key)
                    for key in ("state","peel","pan","mixing","peppers[0]")}
        if min(self.loc.values()) < 0:
            rl.unload_shader(self.shader)
            raise RuntimeError("Ajvar shader unavailable")
        self.tex = None
        self.last = None
        try:
            self.upload(("Домашен ајвар", "Од нашето маало", 0, 0))
        except Exception:
            self.close()
            raise

    def close(self):
        if self.tex is not None:
            rl.unload_texture(self.tex)
        rl.unload_shader(self.shader)

    def upload(self, design):
        if self.last == design:
            return
        im = label(*design)
        buf = rl.ffi.from_buffer(im.tobytes())
        if self.tex is None:
            raw = rl.Image(buf, *im.size, 1, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
            self.tex = rl.load_texture_from_image(raw)
            rl.set_texture_filter(self.tex, rl.TEXTURE_FILTER_BILINEAR)
        else:
            rl.update_texture(self.tex, rl.ffi.cast("void *",buf))
        self.last = design

    def draw(self, game, dest):
        b = game.batch
        self.upload(tuple(game.design))
        data = []
        for i, pair in enumerate(b.heat):
            side = b.side[i]
            data.extend([pair[1-side], pair[side], game.roll[i], float(b.off[i])])
        for key, values in (
                ("state",[game.stage, game.time, game.rotation, b.fill]),
                ("pan",[b.angle,b.temp,b.burn/5,int(game.guide)]),
                ("mixing",[b.consistency,b.stir,b.cooked,b.fuel]),
                ("peel",[b.skin[b.pepper][b.face],b.face,b.pepper,b.face*math.pi+game.flip]),
                ("peppers[0]", data)):
            rl.set_shader_value_v(self.shader, self.loc[key], rl.ffi.new("float[]",values),
                                  rl.SHADER_UNIFORM_VEC4,len(values)//4)
        rl.begin_shader_mode(self.shader)
        rl.draw_texture_pro(self.tex,(0,0,1000,500),dest,(0,0),0,rl.WHITE)
        rl.end_shader_mode()

    def export(self, game, path):
        # Called outside the UI camera. Re-render at print resolution instead of grabbing the HUD.
        path.parent.mkdir(parents=True,exist_ok=True)
        target = rl.load_render_texture(2400,1500)
        try:
            rl.begin_texture_mode(target)
            try:
                self.draw(game,(0,0,2400,1500))
            finally:
                rl.end_texture_mode()
            image = rl.load_image_from_texture(target.texture)
            try:
                rl.image_flip_vertical(image)
                if not rl.export_image(image, str(path)):
                    raise OSError("Could not export jar")
            finally:
                rl.unload_image(image)
        finally:
            rl.unload_render_texture(target)
