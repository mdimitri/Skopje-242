"""Thirteen reluctant volunteers on the hook."""
from pathlib import Path
import math
import random

import gl3d
from .bait_mesh import body
import pyray as rl

from .workbench import ball, cylinder, cube, hint, box, DARK, ICE, MILK, INK, STEEL

# Relative preferences for chub, barbel, carp, crucian, then attraction time,
# seconds before wash-off in current, and seconds available to set the hook.
PROFILES = (
    ((10,2,2,6), .82,11,1.55), ((4,12,3,3), .87,20,1.33), ((2,2,13,6),1.06,36,1.95),
    ((5,11,2,1), .92,14,1.74), ((1,2,6,12),1.12,26,2.1), ((3,2,7,9),.77,10,1.65),
    ((9,8,2,1), 1.04,23,1.56), ((2,9,10,1),1.25,32,1.87), ((15,1,1,2),1.11,21,1.27),
    ((7,2,2,10), .73,9,1.46), ((13,5,1,2),.69,16,1.08), ((4,5,9,6),.85,12,1.84),
    ((6,15,3,1),1.16,28,1.49),
)
LINES = {}
for group in Path(__file__).with_name("bait_lines.txt").read_text(encoding="utf-8").strip().split("\n\n"):
    heading,*rows = group.splitlines()
    LINES[heading[1:-1]] = tuple(row.split("|") for row in rows)
NAMES = tuple(LINES)
PICK,IDLE,DUNK,NIBBLE,ESCAPE,WIN = range(6)
COLORS = ((252,205,127),(242,134,116),(255,199,49),(246,233,193),(144,193,68),(239,210,171),
          (207,107,99),(238,219,196),(195,38,61),(248,183,52),(145,168,67),(232,152,61),(159,77,38))


def timing(i,wait,distance,still,rain):
    _,speed,life,window = PROFILES[i]
    # Longer casts soak soft bait. A quiet bay is kinder than rain-fed current.
    life *= (1.35 if still else 1.)/(1.+.42*rain)
    life -= max(0.,distance-16.)*.086
    return wait*speed,life,window


VERTEX = """#version 330
in vec3 vertexPosition, vertexNormal;
in vec2 vertexTexCoord;
in vec4 vertexColor;
uniform mat4 mvp;
uniform float wriggle;
out vec3 P,N,C;
out float wet;
void main(){
    P=vertexPosition; N=vertexNormal; C=vertexColor.rgb; wet=vertexTexCoord.x;
    vec3 q=P;
    if(wet>.96) q.x+=wriggle*smoothstep(12.,80.,-q.y)*sin(q.y*.067+1.);
    gl_Position=mvp*vec4(q,1.);
}"""
FRAGMENT = """#version 330
in vec3 P,N,C;
in float wet;
out vec4 result;
float grain(vec3 p){
    return fract(sin(dot(floor(p),vec3(57.21,97.37,17.04)))*4375.5);
}
void main(){
    vec3 n=normalize(N);
    vec3 key=normalize(vec3(-.44,.72,.68));
    float g=grain(P*.83);
    float diffuse=.64+.43*max(dot(key,n),0.)+.09*n.y;
    float gloss=pow(max(dot(n,normalize(key+vec3(0,0,1))),0.),44.);
    float edge=pow(1.-abs(n.z),3.);
    vec3 color=C*diffuse*(1.+(.5-g)*(.19-.16*wet));
    if(wet<.2 && g<.055) color*=.72;
    if(abs(wet-.65)<.01){ color*=.65+.54*g; gloss*=.31; }
    result=vec4(color+wet*(.66*gloss+.14*edge),1.);
}"""


class Mascot:
    def __init__(self,seed):
        self.rng = random.Random(seed+147)
        self.models = {}
        self.shader = None
        self.decks = {}
        self.until = 0.
        self.event = PICK
        self.name = None

    def speak(self,g,event):
        self.event = event
        self.name = NAMES[g.bait]
        deck = self.decks.setdefault((self.name,event),[])
        if not deck:
            deck.extend(LINES[self.name][event])
            self.rng.shuffle(deck)
        self.msg = deck.pop()
        self.until = g.time+3.1

    def bubble(self,g):
        if g.time<self.until and not g.leave and g.state not in ("load","flight"):
            hint(623,178,self.name+"   «"+self.msg+"»",MILK,711)

    def draw(self,g):
        # A close-up of what's on the hook, kept clear of the actual float.
        if g.state!="aim" and g.time>self.until:
            return
        i,t = g.bait,g.time
        talk = t<self.until
        event = self.event if talk else IDLE
        beat = math.sin(5*t)
        x,y = 202+9*math.sin(1.7*t),523+5*beat
        z = 182
        x -= 8 if i==10 else 0
        cylinder((x,640,z),(x,y+31,z),1.1,MILK)
        cylinder((x,y+35,z),(x,y-35,z),3,INK)
        last = (x,y-35,z)
        for j in range(1,13):
            a = math.pi*j/12
            at = (x+21*(1-math.cos(a)),y-35-16*math.sin(a),z)
            cylinder(last,at,2.1,STEEL)
            last = at
        cylinder(last,(x+39,y-16,z),2.2,STEEL,.2)
        if self.shader is None:
            self.shader = rl.load_shader_from_memory(VERTEX,FRAGMENT)
            self.motion = rl.get_shader_location(self.shader,"wriggle")
        z += 33
        if i==1:
            y += 37
        if i not in self.models:
            model = gl3d.make_model(*body(i))
            model.materials[0].shader = self.shader
            g.models.append(model)
            self.models[i] = model
        rl.set_shader_value(self.shader,self.motion,rl.ffi.new("float *",beat*9),rl.SHADER_UNIFORM_FLOAT)
        rl.draw_model_ex(self.models[i],(x,y,z),(0,1,0),beat*4,(1.,1.,1.),rl.WHITE)
        if i==1:
            y -= 3
        if i==10:
            x,y = x+8,y+6
        size = .56 if i in (1,12) else .66 if i==10 else .86
        rl.rl_push_matrix()
        rl.rl_translatef(x,y,z+44)
        rl.rl_scalef(size,size,size)
        x,y,z = 0,0,-38
        for k in (-1,1):
            u = x+k*14
            if (t*1.3)%4<.16:
                cylinder((u-7,y+6,z+47),(u+7,y+6,z+47),2,INK)
            else:
                ball(u,y+7,z+39,10,MILK)
                ball(u+2*beat,y+6,z+48,6,INK)
                ball(u+2*beat+1,y+9,z+54,2,MILK)
            lift = -3 if event==NIBBLE else 6 if event in (DUNK,ESCAPE) else 2+3*k*beat
            cylinder((u-7*k,y+20+lift,z+43),(u+7*k,y+21,z+43),1.6,INK)
            ball(u+k*7,y-6,z+39,4,(238,126,97,255))
        if talk:
            ball(x,y-10,z+45,5+2*math.sin(23*t),INK)
            ball(x,y-12,z+49,2.6,(238,129,122,255))
        else:
            for k in (-1,1):
                cylinder((x,y-9,z+45),(x+7*k,y-12,z+45),1.6,INK)
        rl.rl_pop_matrix()


def tray(g,ui,fish):
    preview = g.bait
    for i,name in enumerate(NAMES):
        x,y = (61 if i<7 else 144)+i%7*166,527+i//7*53
        if ui.hit(x,y,158,47):
            preview = i
        if ui.button(x,y,158,47,name,(164,66,34,255) if g.bait==i else DARK):
            g.bait = i
            g.idle_at = g.time+10
            g.mascot.speak(g,PICK)
        box(x+9,y+13,11,21,(*COLORS[i],255))
    weights,speed,_,window = PROFILES[preview]
    _,life,_ = timing(preview,10,18,g.still,g.rain)
    target = fish[weights.index(max(weights))]
    pace = "брза" if speed<.85 else "бавна" if speed>1.05 else "средна"
    hint(640,482,f"{NAMES[preview]}   •   {target}   •   {pace} мамка   •   трае околу {life:.0f} с   •   крени за {window:.1f} с",ICE,729)
