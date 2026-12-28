"""Textured municipal waste props. Each material and each mesh is shared across sites."""
import math
from pathlib import Path
import random

import numpy as np
import pyray as rl

import gl3d

ROOT = Path(__file__).resolve().parents[1] / "assets" / "textures" / "sanitation"
V = rl.Vector3
textures = {}
models = {}


def close():
    for model in models.values():
        gl3d.free_model(model)
    for tex in textures.values():
        rl.unload_texture(tex)
    models.clear()
    textures.clear()


def weathered():
    # Expose steel where the paint flakes. Corrosion spreads upwards from the wet base.
    from PIL import Image
    def sample(key):
        with Image.open(ROOT / (key + ".jpg")) as im:
            return np.asarray(im.convert("RGB"), np.float32)
    green = sample("green_metal_rust")
    rust = sample("rusty_metal_sheet")
    mud = sample("brown_mud_02")
    h = np.linspace(0, 1, len(green), dtype=np.float32)[:, None]
    corrosion = rust[:,:,0]-rust[:,:,2] + h**4*47 + (mud[:,:,0]-90)*.4
    mask = np.clip((corrosion-38)/14, 0, 1)[:,:,None]
    paint = green * (1.46 + .24*h[:,:,None])
    rgb = paint + mask*(rust*(.85+h[:,:,None]*.3)-paint)
    grime = np.clip((h-.7)*3 + (mud[:,:,0]-90)/170, 0, .85)[:,:,None]
    rgb += grime*(mud*.65-rgb)
    return np.clip(rgb,0,255).astype(np.uint8)


def warm(pixels):
    textures["weathered"] = gl3d._np_texture(pixels)
    for name in ("rusty_metal_sheet", "Plastic018B", "Cardboard001", "Paper003", "puddle"):
        texture(name)


def texture(name):
    if name not in textures:
        if name == "weathered":
            textures[name] = gl3d._np_texture(weathered())
            return textures[name]
        tex = rl.load_texture(str(ROOT / (name + ".jpg")))
        rl.gen_texture_mipmaps(tex)
        rl.set_texture_filter(tex, rl.TEXTURE_FILTER_TRILINEAR)
        rl.set_texture_wrap(tex, rl.TEXTURE_WRAP_REPEAT)
        textures[name] = tex
    return textures[name]


def panel(name, corners, tint, offset=0):
    rl.rl_set_texture(texture(name).id if isinstance(name, str) else name)
    rl.rl_begin(rl.RL_QUADS)
    rl.rl_color4ub(tint.r, tint.g, tint.b, tint.a)
    for point, (u, v) in zip(corners, ((0, 1), (0, 0), (1, 0), (1, 1))):
        rl.rl_tex_coord2f(u + offset, v)
        rl.rl_vertex3f(*point)
    rl.rl_end()
    rl.rl_set_texture(0)


def contact(x, y, z, w, d):
    import fx
    panel(fx.soft_id(), ((x-w,y,z-d),(x-w,y,z+d),(x+w,y,z+d),(x+w,y,z-d)), rl.Color(16,13,9,175))


def shell(st, paint, dark, lx, lz, daylight):
    # Pressed walls with a separate dark inner lining and an open rolled lip.
    seed = st["seed"]
    for i, light in enumerate((-lz, lx, lz, -lx)):
        rl.rl_push_matrix()
        rl.rl_rotatef(-90*i, 0, 1, 0)
        a, b = (0.675, 0.525) if i % 2 == 0 else (0.525, 0.675)
        outer = ((-a,0.18,-b), (-a,1.04,-b), (a,1.04,-b), (a,0.18,-b))
        bright = int((196 + 56*max(0, light))*daylight)
        shift = ((seed + i*23) % 97)/97
        if st["col"][1] == 112:
            panel("weathered", outer, rl.Color(bright,bright,bright,255), shift)
        else:
            panel("rusty_metal_sheet", outer, paint(light), shift)
        panel("rusty_metal_sheet", ((-a+.06,.21,-b+.08),(-a+.023,1.04,-b+.023),
                                   (a-.023,1.04,-b+.023),(a-.06,.21,-b+.08)),
              rl.Color(93,92,77,255), shift)
        rl.draw_cube(V(0,1.018,-b), a*2+.055,.065,.074,paint(light))
        panel("rusty_metal_sheet", ((-a,1.052,-b-.035),(-a,1.052,-b+.035),
                                   (a,1.052,-b+.035),(a,1.052,-b-.035)), rl.Color(150,145,116,255), shift)
        rl.draw_cube(V(0,.977,-b), a*2+.016,.016,.045,dark)
        rl.draw_cube(V(0,.204,-b), a*2,.044,.019,dark)
        rl.rl_pop_matrix()
    rl.draw_cube(V(0,.2,0),1.35,.04,1.05,dark)


def lid(angle, dark):
    rl.rl_push_matrix()
    rl.rl_translatef(0,1.06,.53)
    rl.rl_rotatef(angle,1,0,0)
    rl.draw_cube(V(0,.024,-.54),1.405,.051,1.09,dark)
    for h in (-.003,.051):
        panel("Plastic018B", ((-.69,h,-1.07),(-.69,h,-.01),(.69,h,-.01),(.69,h,-1.07)),
              rl.Color(75,84,86,255))
    for x in (-.62,-.42,-.22,0,.22,.42,.62):
        rl.draw_cube(V(x,.024,-.54),.033,.084,.97,dark)
    for x in (-.47,.47):
        rl.draw_cylinder_ex(V(x-.12,0,0),V(x+.12,0,0),.041,.041,12,rl.Color(99,98,93,255))
        for d in (-.096,.096):
            rl.draw_cube(V(x+d,.08,-1.025),.024,.084,.029,dark)
        rl.draw_cube(V(x,.122,-1.025),.22,.025,.031,dark)
    rl.rl_pop_matrix()


def surface(key, material, rows):
    pos, uv, col = [], [], []
    for lower, upper in zip(rows, rows[1:]):
        for i in range(len(lower)-1):
            for point, texcoord, color in (lower[i], upper[i], upper[i+1], lower[i], upper[i+1], lower[i+1]):
                pos.append(point)
                uv.append(texcoord)
                col.append(color)
    model = gl3d.make_model(pos, uv, col)
    gl3d.set_texture(model, texture(material))
    models[key] = model
    return model


def bag_mesh(variant):
    # Twisted longitudinal folds bunch up at the drawstring.
    key = ("sack", variant)
    if key in models:
        return models[key]
    rng = random.Random(variant + 351)
    rows = []
    folds = [rng.uniform(.55,1.09) for _ in range(32)]
    for h, radius in ((0,.01),(.035,.35),(.19,.5),(.38,.51),(.55,.45),(.7,.31),
                      (.81,.16),(.87,.046),(.9,.05),(.98,.15),(1,.02)):
        row = []
        for i in range(33):
            t = math.tau*i/32
            a = t+h*.45
            crease = folds[i%32]
            r = radius*(1+(crease-1)*(.42+h))*(1+.075*math.sin(3*t+variant+h))
            point = (r*math.cos(a)+(.25-.11*variant)*h*h,
                     h*(1-.073*variant)+.054*math.sin(4*t+variant)*h, r*math.sin(a))
            shine = max(0, math.cos(8*t+h*4+variant))**12
            k = min(255, int((65+112*h)*crease + 97*shine))
            row.append((point,(i/32,h),(k,k,k,255)))
        rows.append(row)
    return surface(key,"Paper003",rows)


def sack(x, y, z, size, tint):
    variant = int(abs(x*19 + z*7)) % 5
    rl.draw_model_ex(bag_mesh(variant), V(x,y,z), V(0,1,0), (x+z)*77,
                     V(size,size*.93,size*.91),tint)


def pile(seed, fill, daylight):
    # Six resting places per layer. Upper layers alternate the seams of the lower one.
    rng = random.Random(seed)
    colors = ((55,62,69), (71,76,80), (201,194,163), (73,104,144), (225,224,202))
    for k in range(min(24, int(fill*17+.5))):
        layer, slot = divmod(k,6)
        cell = (slot*5 + 2*layer + seed)%6
        x = (cell%3-1)*.39 + rng.uniform(-.041,.041)
        z = (cell//3-.5)*.406 + rng.uniform(-.025,.025)
        size = rng.uniform(.395,.466)
        y = .217 + .264*layer
        if layer >= 3:
            z -= .095
        color = rng.choice(colors)
        light = daylight*min(1.0,.62+layer*.17)
        sack(x,y,z,size,rl.Color(*(int(v*light) for v in color),255))
        if k%4 == 1:
            rl.rl_push_matrix()
            rl.rl_translatef(x,y+.21,z)
            rl.rl_rotatef(rng.uniform(-32,32),0,1,0)
            rl.rl_rotatef(rng.uniform(-24,24),1,0,0)
            for s in (-1,1):
                panel("Cardboard001", ((-.13,0,s*.11),(-.13,.185,s*.11),(.13,.185,s*.11),(.13,0,s*.11)),
                      rl.Color(191,169,130,255))
                panel("Cardboard001", ((s*.13,0,-.11),(s*.13,.185,-.11),(s*.13,.185,.11),(s*.13,0,.11)),
                      rl.Color(141,127,99,255))
            rl.rl_pop_matrix()
        if k%3 == 0:
            panel("Paper003", ((x-.15,y+.18,z-.19),(x-.13,y+.32,z-.13),
                               (x+.08,y+.28,z-.14),(x+.11,y+.14,z-.23)),rl.Color(185,173,149,255))


def puddle(variant, size, shade):
    key = ("leak", variant)
    if key not in models:
        rows = []
        for r, h, color in ((0,.003,(57,65,41,230)),(.51,.003,(82,88,64,222)),
                            (.69,.003,(94,99,81,230)),(.71,.002,(135,144,122,205)),
                            (.73,.001,(55,55,34,197)),(.91,0,(87,74,43,118)),(1,0,(122,94,58,0))):
            row = []
            for i in range(49):
                a = math.tau*i/48
                d = r*(1+.17*math.sin(3*a+variant)+.09*math.sin(4*a+variant*3)
                       +.06*math.cos(7*a+variant)+.025*math.sin(17*a+variant))
                x, z = math.cos(a)*d, math.sin(a)*d
                row.append(((x,h,z),(.5+x*.4,.5+z*.4),color))
            rows.append(row)
        surface(key,"puddle",rows)
    k = int(255*shade)
    rl.draw_model_ex(models[key],V(0,0,0),V(0,1,0),0,V(size*2.35,1,size*1.14),rl.Color(k,k,k,255))
