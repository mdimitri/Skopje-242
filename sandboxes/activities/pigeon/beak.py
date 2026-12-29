"""The pigeon's own beak at the bottom of its view: a modelled bill with a swollen white cere and two open nostrils.
Bird space of the eyes in centimetres: x right, y up, z backwards. It hangs on the camera, like everything on one's own head."""
import math

import numpy as np
import pyray as rl

import gl3d

VS = """#version 330
layout(location=0) in vec3 vertexPosition; layout(location=1) in vec2 vertexTexCoord; layout(location=2) in vec3 vertexNormal; layout(location=3) in vec4 vertexColor;
uniform mat4 mvp; uniform mat4 matModel;
out vec4 fragColor; out vec3 wp; out vec3 localPos; out vec2 uv; out vec3 smoothDirection; out vec3 previousLocal;
void main(){ previousLocal=localPos=vertexPosition; uv=vertexTexCoord; fragColor=vertexColor;
  smoothDirection=mat3(matModel)*vertexNormal; wp=(matModel*vec4(vertexPosition,1.)).xyz; gl_Position=mvp*vec4(vertexPosition,1.); }"""
MAIN = """
void main(){
  vec4 old=previousObject*vec4(previousLocal,1.);
  motion=old.w>.01 ? vec4(old.xy/old.w*.5+.5,old.w,1.) : vec4(0.,0.,-1.,1.);
  vec3 N=normalize(smoothDirection), eye=normalize(wetView-wp), h=normalize(eye+SUNL);
  float gloss=fragColor.a, shade=sunShadow(wp,N);              // alpha: how polished the horn is
  vec3 c=actorLight(fragColor.rgb,wp,N,SUNL,lampTint,1.-shade);
  c+=SUNCOL*(shd.x-min(shade,shd.x))*(.03+.5*gloss*gloss)*pow(max(dot(N,h),0.),mix(8.,90.,gloss*gloss))*step(0.,dot(N,SUNL));
  c+=c*pow(1.-abs(dot(N,eye)),3.)*.35*gloss;
  if(wetInfo.x>.005) c=rainFilm(c,N,wp,wetView-wp,wetSkyH,wetInfo.x*.4);
  if(spotInfo.x>.5||fireLights[0].w>0.){ vec3 l=spotLight(wp,N); c=c*(1.+.9*l)+l*.2; }
  finalColor=vec4(c,1.);
}"""
LONG = 2.45                                                      # root to tip


def ss(a, b, x):
    x = np.clip((x-a)/(b-a), 0, 1)
    return x*x*(3-2*x)


def grain(a, b, seed):
    """Smooth noise 0..1 on a grid of coordinates."""
    i, j = np.floor(a), np.floor(b)
    u, v = a-i, b-j
    u, v = u*u*(3-2*u), v*v*(3-2*v)

    def r(i, j):
        s = np.sin(i*127.1+j*311.7+seed*74.7)*43758.5453
        return s-np.floor(s)
    return (r(i, j)*(1-u)+r(i+1, j)*u)*(1-v)+(r(i, j+1)*(1-u)+r(i+1, j+1)*u)*v


def upper(horn, cere, n=112, m=100):
    """The upper half: rows run from the forehead to the hooked tip, columns once around, starting underneath."""
    t, a = np.meshgrid(np.linspace(0, 1, n)**.9, np.linspace(-math.pi, math.pi, m), indexing="ij")
    side, top = np.sin(a), np.cos(a)                             # a = 0 is the ridge
    wide = .60*(1-t)**.62*(1-.26*ss(0, .5, t))+.05*(1-t)**.3
    tall = .40*(1-t)**.55*(1-.22*ss(.1, .55, t))+.05*(1-t)**.3
    # two slim lobes of the cere spread backwards from the ridge; a long slanted nostril opens under the front of each
    b = np.abs(a)
    axis = .92-1.05*t                                            # where a lobe runs, closer to the ridge towards its front
    d = (b-axis)/(.40-.55*t).clip(.1)
    lobe = np.exp(-d**4)*ss(.40, .30, t)*ss(-.12, .10, t)
    p, q = (t-.412)+(b-.66)*.24, b-.66                           # along and across the slit
    slit = np.exp(-(p/.036)**4-(q/.27)**4)
    rim = np.exp(-((p+.082)/.034)**2-(q/.36)**4)
    ridge = np.exp(-(a/.22)**2)
    bump = .085*lobe+.035*rim-.15*slit+.035*ridge*ss(.1, .4, t)
    white = np.clip(lobe*1.5, 0, 1)
    bump += white*.020*(grain(t*46, a*9, 1)-.5)+(1-white)*.010*(grain(t*7, a*22, 2)-.5)
    x = side*(wide+bump)
    y = np.where(top > 0, top*(tall+bump), top*.10)
    drop = .10*t+.30*t**5                                        # the culmen runs down into a small hook
    pos = np.stack((x, y-drop, -t*LONG), -1)
    streak = grain(t*5, a*16, 3)*.5+grain(t*17, a*34, 4)*.5
    c = horn*(.72+.5*streak)[..., None]*(1.18-.5*ss(.45, 1, t))[..., None]
    powder = cere*(.86+.2*grain(t*60, a*13, 5))[..., None]
    c = c*(1-white)[..., None]+powder*white[..., None]
    pink = ss(.12, .5, rim*(1-slit))*.35
    c = c*(1-pink)[..., None]+np.array((.78, .52, .48))*pink[..., None]
    hole = ss(.1, .8, np.exp(-((p-.016)/.046)**4-(q/.28)**4))      # dark up its front wall too
    c = c*(1-.95*hole)[..., None]+np.array((.045, .02, .018))*hole[..., None]
    plume = ss(.13, .04, t+.10*grain(a*13, t*9, 6)-.03*np.cos(a))  # the small feathers of the forehead reach over its root
    c = c*(1-plume)[..., None]+(np.array((.27, .30, .36))*(.55+.8*grain(a*30, t*20, 8))[..., None])*plume[..., None]
    gloss = (.72-.5*white)*(1-slit)*(1-plume)
    return pos, np.dstack((np.clip(c, 0, 1), np.clip(gloss, 0, 1)))


def lower(horn, n=60, m=48):
    t, a = np.meshgrid(np.linspace(0, 1, n), np.linspace(-math.pi, math.pi, m), indexing="ij")
    wide, tall = .46*(1-t)**.55*(1-.2*ss(0, .5, t))+.02, .24*(1-t)**.6+.02
    pos = np.stack((np.sin(a)*wide, np.where(np.cos(a) > 0, np.cos(a)*.05, np.cos(a)*tall)-.13-.12*t, -t*LONG*.93), -1)
    c = horn*(.62+.4*grain(t*6, a*18, 7))[..., None]
    return pos, np.dstack((np.clip(c, 0, 1), np.full(t.shape, .6)))


def mesh(horn, cere):
    """Triangle soup: positions, normals, colours."""
    out = []
    for pos, col in (upper(horn, cere), lower(horn)):
        dt, da = np.gradient(pos, axis=0), np.gradient(pos, axis=1)
        da[:, 0] = da[:, -1] = pos[:, 1]-pos[:, -2]              # closed all around
        nor = np.cross(da, dt)
        nor /= np.maximum(np.linalg.norm(nor, axis=2, keepdims=True), 1e-9)
        middle = pos.mean(1, keepdims=True)
        if ((pos-middle)*nor).sum() < 0:
            nor = -nor
        i, j = np.meshgrid(np.arange(pos.shape[0]-1), np.arange(pos.shape[1]-1), indexing="ij")
        k = np.stack(((i, j), (i+1, j), (i+1, j+1), (i, j), (i+1, j+1), (i, j+1)), 0).reshape(6, 2, -1)
        tri = [f[k[:, 0], k[:, 1]].transpose(1, 0, 2).reshape(-1, 3, f.shape[2]) for f in (pos, nor, col)]
        face = np.cross(tri[0][:, 1]-tri[0][:, 0], tri[0][:, 2]-tri[0][:, 0])
        flip = (face*tri[1].sum(1)).sum(1) < 0
        for f in tri:
            f[flip] = f[flip][:, [0, 2, 1]]
        out.append(tri)
    return [np.concatenate([part[i] for part in out]).reshape(-1, (3, 3, 4)[i]) for i in range(3)]


def place(bottom, shown=.48, rise=math.radians(33)):
    """Where the beak hangs so that its root lies just under the lower edge of a view reaching `bottom` radians down, and its tip `shown` of the way up to the middle."""
    p, q = min(1.35, bottom*1.10), bottom*(1-shown)
    a = np.array(((-math.cos(p), math.cos(q)), (math.sin(p), -math.sin(q))))
    r, _ = np.linalg.solve(a, (LONG*math.cos(rise), LONG*math.sin(rise)))
    return r*math.cos(p), -r*math.sin(p), rise


class Beak:
    shader = None

    def __init__(self, horn=(.24, .22, .21), cere=(.88, .85, .81)):
        pos, nor, col = mesh(np.asarray(horn, float), np.asarray(cere, float))
        self.model = gl3d.make_model(pos, np.zeros((len(pos), 2), np.float32), np.round(col*255).astype(np.uint8), nor)
        if Beak.shader is None:
            fs = gl3d._object_fs()
            Beak.shader = rl.load_shader_from_memory(VS, fs[:fs.index("void main(){")]+MAIN)
            if Beak.shader.id == rl.rl_get_shader_id_default():
                raise RuntimeError("pigeon beak shader")
            gl3d._sun_register(Beak.shader)
        m = self.material = self.model.materials[0]
        m.shader = Beak.shader
        if gl3d.SHADOW_TEX is not None:
            m.maps[3].texture = gl3d.SHADOW_TEX
        if gl3d.REFLECTION_TEX is not None:
            m.maps[5].texture = gl3d.REFLECTION_TEX

    def draw(self, motion, eye, axes, k, near, bottom, grow=1., shown=.48):
        """eye in metres, axes: right, up, back; near plane in metres; bottom: how far down the view reaches, in radians; grow: size of the beak, shown: see place."""
        x, y, lean = place(bottom, shown)
        c, s = math.cos(lean), math.sin(lean)
        size = max(k, near*1.4*max(grow, 1.)/x)                              # further off and larger looks the same and stays clear of the near plane
        r = axes @ np.array(((1, 0, 0), (0, c, -s), (0, s, c)))
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = r*size*grow, eye+axes @ (0, y*size, -x*size)
        rl.rl_draw_render_batch_active()
        motion.draw(self.model.meshes[0], self.material, rl.Matrix(*m.ravel().tolist()), "pigeon beak", 0)

    def close(self):
        if self.model:
            from renderer_v2.motion import LIVE
            LIVE.pop(self.model.meshes[0].vaoId, None)
            for slot in (3, 5):
                self.material.maps[slot].texture = rl.Texture()
            self.material.shader = rl.Shader(rl.rl_get_shader_id_default(), rl.rl_get_shader_locs_default())
            rl.unload_model(self.model)
            self.model = None
