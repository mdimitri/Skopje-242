"""The pigeon in the game: baked mesh and plumage (tools/pigeon_bake.js), rig.js in numpy and a skinning shader.
A pose is a flat dict of channels (see rig.js). Units are the model's centimetres, x forward, y up, z to the bird's right."""
import io
import json
import math
from pathlib import Path

import numpy as np
import pyray as rl
from PIL import Image

import gl3d

ROOT = Path(__file__).resolve().parents[3]
ASSETS = ROOT / "assets" / "pigeon"
D2R = math.pi / 180
_moves = np.load(ASSETS / "moves.npz")
_info = json.loads(bytes(_moves["info"]))
KEYS = _info["keys"]
MOVES = {k: (_info["dur"][k], _moves[k]) for k in _info["dur"]}     # name -> (seconds, poses at 30 Hz)
SOUNDS = {k: v["ev"] for k, v in _info["acts"].items() if v}
SHOULDER = np.array([3.6, 15.4, 3.2])


def clamp(x, a=0., b=1.):
    return a if x < a else b if x > b else x


def ss(a, b, x):
    x = clamp((x-a)/(b-a))
    return x*x*(3-2*x)


def noise(n):
    s = np.sin(np.asarray(n)*127.1 + 311.7)*43758.5453
    return s - np.floor(s)


def zero():
    return dict.fromkeys(KEYS, 0.)


def turn(axis, a):
    """Rotation about a unit axis by a radians, or one for each row of axis / value of a."""
    if isinstance(a, np.ndarray):
        axis = np.asarray(axis)
        x, y, z = axis[..., 0], axis[..., 1], axis[..., 2]
        c, s, out = np.cos(a), np.sin(a), np.empty((len(a), 3, 3))
        t = 1-c
        tx, ty, sx, sy, sz = t*x, t*y, s*x, s*y, s*z
        out[:, 0, 0], out[:, 0, 1], out[:, 0, 2] = tx*x+c, tx*y-sz, tx*z+sy
        out[:, 1, 0], out[:, 1, 1], out[:, 1, 2] = tx*y+sz, ty*y+c, ty*z-sx
        out[:, 2, 0], out[:, 2, 1], out[:, 2, 2] = tx*z-sy, ty*z+sx, t*z*z+c
        return out
    x, y, z = axis
    c, s = math.cos(a), math.sin(a)
    t = 1-c
    return np.array(((t*x*x+c, t*x*y-s*z, t*x*z+s*y), (t*x*y+s*z, t*y*y+c, t*y*z-s*x), (t*x*z-s*y, t*y*z+s*x, t*z*z+c)))


X, Y, Z = np.eye(3)
XT, YT, ZT = (tuple(v.tolist()) for v in (X, Y, Z))


def euler(yaw, pitch, roll):
    a, b, g = yaw*D2R, pitch*D2R, roll*D2R
    ca, sa, cb, sb, cg, sg = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(g), math.sin(g)
    return np.array(((ca*cb, sa*sg-ca*sb*cg, sa*cg+ca*sb*sg), (sb, cb*cg, -cb*sg), (-sa*cb, ca*sg+sa*sb*cg, ca*cg-sa*sb*sg)))


def part(r, k):
    """The rotation r taken only k of the way."""
    (a, b, c), (d, e, f), (g, h, i) = r.tolist()
    x, y, z = h-f, c-g, d-b
    n = math.sqrt(x*x+y*y+z*z)
    if n < 1e-9:
        return np.eye(3)
    return turn((x/n, y/n, z/n), math.atan2(n, a+e+i-1)*k)


def between(a, b):
    """Shortest rotation of direction a onto b."""
    (p, q, r), (u, v, w) = a.tolist(), b.tolist()
    x, y, z, c = q*w-r*v, r*u-p*w, p*v-q*u, p*u+q*v+r*w
    if c < -.9999:
        return turn(ZT, math.pi)
    k = 1/(1+c)
    return np.array(((c+k*x*x, k*x*y-z, k*x*z+y), (k*x*y+z, c+k*y*y, k*y*z-x), (k*x*z-y, k*y*z+x, c+k*z*z)))


class Rig:
    def __init__(self, meta):
        self.m = m = meta
        names = [b["n"] for b in m["bones"]]
        self.id = {n: i for i, n in enumerate(names)}
        self.rest = np.array([b["p"] for b in m["bones"]], float)
        n = len(names)
        self.P, self.R, self.S = self.rest.copy(), np.tile(np.eye(3), (n, 1, 1)), np.ones(n)
        self.M = np.zeros((n, 3, 4))
        parent = np.array([b["parent"] for b in m["bones"]])
        depth = np.zeros(n, int)
        for i, p in enumerate(parent):                          # parents come first
            depth[i] = depth[p]+1 if p >= 0 else 0
        self.parent, self.levels = parent, [np.flatnonzero(depth == d) for d in range(1, depth.max()+1)]
        self.root = np.flatnonzero(depth == 0)
        mods = m["mods"]
        self.yaw = np.tile(np.eye(3), (n, 1, 1))
        self.scale, self.own = np.ones((n, 3)), np.zeros(n, bool)
        for k, v in mods.items():
            i = self.id[k]
            if v.get("yaw"):
                self.yaw[i] = turn(YT, v["yaw"]*D2R)
            if v.get("sv"):
                self.scale[i] = v["sv"]
                self.own[i] = True
            else:
                self.scale[i] = v.get("s", 1) if v.get("s") is not None else 1
        self.mods = mods
        self.head = np.array(m["head"])
        self.wings = [self._wing(sd) for sd in (1, -1)]
        self.tail = self._plumes(m["tail"])
        self.scap = self._plumes(m["scap"])
        self.legs = {T: {k: np.array(v) if isinstance(v, list) and k != "toes" else v for k, v in q.items()} for T, q in m["leg"].items()}
        for T, q in self.legs.items():
            for t in q["toes"]:
                t["ax"] = tuple(t["ax"])
                t["id"] = [self.id[t["nm"]+x+T] for x in "abc"]
        self.lid = {T: tuple(v) for T, v in m["lid"].items()}

    def _mod(self, rows, key):
        return np.array([self.mods.get(f.get("name"), {}).get(key) or 0. for f in rows], float)

    def _plumes(self, rows):
        return {"b": np.array([f["b"] for f in rows]), "piv": np.array([f["piv"] for f in rows], float), "c": np.array([f.get("c", 0) for f in rows], float),
                "row": np.array([f.get("row", 0) for f in rows]), "sd": np.array([f.get("sd") or 0 for f in rows], float),
                "hash": noise([f["id"] for f in rows]), "lift": self._mod(rows, "lift"), "turn": self._mod(rows, "turn")}

    def _wing(self, sd):
        fs, arm = [f for f in self.m["feathers"] if f["sd"] == sd], [a for a in self.m["arm"] if a["sd"] == sd]
        rows = fs+arm
        n = len(fs)
        q = np.array([f["q"] for f in rows], float)
        q *= np.where(q[:, 3:] < 0, -1, 1)
        s = np.linalg.norm(q[:, :3], axis=1)
        out = {"sd": sd, "b": np.array([f["b"] for f in rows]), "piv": np.array([f["piv"] for f in rows], float), "sp": np.array([f["sp"] for f in rows], float),
               "axis": q[:, :3]/np.maximum(s, 1e-9)[:, None], "ang": 2*np.arctan2(s, q[:, 3]), "lag": np.array([f["lag"] for f in rows], float),
               "hand": np.array([f["hand"] for f in rows], float), "row": np.array([f["row"] for f in rows]), "hash": noise([f["id"] for f in rows]),
               "feather": np.arange(len(rows)) < n, "lift": self._mod(rows, "lift"), "turn": self._mod(rows, "turn"),
               "lat": np.array([f["lat"] or [1, 0, 0] for f in rows], float), "n0": np.array([f["n0"] or [0, 1, 0] for f in rows], float)}
        out["wrist"] = next(a for a in arm if a["hand"])
        return out

    def pose(self, c):
        """Fill the skin matrices: rest position -> posed position, in the bird's own frame."""
        P, R, S, rest, id_ = self.P, self.R, self.S, self.rest, self.id
        S[:] = 1
        ib = id_["body"]
        piv = rest[ib]
        qB = euler(c["yaw"], c["pitch"]+self.m["posture"], c["roll"])
        pB = piv + (c["x"], c["y"], c["z"])
        R[ib], P[ib] = qB, pB

        def body(v):
            return (v-piv) @ qB.T + pB

        def rigid(name, frm, at, r, q=None):
            i = id_[name]
            P[i] = r @ (rest[i]-frm) + at
            R[i] = r if q is None else r @ q
            return i
        # head, partly held against the body's turns; the neck blends between the two
        head = self.head
        qH = qB @ part(qB.T, clamp(.75+c["st"])) @ euler(c["hyaw"], c["hpitch"], c["hroll"])
        off = np.array((c["hx"], c["hy"], c["hz"]))
        pH = (np.asarray(c["H"], float) if c.get("H") is not None else body(head)) + off
        ih = id_["head"]
        P[ih], R[ih] = pH, qH
        rel = qB.T @ qH
        for i in range(1, 6):
            j, k = id_[f"neck{i}"], ss(0, 1, i/6)
            P[j] = body(rest[j])*(1-k) + (qH @ (rest[j]-head) + pH)*k
            R[j] = qB @ part(rel, k)
        ij = rigid("jaw", head, pH, qH, turn(ZT, -26*c["jaw"]*D2R))
        rigid("beakTip", head, pH, qH)
        it = rigid("tongue", rest[ij], P[ij], R[ij], turn(ZT, 14*c["tongue"]*D2R))
        P[it] += R[ij][:, 0]*(.7*c["tongue"])
        for T in "LR":
            b = clamp(c["bl"+T] + ((self.m["squint"] or {}).get(T) or 0))
            rigid("eye"+T, head, pH, qH)
            rigid("lidUp"+T, head, pH, qH, turn(self.lid[T], -57*b*D2R))
            rigid("lidLow"+T, head, pH, qH, turn(self.lid[T], 56*b*D2R))
        # tail
        i, t = id_["tail"], self.tail
        P[i] = body(rest[i])
        R[i] = qT = qB @ euler(c["ty"], -c["tp"]-self.m["tailUp"], c["tr"])
        P[t["b"]] = (t["piv"]-rest[i]) @ qT.T + P[i]
        R[t["b"]] = qT @ turn(np.array(self.m["tailN"]), (c["fan"]*46*t["c"]*np.where(t["row"], .6, 1)+t["turn"])*D2R) \
            @ turn(Z, -(c["ruff"]*14*t["hash"]*np.where(t["row"], 1, .3)+t["lift"])*D2R)
        # wings
        for w in self.wings:
            sd = w["sd"]
            T = "R" if sd > 0 else "L"
            s = clamp(c["f"+T])
            k = sd*D2R
            fl, be, wr, sw, tw = -c["fl"+T]*k, -c["be"+T]*k, -c["wr"+T]*k, c["sw"+T]*k, c["tw"+T]*D2R
            e = np.clip(s*1.35-w["lag"]*.35, 0, 1)
            e = e*e*(3-2*e)
            p = w["piv"] + (w["sp"]-w["piv"])*e[:, None]
            q = turn(w["axis"], w["ang"]*e)
            fe = w["feather"]
            lift = np.where(fe, c["ruff"]*(10+22*w["hash"])*(1-.75*e)*np.where(w["row"], 1, .25)+w["lift"], 0)
            q = q @ turn(w["lat"], lift*D2R)
            if w["turn"].any():
                q = q @ turn(w["n0"], w["turn"]*D2R)
            p += w["n0"]*(np.where(fe, c["puff"]*.7*(1-e), 0))[:, None]
            if s > 0:
                h, g = w["hand"] > 0, w["wrist"]
                eh, lag = e[h], w["lag"][h]
                wp = np.array(g["piv"]) + (np.array(g["sp"])-g["piv"])*eh[:, None]
                yaw = turn(Y, wr*72*eh*(1-.12*lag))
                d = np.einsum("nij,nj->ni", yaw @ turn(X, be*eh*.5), p[h]-wp)
                p[h] = d+wp
                q[h] = yaw @ turn(X, be*eh*(.5+.7*lag)) @ q[h]
                qc = turn(X, fl*e) @ turn(Y, sw*e) @ turn(Z, tw*e*(.4+.6*w["hand"]))
                sh = SHOULDER*(1, 1, sd)
                p = np.einsum("nij,nj->ni", qc, p-sh)+sh
                q = qc @ q
            P[w["b"]] = body(p)
            R[w["b"]] = qB @ q
            S[w["b"]] = np.where(w["row"] == 8, max(.01, ss(.6, .92, s)), 1)     # the lining only shows on an open wing
        t = self.scap
        p = t["piv"].copy()
        p[:, 1] += c["puff"]*.6
        p[:, 2] += c["puff"]*.4*t["sd"]
        P[t["b"]] = body(p)
        R[t["b"]] = qB @ turn(Z, -(c["ruff"]*(8+18*t["hash"])+t["lift"])*D2R)
        # legs: the foot goes to its target, the ankle bends backwards
        for T, L in self.legs.items():
            H = body(L["hip"])
            F = L["ft"] + (c["px"+T], c["py"+T], c["pz"+T])
            if c["air"] > 0:
                F = F + (body(F)-F)*clamp(c["air"])
            tu = clamp(c["tu"+T])
            if tu > 0:
                F = F + (body(np.array((-5.6, 6.1, 1.7*L["sd"])))-F)*tu
            l1, l2 = L["l1"], L["l2"]
            u = F-H
            d = math.sqrt(u @ u)
            u = u/d
            lo, hi = l1-l2+.3, l1+l2-.02
            if not lo <= d <= hi:
                d = clamp(d, lo, hi)
                F = H+u*d
            a = (d*d+l1*l1-l2*l2)/(2*d)
            back = qB @ (-1., -.12, 0.)
            back -= u*(back @ u)
            back /= math.sqrt(back @ back)
            A = H+u*a+back*math.sqrt(max(0, l1*l1-a*a))
            for name, at, to, r0, r1 in (("tibia", H, A, L["hip"], L["ank"]), ("tarsus", A, F, L["ank"], L["ft"])):
                i = id_[name+T]
                f, g = qB @ (r1-r0), to-at
                P[i], R[i] = at, between(f/math.sqrt(f @ f), g/math.sqrt(g @ g)) @ qB
            ta = R[id_["tarsus"+T]]
            i = id_["foot"+T]
            P[i] = F
            R[i] = part(qB, clamp(max(c["air"], tu))) @ euler(c["pw"+T], c["pp"+T]-105*tu, 0)
            cu, te, sp = c["cu"+T]+.75*tu, c["te"+T], c["ts"+T]
            for n, o in enumerate(L["toes"]):
                hal, side = n == 3, (0, 1, -1, 0)[n]*L["sd"]
                pj, pr = i, L["ft"]
                for j, ang in zip(o["id"], (-48*cu+(-te*.35 if hal else te), -62*cu+(0 if hal else -te*.25), -30*cu)):
                    P[j] = R[pj] @ (rest[j]-pr) + P[pj]
                    r = R[pj]
                    if j == o["id"][0] and side:
                        r = r @ turn(YT, -side*(sp*14-cu*16)*D2R)
                    R[j] = r @ turn(o["ax"], ang*D2R)
                    pj, pr = j, rest[j]
            if T == "R":
                for n in ("legRing", "string"):
                    rigid(n, L["ank"], A, ta)
        # world poses -> local ones, so that a turned or scaled bone (wear, variation) takes its children along
        scale = np.where(self.own[:, None], self.scale, self.scale*S[:, None])
        A, O = np.empty_like(R), np.empty_like(P)
        i = self.root
        A[i], O[i] = R[i]*scale[i][:, None, :], P[i]
        for i in self.levels:
            q = self.parent[i]
            inv = R[q].transpose(0, 2, 1)
            A[i] = A[q] @ (inv @ R[i] @ self.yaw[i]*scale[i][:, None, :])
            O[i] = np.einsum("nij,nj->ni", A[q], np.einsum("nij,nj->ni", inv, P[i]-P[q]))+O[q]
        self.M[:, :, :3] = A
        self.M[:, :, 3] = O-np.einsum("nij,nj->ni", A, rest)
        return self.M


SKIN = """
uniform sampler2D skinData; uniform sampler2D bones; uniform vec3 morph; uniform vec3 oldMorph; uniform int inner;
vec4 datum(int k){ int i=gl_VertexID*5+k; return texelFetch(skinData, ivec2(i%640, i/640), 0); }
mat3x4 bone(float b, int row){ int x=int(b)*3; row+=inner; return mat3x4(texelFetch(bones,ivec2(x,row),0),texelFetch(bones,ivec2(x+1,row),0),texelFetch(bones,ivec2(x+2,row),0)); }
mat3x4 blend(vec4 id, vec4 w, int row){ return bone(id.x,row)*w.x+bone(id.y,row)*w.y+bone(id.z,row)*w.z+bone(id.w,row)*w.w; }
"""
VS = """#version 330
layout(location=0) in vec3 vertexPosition; layout(location=1) in vec2 vertexTexCoord; layout(location=2) in vec3 vertexNormal;
uniform mat4 mvp; uniform mat4 matModel;
""" + SKIN + """
out vec4 fragColor; out vec3 wp; out vec3 localPos; out vec2 uv; out vec3 smoothDirection; out vec3 previousLocal;
void main(){
  vec4 id=datum(0), w=datum(1); vec3 a=datum(2).xyz, b=datum(3).xyz, c=datum(4).xyz;
  mat3x4 m=blend(id,w,0);
  vec3 p=vec4(vertexPosition+a*morph.x+b*morph.y+c*morph.z,1.)*m;
  previousLocal=vec4(vertexPosition+a*oldMorph.x+b*oldMorph.y+c*oldMorph.z,1.)*blend(id,w,1);
  smoothDirection=mat3(matModel)*(vec4(vertexNormal,0.)*m);
  fragColor=vec4(1.); uv=vertexTexCoord; localPos=p; wp=(matModel*vec4(p,1.)).xyz; gl_Position=mvp*vec4(p,1.);
}"""
MAIN = """
uniform sampler2D plumage;
void main(){
  vec4 old=previousObject*vec4(previousLocal,1.);
  motion=old.w>.01 ? vec4(old.xy/old.w*.5+.5,old.w,1.) : vec4(0.,0.,-1.,1.);
  vec4 tex=texture(texture0,uv);
  if(tex.a<.45) discard;
  vec4 s=texture(plumage,uv);                                  // normal x, normal y, roughness, neck shine
  vec3 n=normalize(smoothDirection), dx=dFdx(wp), dy=dFdy(wp), eye=normalize(wetView-wp);
  vec3 g=cross(dx,dy); if(dot(g,eye)<0.) g=-g;
  if(dot(n,g)<0.) n=-n;                                        // the far side of a feather
  vec2 ux=dFdx(uv), uy=dFdy(uv);
  vec3 q1=cross(dy,n), q0=cross(n,dx), T=q1*ux.x+q0*uy.x, B=q1*ux.y+q0*uy.y;
  float k=inversesqrt(max(max(dot(T,T),dot(B,B)),1e-20));
  vec2 xy=(s.xy*2.-1.)*.8;
  vec3 N=normalize(T*k*xy.x+B*k*xy.y+n*sqrt(max(.05,1.-dot(xy,xy))));
  vec3 c=tex.rgb;
  float nv=abs(dot(N,eye));
  vec3 shine=mix(vec3(.62,.10,.55),vec3(.04,.62,.34),smoothstep(.28,.8,nv));
  c=mix(c,sqrt(shine)*(.2+.9*dot(c,vec3(.333))),s.a*.3);
  float shade=sunShadow(wp,n), visibility=1.-shade;
  float gloss=1.-s.b;
  vec3 h=normalize(eye+SUNL);
  c=actorLight(c,wp,N,SUNL,lampTint,visibility);
  c+=SUNCOL*(shd.x-min(shade,shd.x))*(.04+.5*gloss*gloss)*pow(max(dot(N,h),0.),mix(8.,160.,gloss*gloss))*step(0.,dot(n,SUNL));
  if(wetInfo.x>.005) c=rainFilm(c,N,wp,wetView-wp,wetSkyH,wetInfo.x*.4);
  if(spotInfo.x>.5||fireLights[0].w>0.){ vec3 l=spotLight(wp,N); c=c*(1.+.9*l)+l*.2; }
  finalColor=vec4(c,1.);
}"""
SHADOW_FS = "#version 330\nin vec3 localPos; uniform vec4 colDiffuse; out vec4 finalColor; void main(){ finalColor=colDiffuse; }"
_shaders = None


def _shader(vs, fs):
    sh = rl.load_shader_from_memory(vs, fs)
    if sh.id == rl.rl_get_shader_id_default():
        raise RuntimeError("pigeon shader")
    for name, unit in (("plumage", 1), ("skinData", 2), ("bones", 4)):
        loc = rl.get_shader_location(sh, name)
        if loc >= 0:
            rl.set_shader_value(sh, loc, rl.ffi.new("int *", unit), rl.SHADER_UNIFORM_INT)
    return sh, rl.get_shader_location(sh, "morph"), rl.get_shader_location(sh, "oldMorph"), rl.get_shader_location(sh, "inner")


def shaders():
    global _shaders
    if _shaders is None:
        fs = gl3d._object_fs()
        lit = _shader(VS, fs[:fs.index("void main(){")] + MAIN)
        gl3d._sun_register(lit[0])
        _shaders = lit, _shader(VS, SHADOW_FS)
    return _shaders


def _texture(array, fmt, mip=False):
    a = np.ascontiguousarray(array)
    im = rl.Image(rl.ffi.cast("void *", rl.ffi.from_buffer(a)), a.shape[1], a.shape[0], 1, fmt)
    t = rl.load_texture_from_image(im)
    if mip:
        rl.gen_texture_mipmaps(rl.ffi.addressof(t))
        rl.set_texture_filter(t, rl.TEXTURE_FILTER_ANISOTROPIC_8X)
    else:
        rl.set_texture_filter(t, rl.TEXTURE_FILTER_POINT)
    rl.set_texture_wrap(t, rl.TEXTURE_WRAP_CLAMP)
    return t


class Bird:
    """One baked pigeon: load() on any thread, then upload() and draw() on the window's thread."""
    def __init__(self, index):
        with np.load(ASSETS / f"{index:02d}.npz") as z:
            d = {k: z[k] for k in z.files}
        self.meta = m = json.loads(bytes(d["meta"]))
        self.rig = Rig(m)
        self.size = m["size"]

        def picture(key, size=None):
            im = Image.open(io.BytesIO(d[key].tobytes()))
            return np.asarray(im if size is None else im.resize((size, size)))
        o = picture("surface")
        ao = np.asarray(Image.fromarray(o[:, :, 0]).resize((2048, 2048)), np.float32)/255
        colour = np.empty((2048, 2048, 4), np.uint8)
        colour[:, :, :3] = picture("colour")*(.45+.55*ao)[:, :, None]
        colour[:, :, 3] = picture("alpha")
        self.pixels = colour, np.dstack((picture("normal")[:, :, :2], o[:, :, 1:3]))
        n = len(d["pos"])
        tip = d["bone"][np.arange(n), d["weight"].argmax(1)] == self.rig.id["beakTip"]
        x, y = (np.minimum(d["uv"][tip].astype(int)*2048//65535, 2047)).T
        self.horn = colour[y, x, :3].mean(0)/255                 # its own beak colour, for beak.py
        self.vertices = (d["pos"]/500.).astype(np.float32), (d["uv"]/65535.).astype(np.float32), (d["nor"]/127.).astype(np.float32), d["index"].astype(np.uint16)
        rows = np.zeros((n, 5, 4), np.float32)
        rows[:, 0] = d["bone"]
        w = d["weight"].astype(np.float32)
        rows[:, 1] = w/w.sum(1, keepdims=True)
        rows[:, 2:, :3] = d["morph"]/2000.
        size = math.ceil(n*5/640)*640
        self.rows = np.zeros((size, 4), np.float32)
        self.rows[:n*5] = rows.reshape(-1, 4)
        self.rows = self.rows.reshape(-1, 640, 4)
        self.bones = np.zeros((4, len(m["bones"])*3, 4), np.float32)     # this frame and the last one, then both as the bird sees itself
        names = [b["n"] for b in m["bones"]]
        gone = np.array([n.startswith(("head", "neck2", "neck3", "neck4", "neck5")) for n in names])
        for i, b in enumerate(m["bones"]):
            gone[i] |= b["parent"] >= 0 and gone[b["parent"]]
        self.gone, self.legs = gone, np.array([n.startswith(("tibia", "tarsus", "foot", "toe", "legRing", "string")) for n in names])
        self.legs_side = np.array([-1. if n.endswith("L") else 1. for n in names])[self.legs]     # legRing and string sit on the right one
        self.morph = self.old_morph = (0., 0., 0.)
        self.mesh = None

    def upload(self):
        pos, uv, nor, index = self.vertices
        cast, buf = rl.ffi.cast, rl.ffi.from_buffer
        m = self.mesh = rl.Mesh()
        m.vertexCount, m.triangleCount = len(pos), len(index)//3
        m.vertices, m.texcoords, m.normals = (cast("float *", buf(a)) for a in (pos, uv, nor))
        m.indices = cast("unsigned short *", rl.mem_alloc(index.nbytes))      # raylib draws by index only while this is set, and frees it
        rl.ffi.memmove(m.indices, buf(index), index.nbytes)
        rl.upload_mesh(rl.ffi.addressof(m), False)
        m.vertices = m.texcoords = m.normals = rl.ffi.NULL
        self.model = rl.load_model_from_mesh(m)
        self.mesh = self.model.meshes[0]
        rgba, f32 = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8, rl.PIXELFORMAT_UNCOMPRESSED_R32G32B32A32
        self.textures = [_texture(self.pixels[0], rgba, True), _texture(self.pixels[1], rgba, True), _texture(self.rows, f32), _texture(self.bones, f32)]
        self.pixels = self.rows = self.vertices = None
        mat = self.material = self.model.materials[0]
        for slot, t in zip((0, 1, 2, 4), self.textures):
            mat.maps[slot].texture = t
        if gl3d.SHADOW_TEX is not None:
            mat.maps[3].texture = gl3d.SHADOW_TEX
        if gl3d.REFLECTION_TEX is not None:
            mat.maps[5].texture = gl3d.REFLECTION_TEX
        mat.shader = shaders()[0][0]
        self.fresh = True

    def inside(self, reach, apart=1.):
        """The bones for its own eyes: the head and neck shrink to a point under the skin, so the body stays a closed shape with nothing to
        look into, and the legs reach forward by `reach` at the toes, out from under the breast."""
        rig = self.rig
        m = rig.M.copy()
        m[self.gone, :, :3] = 0
        m[self.gone, :, 3] = rig.P[rig.id["neck1"]]
        if reach:
            hip = max(3., float(rig.P[rig.id["tibiaL"]][1]))
            legs = m[self.legs]
            legs[:, 0] -= legs[:, 1]*(reach/hip)
            legs[:, 0, 3] += reach
            out = self.legs_side*reach*.2*apart                        # and a little apart, or the beak would hide them
            legs[:, 2] -= legs[:, 1]*(out/hip)[:, None]
            legs[:, 2, 3] += out
            m[self.legs] = legs
        return m

    def set_pose(self, c, reach=0., apart=1.):
        new = self.rig.pose(c).reshape(-1, 4)
        for i, m in ((0, new), (2, self.inside(reach, apart).reshape(-1, 4))):
            self.bones[i+1] = m if self.fresh else self.bones[i]
            self.bones[i] = m
        morph = max(-.4, c["puff"]), c["crop"]+self.meta["crop"], self.meta["thin"]
        self.old_morph, self.morph = morph if self.fresh else self.morph, morph
        self.fresh = False
        rl.update_texture(self.textures[3], rl.ffi.cast("void *", rl.ffi.from_buffer(self.bones)))

    def draw(self, motion, matrix, shadow=None, inside=False):
        """matrix: bird -> world; shadow: (matrix onto the floor, opacity); inside: seen through its own eyes."""
        (lit, morph, old, inner), (flat, flat_morph, _, _) = shaders()
        vec = rl.ffi.new("float[3]", self.morph)
        mat = self.material
        rl.rl_draw_render_batch_active()
        if shadow:
            from render import _gl
            rl.set_shader_value(flat, flat_morph, vec, rl.SHADER_UNIFORM_VEC3)
            mat.shader, mat.maps[0].color = flat, rl.Color(10, 10, 20, int(shadow[1]))
            _gl()["depthfunc"](0x0201)                           # each pixel darkens once
            rl.draw_mesh(self.mesh, mat, shadow[0])
            _gl()["depthfunc"](0x0203)
            mat.shader, mat.maps[0].color = lit, rl.WHITE
        rl.set_shader_value(lit, morph, vec, rl.SHADER_UNIFORM_VEC3)
        rl.set_shader_value(lit, old, rl.ffi.new("float[3]", self.old_morph), rl.SHADER_UNIFORM_VEC3)
        rl.set_shader_value(lit, inner, rl.ffi.new("int *", 2 if inside else 0), rl.SHADER_UNIFORM_INT)
        motion.draw(self.mesh, mat, matrix, "pigeon", 0)

    def close(self):
        if self.mesh is not None:
            from renderer_v2.motion import LIVE
            LIVE.pop(self.mesh.vaoId, None)
            for t in self.textures:
                rl.unload_texture(t)
            for slot in range(6):
                self.material.maps[slot].texture = rl.Texture()
            self.material.shader = rl.Shader(rl.rl_get_shader_id_default(), rl.rl_get_shader_locs_default())
            rl.unload_model(self.model)
            self.mesh = None
