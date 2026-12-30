"""What the world looks like through a pigeon's eyes. The B key goes through the options; app-wide state stays in present.warp.

A pigeon's eyes sit on the sides of its head, so the options that bend the picture draw the world with a very wide lens and
spread it by angle over the screen: what lies ahead gets less room, what lies to the sides gets more."""
import math

import pyray as rl

# name on screen, lens
OPTIONS = (("Гулабови очи", 1), ("Лево око, десно око", 2), ("Човечки поглед", 0))
SIDE, EDGE, UP, DOWN = 57., 27., 36., 42.                          # degrees the wide picture reaches: sideways, up and down at its sides, up and down in the middle
# where the eyes look, by the slider: 0 forward, .5 as designed, 1 left and right. Degrees to the side; how fast the wide picture turns at its
# middle; how much larger the picture of two eyes draws what each of them looks at than what lies between
SPREAD = ((48., .65, .7), (SIDE, 1., 1.2), (70., 1.35, 1.7))
FS = """#version 330
in vec2 fragTexCoord; in vec4 fragColor; out vec4 finalColor;
uniform sampler2D texture0; uniform vec4 lens; uniform vec4 state; uniform vec4 reach; uniform vec4 spread; uniform vec4 look;
// lens: tangents of the half width and half height, kind; state: eyelid 0..1, 1 = the source is larger than the screen; reach: angles to the side, to the edge at the sides, up and down in the middle
// spread: turn of the wide picture at its middle, see SPREAD, -, strength of the dark edges; look: colour, light, sharpness
vec3 one(vec2 uv){ return max(texture(texture0,clamp(uv,vec2(.001),vec2(.999))).rgb,vec3(0.)); }
vec2 ax,ay;                                                      // a screen pixel, measured in the source
vec3 at(vec2 uv){ return state.y<.5?one(uv):.25*(one(uv+.125*ax+.375*ay)+one(uv-.125*ax-.375*ay)+one(uv+.375*ax-.125*ay)+one(uv-.375*ax+.125*ay)); }
vec2 bend(float yaw,float pitch){ return .5+.5*vec2(tan(yaw)/lens.x,tan(pitch)/(cos(yaw)*lens.y)); }
void main(){
  vec2 p=fragTexCoord*2.-1.; vec2 uv=fragTexCoord; float dark=1.;
  if(lens.z>1.5){                                                // two eyes that flow into each other: each half has its own middle, drawn larger
    float x=abs(p.x), c=.5+.5*cos(6.2831853*x), side=1.-x*x;
    uv=bend(sign(p.x)*reach.x*x*(1.+spread.y*(.65+x*(x-1.65))),mix(reach.y,p.y<0.?reach.w:reach.z,side)*p.y*(.8+.12*c+.08*p.y*p.y));
  }else if(lens.z>.5){
    uv=bend(reach.x*p.x*(spread.x+(1.-spread.x)*p.x*p.x),mix(reach.y,p.y<0.?reach.w:reach.z,1.-p.x*p.x)*p.y);   // more room below, for the feet
    dark=1.-min(.45*spread.w,.95)*smoothstep(.75,1.35,length(p*vec2(.95,.85)));
  }
  ax=dFdx(uv); ay=dFdy(uv);
  vec3 c=at(uv);
  float soft=lens.z>1.5?1.-smoothstep(.015,.13,abs(p.x)):0.;       // where the two eyes meet neither sees sharply
  if(soft>0.){
    float r=.0085*soft/max(length(dFdy(fragTexCoord)),1e-6), a=6.2831853*fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
    for(int i=0;i<16;i++){ float t=a+float(i)*2.3999632, d=r*sqrt((float(i)+.5)/16.); c+=one(uv+ax*cos(t)*d+ay*sin(t)*d); }
    c/=17.;
  }else if(look.z>.01){
    vec3 a=at(uv+ax),b=at(uv-ax),d=at(uv+ay),e=at(uv-ay);
    c=clamp(c+(c-.25*(a+b+d+e))*1.6*look.z,min(c,min(min(a,b),min(d,e)))*.8,max(c,max(max(a,b),max(d,e)))*1.2);
  }
  float l=dot(c,vec3(.2126,.7152,.0722));
  c=max(mix(vec3(dot(c,vec3(.2126,.7152,.0722))),c,look.x),vec3(0.))*look.y;
  // the third eyelid sweeps from the beak outwards
  float lid=1.-smoothstep(state.x*1.25-.18,state.x*1.25,abs(p.x));
  c=mix(c,vec3(l*.55)+c*.12,lid*step(.001,state.x)*.85);
  finalColor=vec4(c*max(dark,0.),1.);
}"""


class Vision:
    def __init__(self):
        self.lens, self.reach = (1.8, 1.01), (.99, .47, .63, .73)
        self.spread, self.look, self.blink = (1., 1.2, 0., 1.), (1., 1., 0.), 1.
        self.option, self.shader, self.target, self.size = 0, None, None, None
        self.name_t, self.lid, self.next, self.speed, self.time, self.aspect = 4., 0., 3., 0., 0., 16/9

    def step(self):
        self.option, self.name_t = (self.option+1) % len(OPTIONS), 2.5

    @property
    def name(self):
        return OPTIONS[self.option][0]

    def update(self, dt, speed, sw, sh, flying, wide, spread=.5, edge=1.):
        """wide: the field of view slider, 1 = as designed. spread: see SPREAD. edge: how dark the rim is, 1 = as designed."""
        self.time += dt
        self.name_t -= dt
        self.next -= dt*self.blink if self.next > 0 else dt
        if self.next < -.26:
            self.next = 2.6+3.7*((self.time*.618) % 1)
        if flying:                                                  # eyes stay open in the air
            self.next = max(self.next, .8)
        self.lid = math.sin(math.pi*clamp01(-self.next/.26)) if self.next < 0 else 0.
        self.speed, self.aspect = speed, sw/sh
        a, b = SPREAD[:2] if spread < .5 else SPREAD[1:]
        u = spread*2 % 1 if spread < 1 else 1.
        side, *turn = (p+(q-p)*u for p, q in zip(a, b))
        self.spread = *turn, 0., edge
        side = math.radians(min(side*wide, 71.25))
        x = max(math.tan(side)*1.17, 1.65*min(wide, 1.))            # a margin for the corners of the bent picture, and room to look down
        if OPTIONS[self.option][1] == 1:                            # the one wide picture needs less, and what is not drawn makes the rest sharper
            x = max(math.tan(side)*1.02, 1.67*min(wide, 1.))
        y = x/self.aspect
        self.lens = x, y
        # how far up and down, so that the bent picture stays inside the drawn one
        low = .97-.30*max(0., spread-.5)
        self.reach = side, min(math.radians(EDGE*wide), math.atan(y*math.cos(side))*.97), *(min(math.radians(a*wide), math.atan(y)*low) for a in (UP, DOWN))

    def fov(self, present):
        """Vertical field of view for the wide lens, or None for the ordinary one."""
        if self.shader is None:
            self._load()
        ok = self.shader and present.depth and not present._ldr
        return math.degrees(2*math.atan(self.lens[1])) if ok and OPTIONS[self.option][1] else None

    def bottom(self, fov, bent):
        """How far down the finished picture reaches, in radians."""
        kind = OPTIONS[self.option][1] if bent else 0
        return self.reach[3] if kind else math.radians(fov)/2

    def place(self, ahead, side, up, fov, bent):
        """Where a direction from the eye (parts ahead, to the right and up) is on the screen, -1..1 each way, or None when it is out of sight."""
        if ahead <= .02:
            return None
        kind = OPTIONS[self.option][1] if bent else 0
        if not kind:
            y = math.tan(math.radians(fov)/2)
            x, y = side/ahead/(y*self.aspect), up/ahead/y
        else:
            yaw, pitch = math.atan2(side, ahead), math.atan2(up, math.hypot(side, ahead))
            (a, b, _, _), (reach, edge, top, low) = self.spread, self.reach
            lo, hi, t = 0., 1.5, abs(yaw)/reach
            for _ in range(24):
                x = (lo+hi)/2
                f = x*(a+(1-a)*x*x) if kind == 1 else x*(1+b*(.65+x*(x-1.65)))
                lo, hi = (x, hi) if f < t else (lo, x)
            y = pitch/(edge+((low if pitch < 0 else top)-edge)*max(0., 1-x*x))
            if kind == 2:
                t, c = y, .8+.12*(.5+.5*math.cos(math.tau*x))
                for _ in range(8):
                    y = t/(c+.08*min(y*y, 2.))
            x = math.copysign(x, yaw)
        return (x, y) if abs(x) < 1 and abs(y) < 1 else None

    def _load(self):
        sh = rl.load_shader_from_memory(rl.ffi.NULL, FS)
        if sh.id in (0, rl.rl_get_shader_id_default()):
            print("[pigeon] eye shader off")
            self.shader = False
        else:
            self.shader = sh, rl.get_shader_location(sh, "lens"), rl.get_shader_location(sh, "state"), rl.get_shader_location(sh, "reach"), rl.get_shader_location(sh, "spread"), rl.get_shader_location(sh, "look")

    def warp(self, present, source):
        """Called by Present between the finished world picture and the screen."""
        if self.shader is None:
            self._load()
        if not self.shader:
            return source
        import present as module
        w, h = module.vw, module.vh
        if self.size != (w, h):
            if self.target:
                rl.unload_render_texture(self.target)
            self.target, self.size = module._color_target(w, h, hdr=True), (w, h)
            rl.set_texture_filter(self.target.texture, rl.TEXTURE_FILTER_BILINEAR)
            rl.set_texture_wrap(self.target.texture, rl.TEXTURE_WRAP_CLAMP)
        sh, lens, state, reach, spread, look = self.shader
        kind = OPTIONS[self.option][1]
        rl.set_texture_filter(source.texture, rl.TEXTURE_FILTER_BILINEAR)
        rl.set_shader_value(sh, lens, rl.ffi.new("float[4]", [*self.lens, kind, 0.]), rl.SHADER_UNIFORM_VEC4)
        rl.set_shader_value(sh, state, rl.ffi.new("float[4]", [self.lid, float(source.texture.width > w), 0., 0.]), rl.SHADER_UNIFORM_VEC4)
        rl.set_shader_value(sh, reach, rl.ffi.new("float[4]", self.reach), rl.SHADER_UNIFORM_VEC4)
        rl.set_shader_value(sh, spread, rl.ffi.new("float[4]", self.spread), rl.SHADER_UNIFORM_VEC4)
        rl.set_shader_value(sh, look, rl.ffi.new("float[4]", [*self.look, 0.]), rl.SHADER_UNIFORM_VEC4)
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
