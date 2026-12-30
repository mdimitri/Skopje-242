"""Building-owned facade captures shared by prism and depth-correct sprite LODs.

Captures run outside the main 3D pass, one building at a time. Atlas groups are
bounded and contain only geometry identified by the world's per-building spans.
"""
import math
import os
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pyray as rl
import raylib as RL

import gl3d
import renderer_v2
from lightmap import SKIP_MATS, BUILDING_WIN_R

WIN_VS = """#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord; in vec4 vertexColor;
uniform mat4 mvp;
out vec2 fragTexCoord; out vec3 wp;
void main(){ fragTexCoord = vertexTexCoord; wp = vertexPosition;
             gl_Position = mvp * vec4(vertexPosition, 1.0); gl_Position.z -= 0.0003 * gl_Position.w; }"""

_ORIG_DRAW_MODEL = rl.draw_model

SIZE = 64
GROUP = 16
MAX_GROUPS = 128            # LRU-evicts off-screen chunks; keeps distant atlas VRAM bounded
PACE = 10                                    # rest this many times as long as the last pictures took: at most ~9 % of the time
SPRITE_DISTANCE = 1200.0
CAPTURE_SCALE = 4.0 / 3.0                    # eight transparent border pixels protect each face's mip levels
NAMES = ("A", "B", "roof", "white", "panel", "house", "graf", "brick", "conc", "concg", "cream", "mix") + gl3d.SURF_NAMES + ("glaz", "glaz")
# Camera forward, screen right and screen up for the four walls and roof.
VIEWS = (((1, 0, 0), (0, 0, 1), (0, 1, 0)),
         ((-1, 0, 0), (0, 0, -1), (0, 1, 0)),
         ((0, 0, 1), (-1, 0, 0), (0, 1, 0)),
         ((0, 0, -1), (1, 0, 0), (0, 1, 0)),
         ((0, -1, 0), (1, 0, 0), (0, 0, -1)))

VS = """#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord;
uniform mat4 mvp;
uniform vec3 eye, right, up;
uniform vec3 low[16], high[16];
uniform int sprite;
out vec3 card;
flat out int building; flat out mat2 basis;
void main(){
  vec3 wp;
  building = int(vertexTexCoord.x + 0.5);
  float a = vertexTexCoord.y;
  basis = mat2(cos(a),sin(a),-sin(a),cos(a));
  vec3 c = (low[building] + high[building]) * 0.5;
  wp = vertexPosition;
  wp.xz = c.xz + basis*(wp.xz-c.xz);
  if(sprite == 1){
    float r = length(high[building] - low[building]) * 0.5;
    // A sphere's tangent plane needs a slightly larger card in perspective.
    vec3 delta = c-eye;
    float depth = dot(delta,cross(up,right));
    vec2 offset = vec2(dot(delta,right),dot(delta,up));
    // Project the sphere's tangent bounds onto the card, including off-axis shift.
    float den = max(depth*depth-r*r,.01);
    vec2 extent = r*depth*sqrt(den+offset*offset)/den;
    vec2 xy = offset*r*r/den + extent*vertexPosition.xy;
    wp = c + right*xy.x + up*xy.y;
  }
  card = wp;
  gl_Position = mvp * vec4(wp, 1.0);
}"""

# fade: viewer x, z, distance where the dissolve starts, distance where nothing is left (0 = off)
FADE_FN = """bool farFade(vec2 p, vec4 fade){
  if(fade.w <= 0.0) return false;
  float grain = fract(52.9829189*fract(dot(floor(gl_FragCoord.xy), vec2(0.06711056,0.00583715))));
  return grain < (length(p-fade.xy)-fade.z)/(fade.w-fade.z);
}
"""
# The same sun, sky light and air as the full meshes (gl3d.BUILD_FS without the close-up detail): the swap keeps its colour,
# and the far edge sinks into the haze like everything else. Reads the global wp, the world position.
FAR_FN = gl3d.BUMP_FN + FADE_FN + """vec3 farLight(vec3 c, vec3 n, float gain){
#ifdef SK242_V2
  float shadow=sunShadow(wp,n);
  float dist=length(wp-wetView);
  vec3 dir=(wp-wetView)/max(0.001,dist);
  float ndl=dot(n,SUNL);
  float daySun=clamp(shd.x/0.92,0.0,1.0)*(1.0-hazeInfo.z)*(1.0-0.75*hazeInfo.y);
  // Contre-jour skyline darkening: fade in smoothly beyond the near-chunk boundary so near and far
  // buildings never jump in brightness, while distant backlit silhouettes still have crisp depth.
  float farK=smoothstep(160.0,480.0,dist);
  float sunAlign=smoothstep(0.08,0.84,dot(dir,SUNL));
  float lowSun=smoothstep(0.85,0.05,SUNL.y);
  float unlitFace=1.0-smoothstep(-0.08,0.28,ndl);
  float backSil=sunAlign*unlitFace*daySun*(0.40+0.60*lowSun)*farK;
  float urbanShadow=smoothstep(150.0,320.0,dist)*lowSun*(1.0-smoothstep(4.0,26.0,wp.y-wetView.y+12.0))*0.28;
  float vis=clamp((shd.x-shadow)/0.92,0.0,1.0)*(1.0-urbanShadow);
  float baked=0.52+0.55*max(dot(n,vec3(-0.4494,0.799,-0.3995)),0.0);
  vec3 base=pow(clamp(c/baked,0.0,1.0),vec3(2.2));
  vec3 hemi=mix(vec3(0.25,0.22,0.19),vec3(0.52,0.59,0.72),n.y*0.5+0.5)*0.86;
  hemi*=mix(vec3(1.0),vec3(0.36,0.42,0.56),backSil*0.62);
  vec3 direct=SUNCOL*0.76*max(ndl,0.0)*vis;
  vec3 lit=gain*pow(base*(hemi*skyFill()*ambientTint+direct),vec3(1.0/2.2));
  float airShadow=clamp(sunAlign*(0.30+0.70*unlitFace)*daySun*(0.50+0.50*lowSun)*farK*0.65,0.0,1.0);
  return airAtShadowed(lit,dist,wp,airShadow);
#else
  c = relight(c, n, n, 0.88, 0.0);
  c *= mix(1.0, (0.52 + 0.55 * max(dot(n, SUNL), 0.0)) / (0.52 + 0.55 * max(dot(n, vec3(-0.4494, 0.7990, -0.3995)), 0.0)), clamp(shd.x / 0.92, 0.0, 1.0));
  c = rainHaze(gain*golden(c, n, 0.0), length(wp - wetView));
  float ge = max(0.0, c.g - max(c.r, c.b));
  return vec3(c.r + ge * 0.06, c.g - ge * 0.12, c.b * 0.90);
#endif
}
"""
FS = """#version 330
in vec3 card; flat in int building; flat in mat2 basis;
vec3 wp;
uniform mat4 mvp;
uniform sampler2D texture0, texture1;
uniform vec3 eye, low[16], high[16], cityTint;
uniform float darkness;
uniform int glowPass;
uniform vec3 lightCenter;
uniform vec4 fade;
out vec4 finalColor;
""" + FAR_FN + """
vec3 windowEmission(vec2 uv,float level){
#ifdef SK242_V2
    vec3 data=textureLod(texture1,uv,level).rgb;
    float seed=clamp(data.g/max(data.r,.001),0.,1.);
    float schedule=hazeInfo.w;
    vec3 resolved=roomLight(seed,schedule,data.b>.5)*data.r;
    // Once several panes share a texel, preserve expected radiant energy.
    vec3 filtered=vec3(.55,.45,.31)*mix(data.b,data.r,schedule);
    return mix(resolved,filtered,smoothstep(.15,1.8,level))*min(1.,darkness*1.4);
#else
    return textureLod(texture1,uv,level).rgb*1.1*min(1.0,darkness*1.4)*0.95;
#endif
}
void main(){
  vec3 lo = low[building], hi = high[building];
  vec3 c = (lo+hi)*0.5;
  vec3 origin = eye-c, worldRay = normalize(card-eye);
  vec3 ray = worldRay;
  origin.xz = origin.xz*basis;
  ray.xz = ray.xz*basis;
  vec3 inv = 1.0 / mix(vec3(0.000001), ray, greaterThan(abs(ray),vec3(0.000001)));
  vec3 a = (lo-c-origin)*inv, b = (hi-c-origin)*inv;
  vec3 entry = min(a,b), leave = max(a,b);
  float t = max(max(entry.x, entry.y), entry.z);
  if(t < 0.0 || t > min(min(leave.x, leave.y), leave.z)) discard;
  vec3 p = eye + worldRay*t, local = origin + ray*t;
  if(farFade(p.xz, fade)) discard;
  wp = p;
  vec3 span = max(hi-lo, vec3(.01)) * (4.0/3.0);
  vec2 uv; int face;
  if(entry.y >= entry.x && entry.y >= entry.z){
    if(ray.y > 0.0) discard;
    face=4; uv=vec2(local.x, -local.z);
  }else if(entry.x >= entry.z){
    face=ray.x < 0.0 ? 1 : 0;
    uv=vec2(ray.x < 0.0 ? -local.z : local.z, local.y);
  }else{
    face=ray.z < 0.0 ? 3 : 2;
    uv=vec2(ray.z < 0.0 ? local.x : -local.x, local.y);
  }
  vec2 scale = face == 4 ? span.xz : face < 2 ? span.zy : span.xy;
  // Differentiate before atlas packing. A face change is not a huge texel footprint.
  vec3 dx=dFdx(local)/span, dy=dFdy(local)/span;
  vec2 du=face==4 ? dx.xz : face<2 ? dx.zy : dx.xy;
  vec2 dv=face==4 ? dy.xz : face<2 ? dy.zy : dy.xy;
  uv=clamp(uv/scale+0.5, vec2(0.5/64.0), vec2(63.5/64.0));
  vec2 atlasSize=vec2(textureSize(texture0,0));
  float rows=atlasSize.y/64.0;
  uv=vec2((float(face)+uv.x)/5.0, 1.0-(float(building)+1.0-uv.y)/rows);
  float footprint=64.*max(length(du),length(dv));
  float level=clamp(log2(max(footprint,1.0)),0.0,3.0);
  vec4 day=textureLod(texture0,uv,level);
  if(day.a < 0.15) discard;
  if(glowPass == 1){
    vec3 glow=windowEmission(uv,level);
    glow *= 1.0-smoothstep(lightCenter.z*0.75,lightCenter.z,length(p.xz-lightCenter.xy));
    finalColor=vec4(glow,1.0);
  }else{
    vec3 n = face == 4 ? vec3(0,1,0) : face < 2 ? vec3(face == 1 ? 1 : -1, 0, 0) : vec3(0, 0, face == 3 ? 1 : -1);
    n.xz = basis*n.xz;
    vec3 surface=farLight(day.rgb/day.a, n, 1.-.2*moonFill);     // divided: the empty texels around the building are black, mips mixed them in as a dark outline
    if(darkness>0.02){
      vec3 glow=windowEmission(uv,level);
      glow *= 1.0-smoothstep(lightCenter.z*0.75,lightCenter.z,length(p.xz-lightCenter.xy));
      // Night.draw applies cityTint after this pass; preserve the former untinted window emission.
#ifdef SK242_V2
      glow *= transmission(wp);
#endif
      surface += glow/max(cityTint,vec3(0.06));
    }
    finalColor=vec4(surface,1.0);
  }
  vec4 clip=mvp*vec4(p,1.0);
  gl_FragDepth=clip.z/clip.w*0.5+0.5;
}"""


def oriented_box(parts, lo, hi):
    """World center with local half-extents, and yaw from the horizontal mesh hull."""
    from shapely import LineString
    points = [arrays[0][:, ::2] for _, arrays in parts if len(arrays[0])]
    if not points:
        return lo, hi, 0.
    # Quantize and deduplicate XZ vertices on a 0.25 m grid before building the
    # hull so dense Ultra triangle soups take <0.05 ms instead of 3-6 ms under the GIL.
    vertices = np.concatenate(points)
    if len(vertices) < 3:
        return lo, hi, 0.
    if len(vertices) > 64:
        q = np.rint(vertices * 4.0).astype(np.int32)
        packed = (q[:, 0].astype(np.int64) << 32) | (q[:, 1].astype(np.int64) & 0xFFFFFFFF)
        _, idx = np.unique(packed, return_index=True)
        vertices = vertices[idx]
        if len(vertices) < 3:
            return lo, hi, 0.
    hull = LineString(vertices).convex_hull
    if hull.geom_type != "Polygon":
        return lo, hi, 0.
    rect = np.asarray(hull.minimum_rotated_rectangle.exterior.coords)
    dx, dz = rect[1] - rect[0]
    angle = math.remainder(math.atan2(dz, dx), math.pi/2)
    u, v = math.cos(angle), math.sin(angle)
    basis = np.array([[u, -v], [v, u]])
    center = (rect[0]+rect[2])*.5
    half = np.abs((rect[0]-center) @ basis)
    x, z = center-half
    X, Z = center+half
    return (x, lo[1], z), (X, hi[1], Z), angle


def prism_vertices(lo, hi):
    x, y, z = lo
    X, Y, Z = hi
    faces = (((x,y,z),(x,y,Z),(x,Y,Z),(x,Y,z)),
             ((X,y,Z),(X,y,z),(X,Y,z),(X,Y,Z)),
             ((X,y,z),(x,y,z),(x,Y,z),(X,Y,z)),
             ((x,y,Z),(X,y,Z),(X,Y,Z),(x,Y,Z)),
             ((x,Y,z),(x,Y,Z),(X,Y,Z),(X,Y,z)))
    return [q[i] for q in faces for i in (0,1,2,0,2,3)]


def material_spans(spans):
    """Combine adjacent slices of the same chunk mesh without including gaps."""
    merged = []
    for mat, start, count in sorted(spans):
        if merged and merged[-1][0] == mat and merged[-1][1] + merged[-1][2] == start:
            merged[-1][2] += count
        else:
            merged.append([mat, start, count])
    return merged


def _atlas(w, h):
    """A render texture without the depth buffer raylib adds: the faces are only copied in, and 40 % of the video memory is saved."""
    fbo = rl.rl_load_framebuffer()
    rl.rl_enable_framebuffer(fbo)
    tid = rl.rl_load_texture(rl.ffi.NULL, w, h, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8, 1)
    rl.rl_framebuffer_attach(fbo, tid, rl.RL_ATTACHMENT_COLOR_CHANNEL0, rl.RL_ATTACHMENT_TEXTURE2D, 0)
    rl.rl_disable_framebuffer()
    return rl.RenderTexture(fbo, rl.Texture(tid, w, h, 1, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8), rl.Texture(0, w, h, 1, 19))


class Captures:
    def __init__(self, world, textures):
        self.w, self.textures = world, textures
        self.groups = OrderedDict()
        self.next_capture = 0.0
        self.view_uniforms = None
        self.tile = rl.load_render_texture(SIZE * len(VIEWS), SIZE)      # one building, its faces side by side
        self.shader = rl.load_shader_from_memory(VS, FS)
        gl3d._sun_register(self.shader)
        win_fs = "#version 330\n" + renderer_v2.shader("surface.glsl") + "uniform sampler2D texture0;\n" + renderer_v2.shader("opening.glsl") + """
in vec2 fragTexCoord; in vec3 wp;
uniform float wglow;
out vec4 finalColor;
void main(){
    vec3 n=normalize(cross(dFdx(wp),dFdy(wp)));
    float lum=dot(texture(texture0,fragTexCoord).rgb,vec3(.333333));
    vec3 data=openingData(wp,n,fragTexCoord,lum);
    finalColor=vec4(wglow>0. ? data : vec3(0.),1.);
}"""
        self.windows = rl.load_shader_from_memory(WIN_VS, win_fs)
        self.paint = rl.load_shader_from_memory(rl.ffi.NULL, """#version 330
in vec2 fragTexCoord; in vec4 fragColor;
uniform sampler2D texture0;
out vec4 finalColor;
void main(){
    vec3 c;
    if(fragTexCoord.y >= -4096.) c=texture(texture0,fragTexCoord).rgb*fragColor.rgb;
    else if(fract(-fragTexCoord.y)>.8)
        c=fragColor.a*mix(vec3(1.,.72,.45),vec3(.76,.86,.72),fragTexCoord.x/.6);
    else c=.88*fragColor.rgb;
    finalColor=vec4(c,1.);
}""")
        if not all(rl.is_shader_valid(sh) for sh in (self.shader,self.windows,self.paint)):
            raise RuntimeError("building LOD shaders did not compile")
        self.loc = {n: rl.get_shader_location(self.shader, n) for n in
                    ("eye", "right", "up", "low", "high", "sprite", "darkness", "texture1", "glowPass", "lightCenter", "cityTint", "fade")}
        self.wloc_wc = rl.get_shader_location(self.windows, "wc")
        self.wloc_wglow = rl.get_shader_location(self.windows, "wglow")
        self._c_int0 = rl.ffi.new("int *", 0)
        self._c_int1 = rl.ffi.new("int *", 1)
        self._c_flt = rl.ffi.new("float *", 0.0)
        self._c_vec3 = rl.ffi.new("float[3]")
        self._saved_sh = rl.ffi.new("Shader *")
        self._zero = rl.Vector3(0, 0, 0)
        self._chunk_groups = {}
        self._ex = ThreadPoolExecutor(1, "lod-prep")
        self._lod_map = {k: ch["lod"] for k, ch in world.chunks.items() if ch.get("lod")}
        self._ident = rl.matrix_identity()

    def _new(self, records):
        atlases = [_atlas(SIZE*5, SIZE*len(records)) for _ in range(2)]
        for rt in atlases:
            rl.begin_texture_mode(rt)
            rl.clear_background(rl.BLANK)
            rl.end_texture_mode()
            rl.set_texture_filter(rt.texture, rl.TEXTURE_FILTER_BILINEAR)
            rl.set_texture_wrap(rt.texture, rl.TEXTURE_WRAP_CLAMP)
        bounds = tuple(rl.ffi.new("float[]", [value for record in records for value in record[index]])
                       for index in (0, 1))
        low = np.min([r[0] for r in records], axis=0)
        high = np.max([r[1] for r in records], axis=0)
        center = tuple(((low + high) * .5).tolist())
        radius = float(np.linalg.norm(high - low) * .5)
        extent = max(math.dist(r[0], r[1]) for r in records)
        return {"radius": radius, "extent": extent, "records": records, "atlases": atlases, "done": 0, "models": [],
                "bounds": bounds, "boxes": [], "center": center}

    def _arrays(self, key, record):
        """One building's triangles by material. Reads and slices the chunk's meshes, so it runs on the lod-prep thread."""
        out = []
        for mat, start, count in material_spans(record[2]):
            if mat == 6 and "graf" not in self.textures:
                continue
            off, n = self.w.chunks[key]["m"][mat]
            if off >= 1 << 44:
                arrays = self.w._ultra.capture(off, start, count)
            else:
                arrays = tuple(a[start:start+count].copy() for a in self.w.mesh_arrays(off, n))
            out.append((mat, arrays))
        return out, oriented_box(out, *record[:2])

    def _finalize(self, key, group, deadline):
        mip_idx = group.get("mip_done", 0)
        while mip_idx < len(group["atlases"]):
            rt = group["atlases"][mip_idx]
            rl.gen_texture_mipmaps(rt.texture)
            rl.set_texture_filter(rt.texture, rl.TEXTURE_FILTER_TRILINEAR)
            mip_idx += 1
            group["mip_done"] = mip_idx
            if mip_idx < len(group["atlases"]) and time.perf_counter() >= deadline:
                return True
        group.pop("mip_done", None)
        for sprite in (False, True):
            pos, uv = [], []
            for i, (low, high, angle) in enumerate(group["boxes"]):
                p = [(x,y,0) for x,y in ((-1,-1),(1,-1),(1,1),(-1,-1),(1,1),(-1,1))] if sprite else prism_vertices(low,high)
                pos.extend(p)
                uv.extend([(i,angle)]*len(p))
            m = gl3d.make_model(pos, uv, np.full((len(pos),4),255,np.uint8))
            m.materials[0].shader = self.shader
            gl3d.set_texture(m, group["atlases"][0].texture)
            if gl3d.SHADOW_TEX is not None:
                m.materials[0].maps[3].texture = gl3d.SHADOW_TEX
            m.materials[0].maps[1].texture = group["atlases"][1].texture
            group["models"].append(m)
        # Populate fast chunk lookup once every group for this chunk has models
        records = self._lod_map.get(key)
        if records:
            gs = [self.groups.get((key, s)) for s in range(0, len(records), GROUP)]
            if all(g is not None and g["models"] for g in gs):
                self._chunk_groups[key] = tuple(gs)
        return True

    def _capture(self, key, group, deadline):
        """One step of the group's next building: upload its triangles, or draw its pictures. False while they are still being read."""
        row = group["done"]
        if row >= len(group["records"]):
            return self._finalize(key, group, deadline)
        models = group.get("cur")
        if models is None:
            job = group.get("job")
            if job is None:
                job = group["job"] = self._ex.submit(self._arrays, key, group["records"][row])
            if not job.done():
                return False
            group["job"] = None
            if row + 1 < len(group["records"]):
                group["job"] = self._ex.submit(self._arrays, key, group["records"][row + 1])
            models = group["cur"] = []
            parts, box = job.result()
            group["boxes"].append(box)
            for buf, values in zip(group["bounds"], box):
                for i, value in enumerate(values):
                    buf[row*3+i] = value
            group["uploads"] = parts[::-1]
        if "uploads" in group:
            while group["uploads"]:
                mat, arrays = group["uploads"][-1]
                if os.name == "nt" and len(arrays[0]) >= 16384:
                    from renderer_v2.upload import Upload
                    if "upload" not in group:
                        group["upload"] = Upload(arrays)
                    m = group["upload"].advance(deadline)
                    if m is None:
                        return True
                    del group["upload"]
                else:
                    m = gl3d.make_model(*arrays)
                group["uploads"].pop()
                if m is not None:
                    gl3d.set_texture(m, self.textures.get(NAMES[mat]) or self.textures["A"])
                    models.append((mat, m))
                if time.perf_counter() >= deadline:
                    return True
            del group["uploads"]
            return True
        lo, hi, angle = group["boxes"][row]
        center = (np.asarray(lo)+hi)*0.5
        scale = max(np.asarray(hi)-lo)*CAPTURE_SCALE
        u, v = math.cos(angle), math.sin(angle)
        rotation = np.array([[u,0,-v],[0,1,0],[v,0,u]])
        half = np.maximum(np.asarray(hi)-lo, .01) * (CAPTURE_SCALE * .5)
        far = max(100.0, float(scale) * 5.0)
        cams = [rl.Camera3D(rl.Vector3(*(center-(rotation @ forward)*scale*2)), rl.Vector3(*center), rl.Vector3(*(rotation @ up)),
                            float(scale), rl.CAMERA_ORTHOGRAPHIC) for forward, _, up in VIEWS]
        self._c_vec3[0], self._c_vec3[1], self._c_vec3[2] = float(center[0]), float(center[2]), 1e7
        rl.set_shader_value(self.windows, self.wloc_wc, self._c_vec3, rl.SHADER_UNIFORM_VEC3)
        # Yield between daylight and emission passes without exposing a
        # half-built group. Each pass owns the scratch tile until it is copied.
        night = group.get("pass", 0)
        atlas = group["atlases"][night]
        rl.begin_texture_mode(self.tile)
        rl.clear_background(rl.BLANK)
        start_face = group.get("face",0)
        for face in range(start_face,len(cams)):
            cam = cams[face]
            rl.begin_mode_3d(cam)
            _, right, up = VIEWS[face]
            w, h = abs(half @ right), abs(half @ up)
            rl.rl_set_matrix_projection(rl.matrix_ortho(-w, w, -h, h, 0.1, far))
            rl.rl_viewport(face*SIZE, 0, SIZE, SIZE)
            rl.rl_disable_backface_culling()
            for mat, m in models:
                material = m.materials[0]
                if night:
                    # Non-window materials still write depth and occlude windows behind them.
                    self._saved_sh[0] = material.shader
                    material.shader = self.windows
                    self._c_flt[0] = 0.0 if mat in SKIP_MATS else 1.0 / 1.1  # store emission without clipping its peak
                    rl.set_shader_value(self.windows, self.wloc_wglow, self._c_flt, rl.SHADER_UNIFORM_FLOAT)
                elif mat == 17:
                    self._saved_sh[0] = material.shader
                    material.shader = self.paint
                RL.DrawMesh(m.meshes[0], material, self._ident)
                if night or mat == 17:
                    material.shader = self._saved_sh[0]
            rl.end_mode_3d()
            if time.perf_counter() >= deadline:
                break
        rl.end_texture_mode()
        # Copy only completed faces before another group reuses the scratch target.
        rl.begin_texture_mode(atlas)
        offset = start_face*SIZE
        rect = rl.Rectangle(offset,0,SIZE*(face+1-start_face),-SIZE)
        rl.draw_texture_rec(self.tile.texture, rect, rl.Vector2(offset,row*SIZE), rl.WHITE)
        rl.end_texture_mode()
        if face+1 < len(cams):
            group["face"] = face+1
            return True
        group.pop("face",None)
        if not night:
            group["pass"] = 1
            return True
        del group["pass"]
        for _, m in models:
            gl3d.free_model(m)
        group["cur"] = None
        group["done"] += 1
        if group["done"] == len(group["records"]):
            return self._finalize(key, group, deadline)
        return True

    def prepare(self, keys, budget_ms=0.8):
        """Takes the missing pictures of the chunks in keys, most wanted first, a few faces per frame."""
        t0 = time.perf_counter()
        if t0 < self.next_capture:
            return
        deadline = t0 + budget_ms / 1000
        groups, lod_map, ready = self.groups, self._lod_map, self._chunk_groups
        wanted = set()
        waiting = 0
        idle = True
        for key in keys:
            if key not in lod_map:
                continue
            # Reserve complete chunks in priority order. Otherwise a full cache
            # of still-in-range rear buildings can starve the new view forever.
            count = (len(lod_map[key])+GROUP-1)//GROUP
            if len(wanted)+count > MAX_GROUPS:
                continue
            wanted.update((key, start) for start in range(0,len(lod_map[key]),GROUP))
            if key in ready:
                continue
            records = lod_map[key]
            for start in range(0, len(records), GROUP):
                g = groups.get((key, start))
                if g is not None and g["models"]:
                    continue
                if g is None:
                    if len(groups) >= MAX_GROUPS:
                        victim = next(k for k in groups if k not in wanted)
                        ready.pop(victim[0], None)
                        self._free(groups.pop(victim))
                    g = groups[(key, start)] = self._new(records[start:start + GROUP])
                idle = False
                while not g["models"] and time.perf_counter() < deadline:
                    if not self._capture(key, g, deadline):
                        waiting += 1                               # its triangles are being read: go on with the next group
                        break
                now = time.perf_counter()
                if waiting >= 3 or now >= deadline:
                    self.next_capture = now + max(0.028, PACE * (now - t0))
                    return
        if idle:
            self.next_capture = t0 + 0.40

    def set_fade(self, fade):
        rl.set_shader_value(self.shader, self.loc["fade"], rl.ffi.new("float[4]", fade), rl.SHADER_UNIFORM_VEC4)

    def _set_view(self, eye, target, camera_up, dark, glow, city_tint):
        view = (eye, target, camera_up, dark, glow, city_tint)
        if view == self.view_uniforms:
            return
        self.view_uniforms = view
        fx, fy, fz = target[0] - eye[0], target[1] - eye[1], target[2] - eye[2]
        fn = math.sqrt(fx * fx + fy * fy + fz * fz) or 1.0
        fx, fy, fz = fx / fn, fy / fn, fz / fn
        rx = fy * camera_up[2] - fz * camera_up[1]
        ry = fz * camera_up[0] - fx * camera_up[2]
        rz = fx * camera_up[1] - fy * camera_up[0]
        rn = math.sqrt(rx * rx + ry * ry + rz * rz) or 1.0
        rx, ry, rz = rx / rn, ry / rn, rz / rn
        ux, uy, uz = ry * fz - rz * fy, rz * fx - rx * fz, rx * fy - ry * fx
        v3 = self._c_vec3
        for name, v in (("eye", eye), ("right", (rx, ry, rz)), ("up", (ux, uy, uz))):
            v3[0], v3[1], v3[2] = v[0], v[1], v[2]
            rl.set_shader_value(self.shader, self.loc[name], v3, rl.SHADER_UNIFORM_VEC3)
        self._c_flt[0] = dark
        rl.set_shader_value(self.shader, self.loc["darkness"], self._c_flt, rl.SHADER_UNIFORM_FLOAT)
        rl.set_shader_value(self.shader, self.loc["glowPass"], self._c_int1 if glow else self._c_int0, rl.SHADER_UNIFORM_INT)
        v3[0], v3[1], v3[2] = target[0], target[2], BUILDING_WIN_R
        rl.set_shader_value(self.shader, self.loc["lightCenter"], v3, rl.SHADER_UNIFORM_VEC3)
        v3[0], v3[1], v3[2] = city_tint
        rl.set_shader_value(self.shader, self.loc["cityTint"], v3, rl.SHADER_UNIFORM_VEC3)

    def draw(self, key, cam, dark, glow=False, sprite_distance=SPRITE_DISTANCE, manage_cull=True, city_tint=(1.0, 1.0, 1.0), fr=None):
        groups = self._chunk_groups.get(key)
        if groups is None:
            records = self._lod_map.get(key)
            if not records:
                return False
            gmap = self.groups
            gs = [gmap.get((key, s)) for s in range(0, len(records), GROUP)]
            if any(g is None or not g["models"] for g in gs):
                return False
            groups = self._chunk_groups[key] = tuple(gs)
        eye = (cam.position.x, cam.position.y, cam.position.z)
        self._set_view(eye, (cam.target.x, cam.target.y, cam.target.z), (cam.up.x, cam.up.y, cam.up.z), dark, glow, city_tint)
        if manage_cull:
            rl.rl_enable_backface_culling()
        sd2 = sprite_distance * sprite_distance
        ex, ey, ez = eye
        loc_lo, loc_hi, loc_sp, loc_t1 = self.loc["low"], self.loc["high"], self.loc["sprite"], self.loc["texture1"]
        sh = self.shader
        c0, c1, zero, ident = self._c_int0, self._c_int1, self._zero, self._ident
        direct = not hasattr(rl.draw_model, "assert_called")
        draw_mesh = RL.DrawMesh
        set_v = RL.SetShaderValueV
        set_s = RL.SetShaderValue
        set_t = RL.SetShaderValueTexture
        u_vec3, u_int = RL.SHADER_UNIFORM_VEC3, RL.SHADER_UNIFORM_INT
        last_sp = -1
        for g in groups:
            nrec = len(g["records"])
            lo_b, hi_b = g["bounds"]
            cx, cy, cz = g["center"]
            d2 = (cx-ex)**2 + (cy-ey)**2 + (cz-ez)**2
            if fr is not None:
                if not fr.sphere(cx, cy, cz, g["radius"]):
                    continue
                # A large building's bounding card can waste more fragments than its prism.
                switch = max(sprite_distance*.62, min(sprite_distance*1.6, g["extent"]*fr.lod_fpx/96.))
                threshold = switch*(.91 if g.get("sprite") else 1.09) + g["radius"]
                sprite = g["sprite"] = int(d2 >= threshold*threshold)
            else:
                sprite = int(d2 >= sd2)
            m = g["models"][sprite]
            if direct:
                set_v(sh, loc_lo, lo_b, u_vec3, nrec)
                set_v(sh, loc_hi, hi_b, u_vec3, nrec)
                if sprite != last_sp:
                    set_s(sh, loc_sp, c1 if sprite else c0, u_int)
                    last_sp = sprite
                if glow:
                    set_t(sh, loc_t1, g["atlases"][1].texture)
                draw_mesh(m.meshes[0], m.materials[0], ident)
            else:
                rl.set_shader_value_v(sh, loc_lo, lo_b, rl.SHADER_UNIFORM_VEC3, nrec)
                rl.set_shader_value_v(sh, loc_hi, hi_b, rl.SHADER_UNIFORM_VEC3, nrec)
                if sprite != last_sp:
                    rl.set_shader_value(sh, loc_sp, c1 if sprite else c0, rl.SHADER_UNIFORM_INT)
                    last_sp = sprite
                if glow:
                    rl.set_shader_value_texture(sh, loc_t1, g["atlases"][1].texture)
                rl.draw_model(m, zero, 1.0, rl.WHITE)
        if manage_cull:
            rl.rl_disable_backface_culling()
        return True

    def _free(self, group):
        if 'upload' in group:
            group['upload'].cancel()
        if group.get("job") is not None:
            group["job"].cancel()
        for _, m in group.get("cur") or ():
            gl3d.free_model(m)
        for m in group["models"]:
            gl3d.free_model(m)
        for rt in group["atlases"]:
            rl.unload_render_texture(rt)

    def close(self):
        self._ex.shutdown(cancel_futures=True)
        for g in self.groups.values():
            self._free(g)
        self.groups.clear()
        rl.unload_render_texture(self.tile)
        rl.unload_shader(self.shader)
        rl.unload_shader(self.windows)
        rl.unload_shader(self.paint)
