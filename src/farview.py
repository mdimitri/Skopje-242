"""Far city ring: real-building facade captures on prisms and depth-correct sprites.
Legacy worlds and pending captures use footprint blocks. Trees retain their cheap
pyramids. GPU captures are prepared before the main 3D pass, within a frame budget.
"""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import math
import time

import numpy as np

import gl3d
import renderer_v2
from buildinglod import FAR_FN

WALLS = np.array([(214, 204, 186), (226, 220, 206), (196, 186, 170), (232, 214, 190), (186, 184, 180), (210, 196, 172)], np.float32)
ROOFS = np.array([(150, 148, 146), (168, 92, 70), (128, 128, 130), (176, 170, 160)], np.float32)
TREE = np.array((70, 112, 58), np.float32)
HAZE = np.array((196, 210, 226), np.float32)
TILE = 3                                     # chunks per side of a last-band tile (360 m)
NEAR_BAND = 900.0                            # textured per-chunk blocks out to here, coarse merged tiles beyond

FADE = 120.0                                 # the last metres of the far ring dissolve, so a new chunk never appears at once

VS = """#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord; in vec4 vertexColor;
uniform mat4 mvp;
out vec3 wp; out vec2 uv; out vec4 col;
void main(){ wp = vertexPosition; uv = vertexTexCoord; col = vertexColor; gl_Position = mvp*vec4(vertexPosition,1.0); }"""
FS = """#version 330
in vec3 wp; in vec2 uv; in vec4 col;
uniform sampler2D texture0;
uniform vec4 colDiffuse, fade, windowLight;
out vec4 finalColor;
""" + FAR_FN + """void main(){
  vec3 n = cross(dFdx(wp), dFdy(wp));
  float l = length(n);
  n = l > 1e-9 ? n / l : vec3(0,1,0);                  // a triangle seen edge-on has none
  if(dot(n, wetView - wp) < 0.0) n = -n;
  vec3 c = (texture(texture0,uv)*colDiffuse*col).rgb;
  if(fade.w < 0.0){                                     // the city's ground model: lit like gl3d.DETAIL_FS, no dissolve
    float visibilityLoss = 0.0;
#ifdef SK242_V2
    visibilityLoss = sunShadow(wp,n);
#endif
    finalColor = vec4(rainHaze(golden(shade(relight(c,n,n,0.9,0.0),visibilityLoss),n,visibilityLoss),length(wp-wetView)),1.0);
    return;
  }
  if(farFade(wp.xz, fade)) discard;
  vec3 surface = farLight(c, n);
  vec2 span = fwidth(uv);
  if(windowLight.w > 0.02 && abs(n.y) < .6 && max(span.x,span.y) > 0.0){
    // Facade A has a 58 x 64 pane in each 128 px bay. Constant UVs mark roofs and foliage.
    span = max(span,vec2(.0001));
    vec2 d = abs(fract(uv)-vec2(.5,.52));
    vec2 pane = 1.0-smoothstep(vec2(.226,.25)-.5*span,vec2(.226,.25)+.5*span,d);
    vec2 cell = floor(uv);
    float seed = fract(sin(dot(cell,vec2(127.1,311.7))+col.r*97.0)*43758.5453);
    float occupied = .68;
#ifdef SK242_V2
    if(hazeInfo.w > 0.) occupied = hazeInfo.w;
    vec3 bulb = roomLight(seed,occupied,false);
#else
    vec3 bulb = vec3(.55,.41,.25)*step(1.-occupied,seed);
#endif
    float filtered = smoothstep(.3,1.,max(span.x,span.y));
    vec3 glow = mix(bulb*pane.x*pane.y,vec3(.55,.41,.25)*occupied*.21,filtered);
#ifdef SK242_V2
    glow *= transmission(wp);
#endif
    surface += glow*min(1.,windowLight.w*1.4)/max(windowLight.rgb,vec3(.06));
  }
  finalColor = vec4(surface, 1.0);
}"""



def load_shader(ground=False):
    """-> (shader, location of fade); ground: for the coarse city model under the far ring."""
    import pyray as rl
    sh = rl.load_shader_from_memory(VS, FS)
    gl3d._sun_register(sh)
    loc = rl.get_shader_location(sh, "fade")
    if ground:
        rl.set_shader_value(sh, loc, rl.ffi.new("float[4]", [0.0, 0.0, 0.0, -1.0]), rl.SHADER_UNIFORM_VEC4)
    return sh, loc


class FarView:
    def __init__(self, world, tex=None, textures=None):
        self.w = world
        self.tex = None                          # own mipmapped copy of facade texture A (windows), tinted by the vertex colours
        if tex is not None:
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
        self.shader = None
        self.idx = None
        self.sph = {}
        self.captures = None
        self._retain = set()
        self.roots = {}
        self.gpu = self.forest = self.instances = None
        if textures is not None and any(c.get("lod") for c in world.chunks.values()):
            from buildinglod import Captures
            self.captures = Captures(world, textures)

    def prepare(self, pos, fr, far, near=()):
        """GPU captures must finish before entering the scene's 3D pass."""
        if self.captures is None or time.perf_counter() < self.captures.next_capture:
            return
        self._plan(pos[0], pos[1], NEAR_BAND, far)
        vis = np.flatnonzero(fr.spheres(self._sp)).tolist() if len(self._sp) else []
        self._vis_cache = (fr.p, fr.f, vis, self._items)
        # What is on screen first, then the rest of the ring (off screen), last the chunks still shown as full meshes: all before they are needed.
        seen = set(vis)
        rank = [2 if k in near else 0 if i in seen else 1 for i, k in enumerate(self._items)]
        self.captures.prepare([self._items[i] for i in sorted(range(len(rank)), key=rank.__getitem__)])

    def close(self):
        self._ex.shutdown(cancel_futures=True)
        if self.captures is not None:
            self.captures.close()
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

    def _crowns(self, T):
        """Rounded far tree crowns (a 4-sided spike read as a box from above): (24 x trees, 3, 3) triangles, wound outwards.
        Built for the whole chunk at once: one face at a time took 30-100 ms per wooded chunk, inside a frame."""
        x, y, r = T[:, 0], T[:, 1], np.maximum(1.6, T[:, 2])
        g = np.array([self.w.ground_y(a, b) for a, b in T[:, :2].tolist()])
        h0, h1 = g + 1.2, g + 1.2 + 2.4 * r
        turn = (x * 7.3 + y * 3.1) % 6.2832
        j = np.arange(6) * math.pi / 3
        rings = []
        for f, k, o in ((0.28, 0.95, 0.0), (0.72, 0.78, 0.52)):
            a = turn[:, None] + j + o
            rings.append(np.stack([x[:, None] + (r * k)[:, None] * np.cos(a), np.repeat((h0 + (h1 - h0) * f)[:, None], 6, 1),
                                   y[:, None] + (r * k)[:, None] * np.sin(a)], 2))
        lo, hi = rings
        lo2, hi2 = np.roll(lo, -1, 1), np.roll(hi, -1, 1)
        bot, top = (np.repeat(np.stack([x, h, y], 1)[:, None], 6, 1) for h in (h0, h1))
        t = np.stack([np.stack(q, 2) for q in ((bot, lo, lo2), (lo, hi, lo2), (lo2, hi, hi2), (hi, top, hi2))], 2)      # tree, side, face, corner, xyz
        mid = np.stack([x, (h0 + h1) / 2, y], 1)[:, None, None]
        inward = (np.cross(t[..., 1, :] - t[..., 0, :], t[..., 2, :] - t[..., 0, :]) * (t.mean(3) - mid)).sum(-1) < 0
        t[inward] = t[inward][:, [0, 2, 1]]
        return t.reshape(-1, 3, 3).astype(np.float32)

    @staticmethod
    def _free(pair):
        for m in pair:
            if m is not None:
                gl3d.free_model(m)

    def root_arrays(self):
        """Build footprint-level geometry once on a loading worker, before any camera can see a hole."""
        self._index()
        arrays = {}
        tiles = {}
        for key in self.idx[0]:
            data = self._mesh(key, False)
            if data is not None:
                arrays[key] = data
                tiles.setdefault(("T",key[0]//TILE,key[1]//TILE), []).append(data)
        for key, parts in tiles.items():
            arrays[key] = tuple(np.concatenate(group) for group in zip(*parts))
        if self.idx[1] and hasattr(self.w,"th_v"):
            from renderer_v2.forest import pack
            self.instances = pack(self.w,self.ta,self.idx[1],TILE)
        return arrays

    def _upload(self, arrays):
        if arrays is None:
            return None
        m = gl3d.make_model(*arrays)
        if m is not None:
            m.materials[0].shader = self.shader
            if renderer_v2.ENABLED and gl3d.SHADOW_TEX is not None:
                m.materials[0].maps[3].texture = gl3d.SHADOW_TEX
            if self.tex is not None:
                gl3d.set_texture(m, self.tex)
        return m

    def install_roots(self, arrays, tick):
        self.shader, self._fade_loc = load_shader()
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
                if self.instances is not None:
                    from renderer_v2.forest import Forest
                    crown = self._crowns(np.array([[0.,0.,2.,0.]])).reshape(-1,3)
                    crown[:,1] -= self.w.ground_y(0.,0.)+1.2
                    try:
                        self.forest = Forest(self.instances,crown*.5,FS,self.tex)
                        print("[city] resident trees",len(self.instances[0]))
                    except RuntimeError as err:
                        print("[city] tree fallback",err)
                    self.instances = None
                print("[city] indirect ranges", len(arrays))
                tick()
                return
        self.instances = None
        for i, (key, data) in enumerate(arrays.items()):
            self.roots[key] = self._upload(data)
            if i%128 == 0:
                tick()

    def draw_roots(self, keys, material):
        if self.gpu:
            self.gpu.draw(keys, material)
            return
        import raylib as RL
        import pyray as rl
        ident = rl.matrix_identity()
        for key in keys:
            RL.DrawMesh(self.roots[key].meshes[0], material, ident)

    def shadow_keys(self, x, z, radius):
        size = TILE*self.w.chunk
        for key, m in self.roots.items():
            if len(key) == 3 and abs((key[1]+.5)*size-x) <= radius+size and abs((key[2]+.5)*size-z) <= radius+size:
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
                pair.append(self._upload(arrays))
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
        tris, cols, uvs = [], [], []
        PL = (0.08, 0.06)                                    # a plain patch of facade texture A (above the windows): roofs, trees
        coarse = key[0] == "T"
        if coarse:
            ks = [(key[1] * TILE + i, key[2] * TILE + j) for i in range(TILE) for j in range(TILE)]
            ids = [i for k in ks for i in bi.get(k, ())]
            if not renderer_v2.ENABLED:
                ids = [i for i in ids if w.buildings[i]["h"] >= 9.0 or (w.buildings[i]["bb"][2] - w.buildings[i]["bb"][0]) * (w.buildings[i]["bb"][3] - w.buildings[i]["bb"][1]) >= 600]
        else:
            ids = bi.get(key, ())
        for i in (() if trees_only else ids):
            b = w.buildings[i]
            ring = b["ring"]
            x0, y0, x1, y1 = b["bb"]
            g = w.ground_y((x0 + x1) / 2, (y0 + y1) / 2)
            top = g + b["h"]
            hsh = (int(x0 * 7.1) ^ int(y0 * 3.3)) & 1023
            wc, rc = WALLS[hsh % len(WALLS)], ROOFS[(hsh // 7) % len(ROOFS)]
            m = len(ring)
            for j in range(m):
                (ax, ay), (bx, by) = ring[j], ring[(j + 1) % m]
                p0, p1, p2, p3 = (ax, g - 0.5, ay), (bx, g - 0.5, by), (bx, top, by), (ax, top, ay)
                tris += [(p0, p1, p2), (p0, p2, p3)]
                cols += [wc, wc]
                if coarse and not renderer_v2.ENABLED:
                    uvs += [(PL, PL, PL), (PL, PL, PL)]
                    continue
                L = math.hypot(bx - ax, by - ay) / 3.0           # one window bay every 3 m, one storey every 3 m (as the near facades)
                v0, v1 = (b["h"] + 0.5) / 3.0, 0.0
                uvs += [((0, v0), (L, v0), (L, v1)), ((0, v0), (L, v1), (0, v1))]
            v, tr = b.get("v"), b.get("tri")
            if v is not None and tr is not None and len(tr):
                V = np.asarray(v, np.float32)[:, :2]
                for t in np.asarray(tr, np.int64).reshape(-1, 3):
                    tris.append(tuple((float(V[k, 0]), top, float(V[k, 1])) for k in t))
                    cols.append(rc)
                    uvs.append((PL, PL, PL))
        tk = ti.get(key) if trees_only and not coarse else None
        crowns = None
        if coarse and trees_only and renderer_v2.ENABLED:
            parts = [ti[k] for k in ks if k in ti]
            if parts:
                # A single eight-triangle canopy per tree in the outer tile.
                t = self.ta[np.concatenate(parts)]
                xyz = np.array([(a, w.ground_y(a,b)+1.2, b) for a,b in t[:,:2]])
                r = np.maximum(1.6, t[:,2])[:,None,None]
                points = np.array([[0,0,0],[1,1,0],[0,1,1],[-1,1,0],[0,1,-1],[0,2.4,0]])
                faces = [[0,1,2],[0,2,3],[0,3,4],[0,4,1],[5,2,1],[5,3,2],[5,4,3],[5,1,4]]
                crowns = (xyz[:,None]+r*points[np.ravel(faces)]).reshape(-1,3,3).astype(np.float32)
        if tk is not None:
            T = self.ta[tk]
            crowns = np.concatenate([self._crowns(T[i:i + 200]) for i in range(0, len(T), 200)])      # in slices: one big numpy step would hold up the frame
        if not tris and crowns is None:
            return None
        t = np.asarray(tris, np.float32).reshape(-1, 3, 3)
        cols, uvs = np.asarray(cols, np.float32).reshape(-1, 3), np.asarray(uvs, np.float32).reshape(-1, 3, 2)
        if crowns is not None:
            t = np.concatenate([t, crowns])
            cols = np.concatenate([cols, np.broadcast_to(TREE, (len(crowns), 3))])
            uvs = np.concatenate([uvs, np.broadcast_to(np.float32(PL), (len(crowns), 3, 2))])
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
        n *= np.where(n[:, 1:2] < -0.2, -1.0, 1.0)            # roofs / tree faces lit from above whichever way they wind
        c = cols * np.clip(0.62 + 0.45 * np.abs(n @ gl3d.SUN), 0, 1.15)[:, None]
        if coarse and not renderer_v2.ENABLED:
            c = c * 0.7 + HAZE * 0.3                          # aerial perspective: the far skyline fades towards the sky

        rgba = np.full((len(t) * 3, 4), 255, np.uint8)
        rgba[:, :3] = np.clip(np.repeat(c, 3, 0), 0, 255)
        return t.reshape(-1, 3), uvs.reshape(-1, 2), rgba

    def _plan(self, x, y, near, far):
        """Items for the view from (x, y): per-chunk blocks where any part of the tile is nearer than NEAR_BAND, one coarse
        tile mesh where the whole tile is beyond it. Recomputed only when the viewer crosses a chunk."""
        S = self.w.chunk
        T = S * TILE
        ck = (math.floor(x / S), math.floor(y / S))
        if getattr(self, "_pk", None) == (ck, near, far):
            return
        self._pk = (ck, near, far)
        if renderer_v2.ENABLED:
            # Cache by camera cell. Plan out to the cell's farthest corner so crossing
            # the cell cannot reveal an omitted strip before the next plan.
            far += S*1.415
        lx, ly = int(self.w.hx // T) + 1, int(self.w.hy // T) + 1
        TX, TY = np.meshgrid(np.arange(max(math.floor((x - far) / T), -lx), min(math.floor((x + far) / T), lx) + 1),
                             np.arange(max(math.floor((y - far) / T), -ly), min(math.floor((y + far) / T), ly) + 1), indexing="ij")
        TX, TY = TX.ravel(), TY.ravel()
        gap = lambda X, Y, s_: np.hypot(np.maximum(np.maximum(X * s_ - x, 0), x - (X + 1) * s_), np.maximum(np.maximum(Y * s_ - y, 0), y - (Y + 1) * s_))
        tg = gap(TX, TY, T)
        items, sp = [], []
        for tx, ty, g in zip(TX.tolist(), TY.tolist(), tg.tolist()):
            if g >= far:
                continue
            if g >= near and (self.captures is None or renderer_v2.ENABLED):
                k = ("T", tx, ty)
                v = self.sph.get(k)
                if v is None:
                    cx, cz = tx * T + T / 2, ty * T + T / 2
                    v = self.sph[k] = (cx, self.w.ground_y(cx, cz) + 20, cz, T * 0.75 + (150 if renderer_v2.ENABLED else 40))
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
                        records = self.w.chunks.get(k, {}).get("lod", ()) if self.captures else ()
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
        self._items = [items[i] for i in o]
        self._sp = np.asarray([sp[i] for i in o], np.float64).reshape(-1, 4)

    def _resident(self, visible, skip):
        """One owner per tile while the next representation is still uploading."""
        self._retain.clear()
        if not renderer_v2.ENABLED:
            return visible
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

    def draw(self, rl, pos, skip, fr, far, budget_ms=1.0, cam=None, dark=0.0, sprite_distance=1200.0, city_tint=(1.0, 1.0, 1.0)):
        """Draws the far blocks round pos = (x, y) out to `far` m, leaving out chunks in `skip` (streamed meshes) and what is
        outside the frustum; uploads new ones within the time budget. Returns the number of draw calls."""
        if self.idx is None:
            self._index()
        if self.shader is None:
            self.shader, self._fade_loc = load_shader()
        rl.set_shader_value(self.shader, rl.get_shader_location(self.shader, "windowLight"),
                            rl.ffi.new("float[4]", [*city_tint, dark]), rl.SHADER_UNIFORM_VEC4)
        fade = [pos[0], pos[1], far - FADE, far]
        rl.set_shader_value(self.shader, self._fade_loc, rl.ffi.new("float[4]", fade), rl.SHADER_UNIFORM_VEC4)
        if self.captures is not None:
            self.captures.set_fade(fade)
        self._plan(pos[0], pos[1], NEAR_BAND, far)
        items = self._items
        if not items:
            return 0
        vc = getattr(self, "_vis_cache", None)
        if vc is not None and vc[0] == fr.p and vc[1] == fr.f and vc[3] is items:      # the plan may have been rebuilt since: indices then point at other chunks
            vis = vc[2]
        else:
            vis = np.flatnonzero(fr.spheres(self._sp)).tolist()
        visible = [items[i] for i in vis if items[i] not in skip]
        if not self.forest:
            self._load(visible + items, budget_ms)
        n = 0
        import raylib as RL
        ident = rl.matrix_identity()
        caps = self.captures
        cull_on = False
        fallback = []
        ranges = []
        # Captured prisms still use the CPU visibility list. Resident buffers
        # can test their exact bounds directly, including trees above the sphere.
        captures = None
        if self.forest and self.gpu:
            captures = set(visible)
            resident = self._resident([k for k in items if k not in skip], skip)
        else:
            resident = self._resident(visible,skip)
        if self.forest:
            keys = [k for k in resident if k in self.forest.index]
            if keys:
                rl.set_shader_value(self.forest.shader,self.forest.fade,rl.ffi.new("float[4]",fade),rl.SHADER_UNIFORM_VEC4)
                self.forest.draw(keys,self.forest.model.materials[0])
                n += 1
        for k in resident:
            blocks, trees = self.models.get(k, (None, None))
            submit = self.gpu and k in self.roots
            if self.roots:
                blocks = self.roots.get(k)
            if caps is not None and len(k) == 2 and (captures is None or k in captures or k in self._retain):
                if not cull_on:
                    RL.rlEnableBackfaceCulling()
                    cull_on = True
                if caps.draw(k, cam, dark, sprite_distance=sprite_distance, manage_cull=False, city_tint=city_tint, fr=fr):
                    blocks = None
                    submit = False
                    n += 1
            if submit:
                ranges.append(k)
            for m in (blocks, trees):
                if m is not None:
                    fallback.append(m)
                    n += 1
        if cull_on:
            RL.rlDisableBackfaceCulling()
        if ranges:
            self.gpu.draw(ranges, self.gpu.model.materials[0])
            n += 1
        for m in fallback:
            RL.DrawMesh(m.meshes[0], m.materials[0], ident)
        return n
