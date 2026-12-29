"""What the world looks like through a pigeon's eyes. The B key goes through the options; app-wide state stays in present.warp.

A pigeon's eyes sit on the sides of its head, so the options that bend the picture draw the world with a very wide lens and
spread it by angle over the screen: what lies ahead gets less room, what lies to the sides gets more."""
import math

import pyray as rl

# name on screen, lens (1 one wide picture, 2 one picture for each eye, 0 none), effect
OPTIONS = (("Гулабови очи", 1, 0), ("Лево око, десно око", 2, 0), ("Ултравиолет", 1, 1), ("Адреналин", 0, 2), ("Поспан гулаб", 1, 3), ("Човечки поглед", 0, 0))
TAN_H = 1.80                                                       # half width of the wide lens
FS = """#version 330
in vec2 fragTexCoord; in vec4 fragColor; out vec4 finalColor;
uniform sampler2D texture0; uniform vec4 lens; uniform vec4 state;
// lens: tangents of the half width and half height, kind, effect; state: eyelid 0..1, speed 0..1, time
vec3 at(vec2 uv){ return max(texture(texture0,clamp(uv,vec2(.001),vec2(.999))).rgb,vec3(0.)); }
vec2 bend(float yaw,float pitch){ return .5+.5*vec2(tan(yaw)/lens.x,tan(pitch)/(cos(yaw)*lens.y)); }
void main(){
  vec2 p=fragTexCoord*2.-1.; vec2 uv=fragTexCoord; float dark=1.;
  if(lens.z>1.5){
    float q=abs(p.x)*2.-1.;                                     // -1 at the beak, 1 at the outer edge
    float r=q*q+p.y*p.y*.7;
    uv=bend(sign(p.x)*radians(24.+33.*q*(.86+.14*r)),radians(26.)*p.y*(.88+.12*r));
    dark=1.-smoothstep(.80,1.22,length(vec2(q*.86,p.y*.88)));
    dark*=smoothstep(.0,.035,abs(p.x));
  }else if(lens.z>.5){
    uv=bend(radians(57.)*p.x,radians(27.)*p.y);
    dark=1.-.45*smoothstep(.75,1.35,length(p*vec2(.95,.85)));
  }
  vec3 c=at(uv);
  if(lens.w>1.5&&lens.w<2.5){                                    // adrenaline: the edges rush past
    vec2 d=(fragTexCoord-.5)*(.012+.05*state.y)*smoothstep(.15,.7,length(p));
    for(int i=1;i<8;i++) c+=at(uv-d*float(i)/3.5);
    c/=8.;
    dark*=1.-(.12+.3*state.y)*smoothstep(.5,1.4,length(p));
  }
  if(lens.w>2.5){                                                // sleepy: soft and warm
    vec2 d=vec2(.0022,.0036);
    c=(c*2.+at(uv+d)+at(uv-d)+at(uv+vec2(d.x,-d.y))+at(uv+vec2(-d.x,d.y)))/6.;
    c*=vec3(1.08,.98,.84);
  }
  float l=dot(c,vec3(.2126,.7152,.0722));
  if(lens.w>.5&&lens.w<1.5){                                     // pigeons see ultraviolet and more shades than people do
    float sky=max(c.b-.85*max(c.r,c.g*.95),0.), leaf=max(c.g-max(c.r,c.b),0.), warm=max(c.r-c.g,0.);
    c=max(mix(vec3(l),c,1.65),vec3(0.));
    c+=vec3(.75,.10,1.0)*sky+vec3(.05,.35,.30)*leaf+vec3(.35,.0,.20)*warm;
  }
  if(lens.z>.5){                                                 // the beak, out of focus at the bottom
    float y=(p.y+1.)/.30, w=.085*(1.-y)*(1.+.3*y);
    float beak=(1.-smoothstep(w*.55,w+.035,abs(p.x)))*(1.-smoothstep(.75,1.05,y));
    vec3 horn=mix(vec3(.62,.58,.54),vec3(.10,.09,.09),smoothstep(.12,.45,y));
    c=mix(c,horn*(l*.35+.12),beak*.92);
  }
  // the third eyelid sweeps from the beak outwards
  float lid=1.-smoothstep(state.x*1.25-.18,state.x*1.25,abs(p.x));
  c=mix(c,vec3(l*.55)+c*.12,lid*step(.001,state.x)*.85);
  if(lens.w>2.5){ float edge=.62-.30*(.5+.5*sin(state.z*.7)); dark*=1.-smoothstep(edge,edge+.45,abs(p.y)); }
  finalColor=vec4(c*max(dark,0.),1.);
}"""


class Vision:
    def __init__(self):
        self.option, self.shader, self.target, self.size = 0, None, None, None
        self.name_t, self.lid, self.next, self.speed, self.time, self.aspect = 4., 0., 3., 0., 0., 16/9

    def step(self):
        self.option, self.name_t = (self.option+1) % len(OPTIONS), 2.5

    @property
    def name(self):
        return OPTIONS[self.option][0]

    def update(self, dt, speed, sw, sh):
        self.time += dt
        self.name_t -= dt
        self.next -= dt
        if self.next < -.26:
            self.next = 2.6+3.7*((self.time*.618) % 1)
        self.lid = math.sin(math.pi*clamp01(-self.next/.26)) if self.next < 0 else 0.
        self.speed, self.aspect = speed, sw/sh

    def fov(self, present):
        """Vertical field of view for the wide lens, or None for the ordinary one."""
        if self.shader is None:
            self._load()
        ok = self.shader and present.depth and not present._ldr
        return math.degrees(2*math.atan(TAN_H/self.aspect)) if ok and OPTIONS[self.option][1] else None

    def _load(self):
        sh = rl.load_shader_from_memory(rl.ffi.NULL, FS)
        if sh.id in (0, rl.rl_get_shader_id_default()):
            print("[pigeon] eye shader off")
            self.shader = False
        else:
            self.shader = sh, rl.get_shader_location(sh, "lens"), rl.get_shader_location(sh, "state")

    def warp(self, present, source):
        """Called by Present between the finished world picture and the screen."""
        if self.shader is None:
            self._load()
        if not self.shader:
            return source
        import present as module
        w, h = source.texture.width, source.texture.height
        if self.size != (w, h):
            if self.target:
                rl.unload_render_texture(self.target)
            self.target, self.size = module._color_target(w, h, hdr=True), (w, h)
            rl.set_texture_filter(self.target.texture, rl.TEXTURE_FILTER_BILINEAR)
            rl.set_texture_wrap(self.target.texture, rl.TEXTURE_WRAP_CLAMP)
        sh, lens, state = self.shader
        _, kind, effect = OPTIONS[self.option]
        rl.set_texture_filter(source.texture, rl.TEXTURE_FILTER_BILINEAR)
        rl.set_shader_value(sh, lens, rl.ffi.new("float[4]", [TAN_H, TAN_H/self.aspect, kind, effect]), rl.SHADER_UNIFORM_VEC4)
        rl.set_shader_value(sh, state, rl.ffi.new("float[4]", [self.lid, self.speed, self.time, 0.]), rl.SHADER_UNIFORM_VEC4)
        present._pass(source, self.target, sh)
        return self.target

    def close(self):
        if self.target:
            rl.unload_render_texture(self.target)
        if self.shader:
            rl.unload_shader(self.shader[0])
        self.shader = self.target = self.size = None


def clamp01(x):
    return 0. if x < 0 else 1. if x > 1 else x
