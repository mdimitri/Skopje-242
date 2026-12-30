"""Far city ring: resident building surfaces, streamed streets and an instanced forest.
Compatibility views prepare facade captures before the main 3D pass.
"""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import math
import time

import numpy as np

import gl3d
import skyline
import treegen
import renderer_v2
from buildinglod import FAR_FN

HAZE = np.array((196, 210, 226), np.float32)
TILE = 3                                     # chunks per side of a last-band tile (360 m)
NEAR_BAND = 900.0                            # textured per-chunk blocks out to here, coarse merged tiles beyond

FADE = 120.0                                 # the last metres of the far ring dissolve, so a new chunk never appears at once

VS = """#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord; in vec4 vertexColor;
uniform mat4 mvp;
out vec3 wp; out vec2 uv; out vec4 col;
void main(){ wp = vertexPosition; uv = vertexTexCoord; col = vertexColor; gl_Position = mvp*vec4(vertexPosition,1.0); }"""
GROUND_VS = """#version 330
uniform vec4 fade; // ground pass: x selects helicopter ranges
in vec3 vertexPosition; in vec2 vertexTexCoord; in vec4 vertexColor;
uniform mat4 mvp;
uniform vec3 wetView;
out vec3 wp; out vec2 uv; out vec4 col;
void main(){
    wp=vertexPosition; uv=vertexTexCoord; col=vertexColor;
    // Keep relief unchanged throughout the detailed city and aircraft LOD ring.
    vec2 relief=mix(vec2(1800.,4200.),vec2(4700.,7300.),fade.x);
    float boost=.25*smoothstep(relief.x,relief.y,distance(wp.xz,wetView.xz));
    wp.y+=boost*(col.a<.9 ? 795. : wp.y);
    gl_Position=mvp*vec4(wp,1.);
}"""
FS = """#version 330
in vec3 wp; in vec2 uv; in vec4 col;
uniform sampler2D texture0;
uniform vec4 colDiffuse, fade, windowLight;
float forestHash(vec2 p){
    vec3 a=fract(p.xyx*vec3(.1031,.1030,.0973));
    a+=dot(a,a.yzx+33.33);
    return fract((a.x+a.y)*a.z);
}
float forestNoise(vec2 p){
    vec2 i=floor(p),f=fract(p);
    f=f*f*(3.-2.*f);
    return mix(mix(forestHash(i),forestHash(i+vec2(1,0)),f.x),
               mix(forestHash(i+vec2(0,1)),forestHash(i+vec2(1)),f.x),f.y)-.5;
}
out vec4 finalColor;
""" + renderer_v2.shader("shell.glsl") + FAR_FN + gl3d.HORIZON_FN + gl3d.tree_view_glsl() + """void main(){
  vec3 n = cross(dFdx(wp), dFdy(wp));
  float l = length(n);
  n = l > 1e-9 ? n / l : vec3(0,1,0);                  // a triangle seen edge-on has none
  if(dot(n, wetView - wp) < 0.0) n = -n;
  vec4 texel;
  if(col.a < .5 && fade.w >= 0. && uv.y >= 0.){
    vec3 sampleAt = treeSample(uv,vec2(textureSize(texture0,0)));
    texel = textureLod(texture0,sampleAt.xy,sampleAt.z);
  }
#ifdef SHELL_ATLAS
  else if(fade.w>=0. && col.a>.9){
    texel=shellTile(texture0,uv,col.a);
  }
#endif
  else texel = texture(texture0,uv);
  vec3 c = texel.rgb*colDiffuse.rgb*col.rgb;
  if(uv.y < -4096. && fract(-uv.y) > .8){                // cast bronze carries its normal as colour (ultrabld)
    c = col.a*mix(vec3(1.,.72,.45),vec3(.76,.86,.72),uv.x/.6);
    n = normalize(col.rgb*2.-1.);
  } else if(col.a < .5){
    if(texel.a < .42 || farFade(wp.xz,fade) || edgeOnTree(uv,n,wetView-wp)) discard;
    // A canopy faces the sky even when its sprite turns with the camera.
    finalColor = vec4(farLight(c,vec3(0,1,0),1.+.35*moonFill),1.);
    return;
  }
  if(fade.w < 0.0){                                     // the city's ground model: lit like gl3d.DETAIL_FS, no dissolve
    if(fade.w < -1.5) c=texel.rgb*colDiffuse.rgb;
    float rangeXZ = distance(wp.xz,wetView.xz);
    float edge = max(abs(wp.x),abs(wp.z));
    float opacity = 1.-smoothstep(10400.,15600.,edge);
    vec2 band=mix(vec2(900.,2900.),vec2(1800.,12000.),fade.x);
    float ridge = max(smoothstep(band.x,band.y,rangeXZ),
                      smoothstep(mix(.47,.41,fade.x),.50,max(abs(uv.x-.5),abs(uv.y-.5))));
    if(fade.w > -1.5){ ridge=0.; opacity=1.; }
    bool landmark = col.a < .9;
    if(landmark) {
        opacity *= smoothstep(450.,850.,rangeXZ);
        if(opacity<=0.) discard;
        ridge=1.;
    }
    // Sky is filled last at clear depth. Transparent fragments that
    // write terrain depth would blend with the dark clear colour.
    if(opacity<1.){
        float noise=fract(52.9829189*fract(dot(floor(gl_FragCoord.xy),vec2(.06711056,.00583715))));
        if(opacity<=noise) discard;
        opacity=1.;
    }
    vec3 hill = vec3(0.);
    if(ridge>0.){
        vec3 viewDir = normalize(wp-wetView);
        float viewDist = length(wp-wetView);
        vec3 normal = normalize(col.rgb*2.-1.);
        // Follow the live Sun across the day and the Moon at night, blended with subtle relief shading.
        vec3 liveKey = normalize(mix(vec3(-.35,.75,-.45), ridgeSun.xyz, smoothstep(-.08,.08,ridgeSun.y)));
        float light = clamp(dot(normal, liveKey), 0., 1.);
        light = mix(light, max(0., dot(normal, SUNL)), moonFill);
        vec3 forest = mix(vec3(.16,.24,.19), vec3(.34,.33,.31), smoothstep(1150.,2100.,wp.y));
        vec3 base = landmark ? col.rgb : forest*(.44+.74*light)+vec3(.012,.020,.034);
        if(!landmark){
            vec2 p=wp.xz+wp.y*vec2(.31,-.42);
            float trees=.045*forestNoise(p/85.)+.040*forestNoise(p/23.)+.030*forestNoise(p/7.);
            base+=trees;
            // Keep the valley's street grid visible from aircraft beyond building LOD.
            float city=(1.-smoothstep(.42,.50,max(abs(uv.x-.5),abs(uv.y-.5))))*
                       (1.-smoothstep(45.,200.,wp.y));
            base=mix(base,texel.rgb*.62+vec3(.015,.03,.045),city*.85);
        }
        // Match the panoramic mountain shader (selfie.py) identically across the outer seam
        // so the 3D terrain melts into the panoramic horizon seamlessly at every time of day.
        float seam = smoothstep(8200., 14800., max(edge, rangeXZ));
        hill = clamp((base-.5)*mix(1.,1.35,smoothstep(4800.,11000.,rangeXZ))+.5,0.,1.);
        hill = horizonTint(hill);
        vec3 seamNormal = normalize(mix(normal, -viewDir, seam));
        float seamDist = mix(viewDist, 23000., seam);
        // Preserve gentle forest clarity on the near slopes of Vodno in clear high sun, fading smoothly before the seam.
        float clear = 1.-clamp(hazeInfo.x+hazeInfo.y,0.,1.);
        float relief = .20*clear*smoothstep(.35,.8,ridgeSun.y)*(1.-smoothstep(5500.,11000.,rangeXZ))*(1.-seam);
        hill = mix(horizonAir(hill,viewDir,seamDist,seamNormal),hill,relief);
        if(ridge>=1.) { finalColor=vec4(hill,opacity); return; }
    }
    vec3 gCol = c;
    // Match overview river water to the darker near-chunk Vardar water so distant water never glows bright blue.
    float isWater = smoothstep(0.06, 0.16, c.b - max(c.r, c.g));
    if(isWater > 0.01){
        vec3 darkRiver = mix(vec3(0.14, 0.24, 0.30), vec3(0.04, 0.07, 0.12), hazeInfo.z);
        gCol = mix(gCol, darkRiver, isWater * (0.55 + 0.35 * hazeInfo.z));
    }
#ifdef SK242_V2
    vec3 ground = airAt(groundLight(gCol, n, n, 0.9), length(wp - wetView), wp);
    finalColor = vec4(mix(ground, hill, ridge), opacity);
#else
    vec3 ground = rainHaze(golden(shade(relight(gCol,n,n,0.9,0.0),0.0),n,0.0),length(wp-wetView));
    finalColor = vec4(mix(ground*(1.+.25*moonFill),hill,ridge),opacity);
#endif
    return;
  }
  if(farFade(wp.xz, fade)) discard;
  vec3 surface = farLight(c, n, 1.-.2*moonFill);
  vec2 span = fwidth(uv);
  if(windowLight.w > 0.02 && abs(n.y) < .6 && max(span.x,span.y) > 0.0){
#ifdef SHELL_ATLAS
    // The alpha mip contains the actual fraction of uncovered glazing.
    float panes=texel.a, average=texel.a;
#else
    span = max(span,vec2(.0001));
    vec2 d = abs(fract(uv)-vec2(.5,.52));
    vec2 pane = 1.0-smoothstep(vec2(.226,.25)-.5*span,vec2(.226,.25)+.5*span,d);
    float panes=pane.x*pane.y, average=.21;
#endif
    vec2 cell = floor(uv);
    float seed = fract(sin(dot(cell,vec2(127.1,311.7))+col.r*97.0)*43758.5453);
    float occupied = .68;
#ifdef SK242_V2
    occupied = hazeInfo.w;
    vec3 bulb = roomLight(seed,occupied,false);
#else
    vec3 bulb = vec3(.55,.41,.25)*step(1.-occupied,seed);
#endif
    float filtered = smoothstep(.3,1.,max(span.x,span.y));
    vec3 glow = mix(bulb*panes,vec3(.55,.41,.25)*occupied*average,filtered);
#ifdef SK242_V2
    glow *= transmission(wp);
#endif
    surface += glow*min(1.,windowLight.w*1.4)/max(windowLight.rgb,vec3(.06));
  }
  finalColor = vec4(surface, 1.0);
}"""



def shell_atlas(textures):
    """Half a tile of wrap padding per edge isolates mip levels through 1 texel."""
    import pyray as rl
    from buildinglod import NAMES
    atlas = np.zeros((2048,2048,4),np.uint8)
    for m in skyline.SHELL_MATS:
        img = rl.load_image_from_texture(textures.get(NAMES[m]) or textures["A"])
        try:
            rl.image_resize(img,256,256)
            rl.image_format(img,rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
            tile = np.frombuffer(rl.ffi.buffer(img.data,256*256*4),np.uint8).reshape(256,256,4)
            x,y = m%4*512,m//4*512
            # gl3d.build_textures uses cool glass, warm walls and neutral
            # frames. Infer coverage once, before filtering, including blinds.
            red,green,blue = tile[:,:,:3].astype(np.int16).transpose(2,0,1)
            glass = np.minimum(blue-red-12,green-red-5)
            tile[:,:,3] = 0 if m==2 else np.clip(glass*24,0,255)
            atlas[y:y+512,x:x+512] = np.pad(tile,((128,128),(128,128),(0,0)),mode="wrap")
        finally:
            rl.unload_image(img)
    image = rl.Image(rl.ffi.from_buffer(atlas),2048,2048,1,rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
    texture = rl.load_texture_from_image(image)
    rl.gen_texture_mipmaps(texture)
    rl.set_texture_filter(texture,rl.TEXTURE_FILTER_TRILINEAR)
    return texture


def load_shader(ground=False, extended=False, shells=False):
    """-> (shader, location of fade); ground: for the coarse city model under the far ring."""
    import pyray as rl
    source = FS.replace("#version 330","#version 330\n#define SHELL_ATLAS",1) if shells else FS
    sh = rl.load_shader_from_memory(GROUND_VS if extended else VS, source)
    gl3d._sun_register(sh)
    loc = rl.get_shader_location(sh, "fade")
    if ground:
        rl.set_shader_value(sh, loc, rl.ffi.new("float[4]", [0.0, 0.0, 0.0, -2.0 if extended else -1.0]), rl.SHADER_UNIFORM_VEC4)
    return sh, loc


class FarView:
    def __init__(self, world, tex=None, textures=None):
        self.w = world
        self.tex = None
        self.shells = False
        if textures and "A" in textures and any(ch.get("lod") for ch in world.chunks.values()):
            self.tex = shell_atlas(textures)
            self.shells = True
        elif tex is not None:
            try:
                import pyray as rl
                img = rl.load_image_from_texture(tex)
                t = rl.load_texture_from_image(img)
                rl.unload_image(img)
                rl.gen_texture_mipmaps(t)            # far away the windows average out instead of shimmering
                rl.set_texture_filter(t, rl.TEXTURE_FILTER_TRILINEAR)
                self.tex = t
            except Exception as e:  # noqa: BLE001 - untextured blocks rather than no far view
                print(f"[farview] texture copy failed: {e}")
        self.models = OrderedDict()              # chunk key -> (blocks, trees), each a Model or None
        self._partial = {}                       # models uploaded for unfinished chunks
        self._jobs = {}                          # chunk key -> future of _arrays
        self._ex = ThreadPoolExecutor(1, "far-prep")
        self._win_loc = -1
        self._win_buf = None
        self._fade_buf = None
        self.shader = None
        self.idx = None
        self.sph = {}
        self.captures = self.skyline = self._exteriors = None
        self.streets = self.terrain = self._land = None
        self._retain = set()
        self._ultra_tiles = set()
        self.roots = {}
        self.gpu = self.forest = self.instances = None
        if textures is not None and any(c.get("lod") for c in world.chunks.values()):
            from renderer_v2.skyline_meshes import SkylineMeshes
            self.skyline = SkylineMeshes(world, textures)
            for x,z in self.skyline.ultra:
                self._ultra_tiles.add(("T",x//TILE,z//TILE))

    def _compatibility(self):
        if self.skyline and not self.skyline.exteriors and self.captures is None:
            from buildinglod import Captures
            self.captures = Captures(self.w,self.skyline.textures)

    def advance(self):
        if self.streets:
            self.streets.advance()
        self.skyline.advance()

    def prepare(self, pos, fr, far, near=(), fade_width=FADE):
        """GPU captures must finish before entering the scene's 3D pass."""
        if self.skyline is None:
            return
        self._compatibility()
        now = time.perf_counter()
        if now < self.skyline.next_selection and (self.skyline.exteriors or now < self.captures.next_capture):
            self.advance()
            return
        self._plan(pos[0], pos[1], NEAR_BAND, far, fade_width)
        vis = np.flatnonzero(fr.spheres(self._sp)).tolist() if len(self._sp) else []
        self._vis_cache = (fr.p, fr.f, fr.th, fr.tv, fr.far, vis, self._items)
        if now >= self.skyline.next_selection:
            self.skyline.select((self._items[i] for i in vis), near, fr, far-fade_width)
            if self.streets:
                self.streets.select((self._items[i] for i in vis),near,fr)
            self.skyline.next_selection = now + .08
        self.advance()
        if self.skyline.exteriors or time.perf_counter() < self.captures.next_capture:
            return
        # What is on screen first, then the rest of the ring (off screen), last the chunks still shown as full meshes: all before they are needed.
        seen = set(vis)
        priorities = ([], [], [])
        for i,k in enumerate(self._items):
            if len(k) != 2 or k in self.skyline.selected:
                continue
            priorities[2 if k in near else 0 if i in seen else 1].append(k)
        self.captures.prepare(priorities[0]+priorities[1]+priorities[2])

    def close(self):
        self._ex.shutdown(cancel_futures=True)
        if self.streets:
            self.streets.close()
            import raylib as RL
            RL.rlUnloadTexture(self.terrain.id)
        if self.captures is not None:
            self.captures.close()
        if self.skyline is not None:
            self.skyline.close()
        for pair in self._partial.values():
            self._free(pair)
        self._partial.clear()
        for pair in self.models.values():
            self._free(pair)
        self.models.clear()
        if self.forest:
            self.forest.close()
            self.forest = None
        if self.gpu:
            self.gpu.close()
            self.gpu = None
        for model in self.roots.values():
            gl3d.free_model(model)
        self.roots.clear()
        if self.tex is not None:
            import pyray as rl
            rl.unload_texture(self.tex)

    def _index(self):
        w, S = self.w, self.w.chunk
        bi = {}
        for i, b in enumerate(getattr(w, "buildings", ())):
            x0, y0, x1, y1 = b["bb"]
            bi.setdefault((math.floor((x0 + x1) / 2 / S), math.floor((y0 + y1) / 2 / S)), []).append(i)
        ta = np.asarray(getattr(w, "trees", ()), np.float64).reshape(-1, 4)
        tk = getattr(w, "tree_keep", None)
        if tk is not None and len(tk) == len(ta):
            ta = ta[tk]
        ti = {}
        if len(ta):
            kx, ky = np.floor(ta[:, 0] / S).astype(np.int64), np.floor(ta[:, 1] / S).astype(np.int64)
            o = np.lexsort((ky, kx))
            ks = np.stack([kx[o], ky[o]], 1)
            cut = np.flatnonzero(np.any(ks[1:] != ks[:-1], 1)) + 1
            for a, b in zip(np.r_[0, cut], np.r_[cut, len(o)]):
                ti[(int(ks[a, 0]), int(ks[a, 1]))] = o[a:b]
        self.idx, self.ta = (bi, ti), ta

    @staticmethod
    def _free(pair):
        for m in pair:
            if m is not None:
                gl3d.free_model(m)

    def root_arrays(self, progress=None, on_points=None, on_counts=None):
        """Build footprint-level geometry once on a loading worker, cached across restarts."""
        import cityjobs
        import hashlib
        import threading
        import zlib
        import startcache
        from renderer_v2.forest import pack

        self._index()
        if getattr(self,"skyline",None) and getattr(self.w,"road_surface_tiles",None) and self.w.roads3d:
            from renderer_v2.streets import land
            self._land = self._ex.submit(land,self.w)
        if getattr(self,"skyline",None) and self.skyline.gpu and getattr(self.skyline,"projection",None):
            from renderer_v2 import exteriors
            self._exteriors = exteriors.build(self.w)
        cache_key = None
        if hasattr(self.w, "manifest_sig"):
            sig = self.w.manifest_sig()
            if sig:
                ultra_n = len(getattr(self.w, "ultra_roofs", ()))
                cache_key = (
                    hashlib.sha1(sig).hexdigest(),
                    startcache.code_key(FarView._mesh, FarView.root_arrays, FarView._buildings, skyline.mesh, skyline.shells, skyline.forest, pack, tuple(skyline.WALLS.flat), tuple(skyline.ROOFS.flat)),
                    TILE, self.shells, skyline.SHELL_MATS,
                    ultra_n,
                    zlib.crc32(np.ascontiguousarray(self.ta)),
                )
                cached = startcache.load_arrays("farview_roots", cache_key)
                if isinstance(cached, tuple) and len(cached) == 2:
                    arrays, self.instances = cached
                    if on_points and self.idx[0]:
                        S = self.w.chunk
                        on_points([((k[0] + 0.5) * S, (k[1] + 0.5) * S) for k in self.idx[0]])
                    if progress:
                        progress(1.0, "3Д хоризонт (кеширано)")
                    return arrays

        keys = list(self.idx[0])
        regions = {}
        for key in keys:
            regions.setdefault(("T", key[0] // TILE, key[1] // TILE), []).append(key)
        has_trees = bool(self.idx[1]) and hasattr(self.w, "th_v")
        total = len(self.ta) if has_trees else 0
        if on_counts:
            on_counts("skyline", 0, len(keys))
            if total:
                on_counts("trees", 0, total)

        def trees_done(done, n):
            if on_counts:
                on_counts("trees", done, n)

        found, shells = {}, {}
        size = self.w.chunk
        with cityjobs.workers(min(cityjobs.worker_limit(192), max(len(keys) // 128, total // 32768, 1))) as pool:
            with ThreadPoolExecutor(1) as thread:
                if has_trees:
                    forest = thread.submit(pack, self.w, self.ta, self.idx[1], TILE, pool, trees_done)
                def jobs():
                    for group in regions.values():
                        rows = []
                        for k in group:
                            ids = self.idx[0][k]
                            if getattr(self,"shells",False):
                                shells[k], ids = skyline.shells(self.w,k,ids)
                            rows.append((k,self._buildings(ids)))
                        yield rows,gl3d.SUN

                for batch in cityjobs.completed(pool, skyline.region, jobs()):
                    for k, fallback in batch:
                        source = shells.pop(k,None)
                        if source is not None and fallback is not None:
                            source = tuple(np.concatenate(pair) for pair in zip(source,fallback))
                        found[k] = source if source is not None else fallback
                    if on_points:
                        on_points([((x + .5) * size, (y + .5) * size) for (x, y), data in batch if found[x,y] is not None])
                    if on_counts:
                        on_counts("skyline", len(found), len(keys))
                    if progress:
                        progress(.55 * len(found) / len(keys), f"3Д хоризонт {len(found)}/{len(keys)}")
                if has_trees:
                    self.instances = forest.result()

        # Restore source order before merging and uploading, regardless of completion order.
        arrays = {k: found[k] for k in keys if found[k] is not None}
        for key, group in regions.items():
            parts = [arrays[k] for k in group if k in arrays]
            if parts:
                arrays[key] = tuple(np.concatenate(group) for group in zip(*parts))
        if progress:
            progress(1.0, "3Д хоризонт")
        if cache_key is not None:
            threading.Thread(
                target=startcache.save_arrays,
                args=("farview_roots", cache_key, (arrays, self.instances)),
                daemon=True,
            ).start()
        return arrays

    def _upload(self, arrays, trees=False):
        if arrays is None:
            return None
        m = gl3d.make_model(*arrays)
        if m is not None:
            m.materials[0].shader = self.shader
            if gl3d.SHADOW_TEX is not None:
                m.materials[0].maps[3].texture = gl3d.SHADOW_TEX
            if trees:
                gl3d.set_texture(m, gl3d.tree_pack()[1])
            elif self.tex is not None:
                gl3d.set_texture(m, self.tex)
        return m

    def _init_shader(self):
        import pyray as rl
        self.shader, self._fade_loc = load_shader(shells=self.shells)
        self._win_loc = rl.get_shader_location(self.shader, "windowLight")
        self._win_buf = rl.ffi.new("float[4]")
        self._fade_buf = rl.ffi.new("float[4]")

    def install_roots(self, arrays, tick):
        self._init_shader()
        if self._land:
            from renderer_v2 import streets
            while not self._land.done():
                tick()
                time.sleep(.005)
            self.terrain = streets.texture(self._land.result())
            self._land = None
            self.streets = streets.Streets(self.w)
        import os
        if arrays and os.getenv("SK242_INDIRECT") != "0":
            from renderer_v2.submission import City
            try:
                self.gpu = City(arrays)
            except RuntimeError as err:
                print("[city] CPU fallback", err)
            if self.gpu:
                model = self.gpu.model
                model.materials[0].shader = self.shader
                if self.tex is not None:
                    gl3d.set_texture(model, self.tex)
                if gl3d.SHADOW_TEX is not None:
                    model.materials[0].maps[3].texture = gl3d.SHADOW_TEX
                self.roots = dict.fromkeys(arrays)
                if self._exteriors and self._exteriors[1] and gl3d.building_detail():
                    from renderer_v2.exteriors import ExteriorDraw
                    self.skyline.exteriors = ExteriorDraw(self._exteriors,self.skyline.textures,tick)
                self._exteriors = None
                self._compatibility()
                if self.instances is not None:
                    from renderer_v2.forest import Forest
                    try:
                        self.forest = Forest(self.instances,FS,gl3d.tree_pack()[1])
                        print("[city] resident trees",len(self.instances[0]))
                    except RuntimeError as err:
                        print("[city] tree fallback",err)
                    self.instances = None
                print("[city] indirect ranges", len(arrays))
                tick()
                return
        self.instances = self._exteriors = None
        self._compatibility()
        for i, (key, data) in enumerate(arrays.items()):
            self.roots[key] = self._upload(data)
            if i%128 == 0:
                tick()

    def draw_roots(self, keys, material):
        if self.gpu:
            self.gpu.draw(tuple(keys), material)
            return
        import raylib as RL
        import pyray as rl
        ident = rl.matrix_identity()
        for key in keys:
            RL.DrawMesh(self.roots[key].meshes[0], material, ident)

    def shadow_keys(self, x, z, radius):
        size = TILE*self.w.chunk
        reach = radius+size
        for i in range(math.ceil((x-reach)/size-.5),math.floor((x+reach)/size-.5)+1):
            for j in range(math.ceil((z-reach)/size-.5),math.floor((z+reach)/size-.5)+1):
                key = ("T",i,j)
                if key in self.roots:
                    yield key

    def _arrays(self, key):
        """(blocks, trees) of one key as mesh arrays. Takes up to 600 ms for a big wood, so it runs on the far-prep thread."""
        return (None if self.roots else self._mesh(key, False)), self._mesh(key, True)

    def _load(self, order, budget_ms):
        """Uploads what the thread finished and hands it the next missing keys, most wanted first."""
        t0 = time.perf_counter()
        for key in [k for k, j in self._jobs.items() if j.done()]:
            pair = self._partial.setdefault(key, [])
            for arrays in self._jobs[key].result()[len(pair):]:
                pair.append(self._upload(arrays, trees=bool(pair)))
                if len(pair) < 2 and (time.perf_counter() - t0) * 1000 >= budget_ms:
                    return
            self.models[key] = tuple(self._partial.pop(key))
            del self._jobs[key]
            if (time.perf_counter() - t0) * 1000 > budget_ms:
                break
        for key in order:
            if len(self._jobs) >= 4:
                break
            if key not in self.models and key not in self._jobs:
                self._jobs[key] = self._ex.submit(self._arrays, key)
        if len(self.models) > max(256, len(self._items) + 64):
            keep = set(self._items) | self._retain
            for key in [k for k in self.models if k not in keep][:8]:
                self._free(self.models.pop(key))

    def _mesh(self, key, trees_only):
        """key: a chunk (cx, cy) -> textured blocks and trees; or a tile ("T", tx, ty) of TILE x TILE chunks -> one coarse
        merged mesh for the last band: only buildings that make the skyline (tall or big), plain walls, no trees, hazed."""
        w = self.w
        bi, ti = self.idx
        coarse = key[0] == "T"
        if coarse:
            ks = [(key[1] * TILE + i, key[2] * TILE + j) for i in range(TILE) for j in range(TILE)]
            ids = [i for k in ks for i in bi.get(k, ())]
        else:
            ids = bi.get(key, ())
        if trees_only:
            keys = ks if coarse else (key,)
            rows = [(x,z,r,kind,w.ground_y(x,z)) for k in keys if k in ti
                    for x,z,r,kind in self.ta[ti[k]].tolist()]
            if not rows:
                return None
            pos, uv, rgba = treegen.place(rows, 1)[1]
            rgba[:,3] = 0  # foliage flag for FS, independent of material tint
            return pos, uv, rgba
        return skyline.mesh(self._buildings(ids), gl3d.SUN)

    def _buildings(self, ids):
        rows = []
        for i in ids:
            b = self.w.buildings[i]
            x0, y0, x1, y1 = b["bb"]
            rows.append((b, self.w.ground_y((x0 + x1) / 2, (y0 + y1) / 2)))
        return rows

    def _plan(self, x, y, near, far, fade_width=FADE):
        """Items for the view from (x, y): per-chunk blocks where any part of the tile is nearer than NEAR_BAND, one coarse
        tile mesh where the whole tile is beyond it. Recomputed only when the viewer crosses a chunk."""
        S = self.w.chunk
        T = S * TILE
        ck = (math.floor(x / S), math.floor(y / S))
        if getattr(self, "_pk", None) == (ck, near, far, fade_width):
            return
        self._pk = (ck, near, far, fade_width)
        mesh_range = far - fade_width + S * 1.415
        # Cache by camera cell. Plan out to the cell's farthest corner so crossing
        # the cell cannot reveal an omitted strip before the next plan.
        far += S * 1.415
        lx, ly = int(self.w.hx // T) + 1, int(self.w.hy // T) + 1
        TX, TY = np.meshgrid(np.arange(max(math.floor((x - far) / T), -lx), min(math.floor((x + far) / T), lx) + 1),
                             np.arange(max(math.floor((y - far) / T), -ly), min(math.floor((y + far) / T), ly) + 1), indexing="ij")
        TX, TY = TX.ravel(), TY.ravel()
        gap = lambda X, Y, s_: np.hypot(np.maximum(np.maximum(X * s_ - x, 0), x - (X + 1) * s_), np.maximum(np.maximum(Y * s_ - y, 0), y - (Y + 1) * s_))
        tg = gap(TX, TY, T)
        items, sp = [], []
        # Outer tree batches already have exact GPU bounds. Keep them out of
        # CPU sorting and per-frame sphere tests when no capture needs them.
        gpu_only = self.forest and self.skyline and self.skyline.exteriors
        outer = []
        for tx, ty, g in zip(TX.tolist(), TY.tolist(), tg.tolist()):
            if g >= far:
                continue
            # A merged tile hides its individual buildings from the mesh selector.
            # Split only Ultra tiles within reach of the unfaded geometry band.
            k = ("T", tx, ty)
            if g >= near and (g >= mesh_range or k not in self._ultra_tiles):
                if gpu_only:
                    outer.append(k)
                    continue
                v = self.sph.get(k)
                if v is None:
                    cx, cz = tx * T + T / 2, ty * T + T / 2
                    v = self.sph[k] = (cx, self.w.ground_y(cx, cz) + 20, cz, T * 0.75 + 150)
                items.append(k)
                sp.append(v)
                continue
            for i in range(TILE):
                for j in range(TILE):
                    k = (tx * TILE + i, ty * TILE + j)
                    if math.hypot(max(k[0]*S-x, 0, x-(k[0]+1)*S), max(k[1]*S-y, 0, y-(k[1]+1)*S)) >= far:
                        continue
                    v = self.sph.get(k)
                    if v is None:
                        cx, cz = k[0] * S + S / 2, k[1] * S + S / 2
                        v = self.sph[k] = (cx, self.w.ground_y(cx, cz) + 15, cz, S * 0.75 + 30)
                        records = self.w.chunks.get(k, {}).get("lod", ()) if self.skyline else ()
                        if records:
                            lo = np.min([r[0] for r in records], axis=0)
                            hi = np.max([r[1] for r in records], axis=0)
                            lo = np.minimum(lo, (k[0]*S,v[1]-30,k[1]*S))
                            hi = np.maximum(hi, ((k[0]+1)*S,v[1]+30,(k[1]+1)*S))
                            c = (lo+hi)*0.5
                            v = self.sph[k] = (*c,float(np.linalg.norm(hi-lo)*0.5))
                    items.append(k)
                    sp.append(v)
        d2 = [(v[0] - x) ** 2 + (v[2] - y) ** 2 for v in sp]
        o = sorted(range(len(items)), key=d2.__getitem__)                 # nearest first: they get built first
        self._items = [items[i] for i in o] + outer
        self._gpu_plan = None
        self._sp = np.asarray([sp[i] for i in o], np.float64).reshape(-1, 4)

    def _resident(self, visible, skip):
        """One owner per tile while the next representation is still uploading."""
        self._retain.clear()
        missing, blocked = set(), set()
        for k in skip:
            blocked.add(("T", k[0]//TILE, k[1]//TILE))
        for k in visible:
            if not self.forest and len(k)==2 and k not in self.models:
                missing.add(("T", k[0]//TILE, k[1]//TILE))
        parents = (missing - blocked).intersection(self.models)
        result = []
        for k in visible:
            if len(k)==3:
                if (self.forest or k in self.models) and k not in blocked:
                    result.append(k)
                else:
                    for i in range(TILE):
                        for j in range(TILE):
                            child = (k[1]*TILE+i,k[2]*TILE+j)
                            if (self.forest or child in self.models or child in self.roots) and child not in skip:
                                self._retain.add(child)
                                result.append(child)
            elif ("T", k[0]//TILE, k[1]//TILE) not in parents:
                result.append(k)
        self._retain.update(parents)
        result.extend(sorted(parents))
        return result

    def draw(self, rl, pos, skip, fr, far, budget_ms=1.0, cam=None, dark=0.0, sprite_distance=1200.0, city_tint=(1.0, 1.0, 1.0), fade_width=FADE):
        """Draws the far blocks round pos = (x, y) out to `far` m, leaving out chunks in `skip` (streamed meshes) and what is
        outside the frustum; uploads new ones within the time budget. Returns the number of draw calls."""
        if self.idx is None:
            self._index()
        if self.shader is None:
            self._init_shader()
        self._win_buf[0], self._win_buf[1], self._win_buf[2], self._win_buf[3] = (*city_tint, dark)
        rl.set_shader_value(self.shader, self._win_loc, self._win_buf, rl.SHADER_UNIFORM_VEC4)
        fade = [pos[0], pos[1], far - fade_width, far]
        self._fade_buf[0], self._fade_buf[1], self._fade_buf[2], self._fade_buf[3] = fade
        rl.set_shader_value(self.shader, self._fade_loc, self._fade_buf, rl.SHADER_UNIFORM_VEC4)
        if self.captures is not None:
            self.captures.set_fade(fade)
        self._plan(pos[0], pos[1], NEAR_BAND, far, fade_width)
        if self.skyline:
            self.skyline.queue.clear()
        items = self._items
        if not items:
            return 0
        vc = getattr(self, "_vis_cache", None)
        if vc is not None and vc[:5] == (fr.p, fr.f, fr.th, fr.tv, fr.far) and vc[6] is items:      # the plan may have been rebuilt since: indices then point at other chunks
            vis = vc[5]
        else:
            vis = np.flatnonzero(fr.spheres(self._sp)).tolist()
        visible = [items[i] for i in vis if items[i] not in skip]
        if not self.forest:
            self._load(visible + items, budget_ms)
        n = self.streets.draw(visible) if self.streets else 0
        import raylib as RL
        ident = rl.matrix_identity()
        exterior = self.skyline.exteriors if self.skyline else None
        caps = None if exterior else self.captures
        cull_on = False
        fallback = []
        ranges = []
        # Captured prisms still use the CPU visibility list. Resident buffers
        # can test their exact bounds directly, including trees above the sphere.
        indirect = self.forest and self.gpu
        if indirect:
            # GPU culling uses the whole plan. Its ownership changes only at
            # a cell boundary or when a near mesh enters/leaves the view.
            if self._gpu_plan is None or self._gpu_plan[0] != skip:
                resident = self._resident([k for k in items if k not in skip], skip)
                self._gpu_plan = (set(skip), tuple(k for k in resident if k in self.forest.index),
                                  () if exterior else tuple(k for k in resident if k in self.roots))
                self._replacement_plan = None
            _, keys, ranges = self._gpu_plan
            # Every visible child has one owner on the resident path. Only
            # blocked parent tiles have children outside the visible plan.
            resident = [k for k in visible if len(k)==2]
            resident.extend(self._retain)
        else:
            resident = self._resident(visible,skip)
            if self.forest:
                keys = [k for k in resident if k in self.forest.index]
        replaced = set()
        for k in resident:
            if self.skyline and k in self.skyline.selected and k in self.skyline.ready:
                if cull_on:
                    RL.rlDisableBackfaceCulling()
                    cull_on = False
                self.skyline.queue.append(k)
                replaced.add(k)
                n += len(self.skyline.ready[k])
            elif caps is not None and len(k) == 2:
                if not cull_on:
                    RL.rlEnableBackfaceCulling()
                    cull_on = True
                if caps.draw(k, cam, dark, sprite_distance=sprite_distance, manage_cull=False, city_tint=city_tint, fr=fr):
                    replaced.add(k)
                    n += 1
            if indirect:
                continue
            blocks, trees = self.models.get(k, (None, None))
            if k in replaced:
                blocks = None
            elif self.roots and not exterior:
                blocks = self.roots.get(k)
                if self.gpu and k in self.roots:
                    ranges.append(k)
            for m in (blocks, trees):
                if m is not None:
                    fallback.append(m)
                    n += 1
        if cull_on:
            RL.rlDisableBackfaceCulling()
        if exterior:
            # The resident pages cover all distances independently of merged
            # tree tiles. Near and streamed detail win only after publication.
            exterior.omit = skip | replaced
            exterior.fade[0:4] = fade
            n += len(exterior.groups)
            ranges = ()
        elif indirect and replaced:
            if self._replacement_plan is None or self._replacement_plan[0] != replaced:
                self._replacement_plan = replaced, tuple(k for k in ranges if k not in replaced)
            ranges = self._replacement_plan[1]
        if ranges:
            self.gpu.draw(ranges, self.gpu.model.materials[0])
            n += 1
        if self.forest and keys:
            rl.set_shader_value(self.forest.shader,self.forest.fade,rl.ffi.new("float[4]",fade),rl.SHADER_UNIFORM_VEC4)
            self.forest.draw(keys,self.forest.model.materials[0])
            n += 1
        for m in fallback:
            RL.DrawMesh(m.meshes[0], m.materials[0], ident)
        return n
