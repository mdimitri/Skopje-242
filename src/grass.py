"""Per-chunk static-VBO sprited 3D grass tufts (camera-facing cards, 16 varied tuft archetypes,
distance-adaptive expansion + stochastic thinning, GPU wind sway, sun shadow & aerial perspective).
Flower beds share the tuft atlas, wind, distance culling and lighting."""
import math
import numpy as np
from scipy.spatial import cKDTree
import pyray as rl
import raylib as RL

import gl3d
import medians
import wind

_state = None  # (shader, atlas_tex, loc_cam, loc_right, loc_time, loc_fade, loc_ibase, u_cam, u_right, u_time, u_fade, u_ibase)
_ident = None
_scatter = None
_GRASS_CELLS = {}  # vaoId -> [(cx, cz, first_vert, vert_count), ...] for spatial near-field instancing

_GRASS_LIGHTING = gl3d.BUMP_FN.split("// Mirror streaks", 1)[0] + gl3d.renderer_v2.shader("shadows.glsl")

GRASS_VS = """#version 330
in vec3 vertexPosition;
in vec2 vertexTexCoord;
in vec4 vertexColor; // rgb = terrain-matched tint, a = atlas slot
uniform mat4 mvp;
uniform vec3 camPos;
uniform vec3 camRight; // y = 1 for the top-down gameplay camera
uniform float time;
uniform vec3 fadeRange; // start, end, relative focal length
uniform int instBase;
uniform vec4 lawn;
uniform vec4 grounds[9];
uniform vec4 growth[180];
out vec2 fragTexCoord;
out vec3 mulColor;
out vec3 addColor;
out float fragTip;
out float fragSun;
""" + wind.GLSL + """const vec2 SCATTER[12] = vec2[12](
  vec2(0.0, 0.0),
  vec2(-0.20906, 0.19147),
  vec2(0.03526, -0.39923),
  vec2(0.32477, 0.37126),
  vec2(-0.55670, -0.10557),
  vec2(0.53398, -0.34353),
  vec2(-0.22364, 0.65622),
  vec2(-0.25285, -0.70698),
  vec2(0.67761, 0.42725),
  vec2(-0.83420, 0.16575),
  vec2(0.61942, -0.65963),
  vec2(-0.08826, 0.93585)
);
""" + _GRASS_LIGHTING + """
void main(){
  vec3 p = vertexPosition;
  float slot = round(vertexColor.a * 255.0);
  bool flower = slot < 112.0;
  bool median = slot >= 128.0;
  if (median) slot -= 16.0;
  bool overhead = camRight.y > .5;
  // At altitude, tufts below the eye also shrink. Preserve the plan view.
  float d = overhead ? length(p.xz-camPos.xz) : length(p-camPos)/fadeRange.z;
  int iid = gl_InstanceID + instBase;
  bool extra = iid > 0;
  gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
  if ((overhead && !flower) || (extra && (flower || d > 19.0)) || d > fadeRange.y) return;

  float h = fract(dot(p.xz, vec2(.75487766, .56984029)));
  float end = flower ? fadeRange.y : mix(fadeRange.x * .7, fadeRange.y, h);
  if (median) end = mix(10.0, 40.0, h*h);
  float halfW = abs(vertexTexCoord.x), height = abs(vertexTexCoord.y);
  if (extra) {
    end = 8.0 + 11.0 * fract(h + float(iid) * .618);
    if (d >= end) return;
    vec2 shift = SCATTER[iid];
    float a = h * 6.283185;
    p.xz += mat2(cos(a), sin(a), -sin(a), cos(a)) * shift;
    // Short meadow blades surround the seed heads and weeds.
    float group = iid % 3 == 0 ? floor(slot / 4.) * 4. : 112.;
    slot = group + mod(slot + float(iid), 4.);
    h = fract(h*17.53 + float(iid)*.413);
    height *= .57 + .40 * h;
    halfW *= .78 + .20 * fract(7.3*h);
  }
  if (d >= end) return;
  if (lawn.z == 0. && !flower && !median) {
    for (int i=0; i<9; ++i) {
      vec4 box = grounds[i];
      if (box.z == 0.) break;
      vec2 rel = p.xz - box.xy;
      if (all(greaterThanEqual(rel,vec2(0))) && all(lessThan(rel,box.zw))) return;
    }
  }
  vec2 localXZ = p.xz - lawn.xy;
  if (!flower && !median && all(greaterThanEqual(localXZ, vec2(0))) && all(lessThan(localXZ, lawn.zw))) {
    ivec2 cell = ivec2(localXZ * 2.);
    int idx = cell.y * int(lawn.z * 2.) + cell.x;
    int pair = idx / 2;
    int ages = int(growth[pair/4][pair%4]);
    float age = float((ages >> ((idx%2)*8)) & 255) / 255.;
    height = mix(.065, height, age);
    halfW *= mix(.56, 1., age);
  }
  float scale = 1.0 - smoothstep(.7 * end, end, d);
  vec2 corner = sign(vertexTexCoord);
  float tip = .5 + .5 * corner.y;
  float tipK;
  if (overhead) {
    float a = h * 6.283185;
    p.xz += mat2(cos(a), sin(a), -sin(a), cos(a)) * corner * halfW * scale;
    p.y += .035;
    slot += 8.0;
    tipK = .8;
  } else {
    // Cylindrical billboards keep the roots fixed and the flowers upright.
    vec2 eye = camPos.xz - p.xz;
    vec2 right = dot(eye,eye) > .001 ? normalize(vec2(eye.y,-eye.x)) : camRight.xz;
    // As extra instances fade, flatten the remaining meadow into a wider low layer.
    float spread = flower || median || height < .20 || extra ? 0.0 : smoothstep(7.0, 26.0, d);
    p.xz += right * corner.x * (halfW + .32 * spread);
    float sink = flower ? .035 : .01 + height * (slot < 116.0 ? .16 : .06);
    p.y += mix(-sink, height * (1.0 - .41 * spread) * scale, tip);
    vec4 air = windAt(p.xz, time);
    float phase = time * 2.3 + p.x * .19 + p.z * .15 + h * 1.4;
    vec2 gust = air.xy * .16 + air.zw * (sin(phase) * .11 + sin(phase * 2.4 + p.x * .48) * .045);
    p.xz += gust * tip * scale * min(height * 1.7, flower ? .42 : 1.0);
    tipK = flower ? .55 + .44 * tip : mix(tip, .54, spread);
  }
  vec2 tile = vec2(mod(slot,16.0), floor(slot/16.0));
  if (h < .5) corner.x = -corner.x;
  fragTexCoord = (tile + .5 + corner * vec2(.47,-.47)) / vec2(16.0,8.0);
  // Evaluate light at the root in the vertex shader. Only cutout and colour remain per pixel.
  float dark = hazeInfo.z;
  float sun = clamp(shd.x / .92, 0.0, 1.0);
  float back = pow(max(dot(normalize(vertexPosition - wetView), SUNL), 0.0), 2.5);
  vec3 up=vec3(0,1,0);
  vec3 root=vertexPosition+vec3(0,.15,0);
  vec3 light=vec3(mix(sqrt(skyFill()),1.,sun*(1.-dark)));
  vec3 lamps=lampInfo.y>.0 ? lampLight(root,up) : vec3(0.);
  vec3 beams=spotInfo.x>.0 || fireLights[0].w>0. ? spotLight(root,up) : vec3(0.);
  light *= 1.0 - sunShadow(root,up) * vec3(.46,.39,.25);
  light *= 1.+.32*moonFill;
  float hk = hazeTune.y > 0.0 ? hazeTune.x : 1.0;
  float hg = hazeTune.y > 0.0 ? hazeTune.y : 1.0;
  float air = max(0.0, length(vertexPosition - wetView) - 22.0);
  float fog = clamp(pow(clamp(1.0 - exp(-air * .00185 * hk), 0.0, 1.0), hg) * (1.0 - .68*dark), 0.0, .72);
  mulColor = vertexColor.rgb * mix(.55, 1.11, tipK) * light * (1.0 - fog);
  vec3 glow = vec3(.22,.26,.10) * SUNCOL * tipK * (.24 + .50*back) * sun * (1.0 - .85*dark);
  addColor = mix(glow * light, wetSkyH * mix(.96,.65,dark), fog);
  mulColor += vertexColor.rgb*(lamps+beams)*(.45+.5*tipK)*(1.-fog);
  addColor += (.065*lamps+.16*beams)*(1.-fog);
  addColor += wetInfo.x*tipK*(.035*wetSkyH+.03*lamps);
  fragTip = tipK;
  fragSun = sun * (1.0 - dark) * (1.0 - fog);
  gl_Position = mvp * vec4(p, 1.0);
}
"""

GRASS_FS = """#version 330
""" + gl3d.PLANT_ATLAS + """in vec2 fragTexCoord;
in vec3 mulColor;
in vec3 addColor;
in float fragTip;
in float fragSun;
uniform sampler2D texture0;
uniform sampler2D texture1;
out vec4 finalColor;
void main(){
  vec3 sampleAt = plantSample(fragTexCoord,vec2(textureSize(texture0,0)),256.,0.,6.);
  vec4 tex = textureLod(texture0,sampleAt.xy,sampleAt.z);
  if (tex.a < .38) discard;
  vec4 pbr = textureLod(texture1,sampleAt.xy,sampleAt.z);
  float microAO = mix(0.72, 1.06, pbr.a);
  float trans = pbr.b;
  // Micro-normal sheen + subtle waxy tip specular on sunlit grass blades & flower petals
  float sheen = clamp((pbr.g - 0.45) * 1.4, 0.0, 1.0) * fragTip * fragSun * trans;
  vec3 c = tex.rgb * mulColor * microAO + addColor * (0.75 + 0.55 * trans) + vec3(0.08, 0.10, 0.06) * sheen;
  finalColor = vec4(c, 1.0);
}
"""


def _upload_atlas(arr):
    h_a, w_a = arr.shape[:2]
    rimg = rl.Image(rl.ffi.from_buffer(arr), w_a, h_a, 1, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
    tex = rl.load_texture_from_image(rimg)
    rl.gen_texture_mipmaps(tex)
    rl.set_texture_filter(tex, rl.TEXTURE_FILTER_TRILINEAR)
    rl.set_texture_wrap(tex, rl.TEXTURE_WRAP_CLAMP)
    return tex


def _make_atlas():
    return _upload_atlas(medians.atlas()), _upload_atlas(medians.pbr_atlas())


def _ensure():
    global _state, _ident, _scatter
    if _state is False:
        return None
    if _state is None:
        _state = False
        try:
            sh = rl.load_shader_from_memory(GRASS_VS, GRASS_FS)
            if not sh.id or sh.id == rl.rl_get_shader_id_default():
                return None
            gl3d._sun_register(sh)
            wind.bind(sh)
            tex, pbr_tex = _make_atlas()
            loc_t1 = rl.get_shader_location(sh, "texture1")
            if loc_t1 >= 0:
                rl.set_shader_value(sh, loc_t1, rl.ffi.new("int *", 1), rl.SHADER_UNIFORM_INT)
            loc_cam = rl.get_shader_location(sh, "camPos")
            loc_right = rl.get_shader_location(sh, "camRight")
            loc_time = rl.get_shader_location(sh, "time")
            loc_fade = rl.get_shader_location(sh, "fadeRange")
            loc_ibase = rl.get_shader_location(sh, "instBase")
            _state = (
                sh, tex, loc_cam, loc_right, loc_time, loc_fade, loc_ibase,
                rl.ffi.new("float[3]"), rl.ffi.new("float[3]"), rl.ffi.new("float *"), rl.ffi.new("float[3]"),
                rl.ffi.new("int *", 0), rl.ffi.new("int *", 1), pbr_tex,
            )
            _ident = rl.matrix_identity()
            _scatter = RL.ffi.new("Matrix[]", 12)
            _scatter[0] = _ident
            for i in range(1, len(_scatter)):
                radius = .94 * math.sqrt(i / (len(_scatter) - 1))
                _scatter[i] = rl.matrix_translate(radius * math.cos(2.4*i), 0, radius * math.sin(2.4*i))
        except Exception as exc:  # noqa: BLE001
            print(f"[grass] disabled: {exc}")
            return None
    return _state


def build_chunk(world, key, rt, detail=2):
    """Build one static billboard VBO for grass pixels in chunk `key` using its baked ground texture `rt`."""
    if rt is None or (detail <= 0 and not hasattr(world, "lawns")):
        return None
    st = _ensure()
    if st is None:
        return None

    img = rl.load_image_from_texture(rt.texture)
    if not img.data or img.width <= 0 or img.height <= 0:
        return None
    try:
        iw, ih = img.width, img.height
        raw = np.frombuffer(rl.ffi.buffer(img.data, iw * ih * 4), dtype=np.uint8).reshape(ih, iw, 4)
        rgb = raw[::-1, :, :3].copy()
    finally:
        rl.unload_image(img)

    arrays = grass_arrays(world, key, rgb, detail)
    return flower_model(arrays) if arrays is not None else None


def grass_arrays(world, key, rgb, detail):
    ih, iw = rgb.shape[:2]
    r = rgb[:, :, 0].astype(np.int16)
    g = rgb[:, :, 1].astype(np.int16)
    b = rgb[:, :, 2].astype(np.int16)
    mask = (g - np.maximum(r, b) >= 12) & (g >= 95)

    S, M = world.chunk, world.margin
    side = S + 2 * M
    m_px = int(round(M / side * iw))
    if m_px > 0:
        mask[:m_px, :] = False
        mask[-m_px:, :] = False
        mask[:, :m_px] = False
        mask[:, -m_px:] = False

    gy, gx = np.nonzero(mask)
    total_grass_px = len(gx)
    if total_grass_px < 16:
        return None

    if hasattr(world, 'lawns') and key not in world.lawns:
        import mowing
        world.lawns[key] = mowing.assign(key, mowing.sites(world, key, mask))

    if detail <= 0:
        return None
    inner_px = max(1, (iw - 2 * m_px) * (ih - 2 * m_px))
    cov = total_grass_px / float(inner_px)
    max_tufts = 7200 if detail >= 2 else 3600
    n_target = max(24, int(round(max_tufts * cov)))
    # Oversample slightly before road/asphalt/building filtering so grass areas keep full density
    n_pick = min(int(n_target * 1.45), total_grass_px)

    seed = ((key[0] * 73856093) ^ (key[1] * 19349663)) & 0x7FFFFFFF
    rng = np.random.default_rng(seed)
    ox, oy = key[0] * S - M, key[1] * S - M
    if cov < .20:
        # Sampling the green pixels directly is cheaper for narrow verges.
        sel = rng.choice(total_grass_px, size=n_pick, replace=False)
        px, py = gx[sel], gy[sel]
        wx = ox + (px + rng.random(n_pick)) * (side / iw)
        wy = oy + (py + rng.random(n_pick)) * (side / ih)
    else:
        # Give each patch a jittered root before filling in from the eligible mask.
        # Both sets still pass through all road, building and slope checks below.
        cells = round(math.sqrt(max_tufts))
        order = rng.permutation(cells * cells)
        x = M + (order % cells + rng.uniform(.12, .88, len(order))) * S / cells
        y = M + (order // cells + rng.uniform(.12, .88, len(order))) * S / cells
        ix, iy = (x * iw / side).astype(int), (y * ih / side).astype(int)
        valid = np.flatnonzero(mask[iy, ix])[:min(n_target, n_pick)]
        extra = n_pick - len(valid)
        sel = rng.choice(total_grass_px, size=extra, replace=False)
        px = np.concatenate((ix[valid], gx[sel]))
        py = np.concatenate((iy[valid], gy[sel]))
        wx = ox + np.concatenate((x[valid], (gx[sel] + rng.random(extra)) * (side / iw)))
        wy = oy + np.concatenate((y[valid], (gy[sel] + rng.random(extra)) * (side / ih)))

    # 1. Strict exclusion of ALL asphalt roads, bridges, and water via world.surf (+1.6 m safety margin)
    ok = np.ones(n_pick, dtype=bool)
    surf = getattr(world, "surf", None)
    if surf is not None:
        surf_arr = np.frombuffer(surf, dtype=np.uint8)
        ncx, ncy, cell, hx, hy = world.ncx, world.ncy, world.cell, world.hx, world.hy
        for dox, doy in ((0.0, 0.0), (1.6, 0.0), (-1.6, 0.0), (0.0, 1.6), (0.0, -1.6)):
            ix = np.floor((wx + dox + hx) / cell).astype(np.int64)
            iy = np.floor((wy + doy + hy) / cell).astype(np.int64)
            inb = (ix >= 0) & (ix < ncx) & (iy >= 0) & (iy < ncy)
            idx = np.where(inb, iy * ncx + ix, 0)
            ok &= (~inb) | (surf_arr[idx] == 0)
    if not ok.any():
        return None
    wx, wy, px, py = wx[ok], wy[ok], px[ok], py[ok]

    # 2. Vectorized exclusion of ALL 3D candidate road/asphalt/sidewalk tiles (0.5 m map, +1.4 m margin)
    rs_tiles = getattr(world, "road_surface_tiles", None)
    if rs_tiles:
        cache = getattr(world, "_road_surface_cache", None)
        if cache is None:
            cache = world._road_surface_cache = {}
        import zlib
        keep_r = np.ones(len(wx), dtype=bool)
        for dox, doy in ((0.0, 0.0), (1.4, 0.0), (-1.4, 0.0), (0.0, 1.4), (0.0, -1.4)):
            ix = np.floor((wx + dox) * 2.0).astype(np.int64)
            iy = np.floor((wy + doy) * 2.0).astype(np.int64)
            tx = ix // 600
            ty = iy // 600
            for tkey in set(zip(tx.tolist(), ty.tolist())):
                raw_t = rs_tiles.get(tkey)
                if raw_t is None:
                    continue
                tile = cache.get(tkey)
                if tile is None:
                    if len(cache) >= 512:
                        cache.pop(next(iter(cache)))
                    tile = cache[tkey] = zlib.decompress(raw_t)
                t_arr = np.frombuffer(tile, dtype=np.uint8).reshape(600, 600)
                sel_t = (tx == tkey[0]) & (ty == tkey[1]) & keep_r
                if sel_t.any():
                    lx = ix[sel_t] - tkey[0] * 600
                    ly = iy[sel_t] - tkey[1] * 600
                    keep_r[sel_t] &= (t_arr[ly, lx] == 0)
        if not keep_r.any():
            return None
        wx, wy, px, py = wx[keep_r], wy[keep_r], px[keep_r], py[keep_r]

    near_wall = np.zeros(len(wx), dtype=bool)
    # 3. Exclude building bounds in this chunk (+0.8 m margin).
    ch = world.chunks.get(key)
    if ch and ch.get("b"):
        B = world.buildings
        keep_b = np.ones(len(wx), dtype=bool)
        for bi in ch["b"]:
            x0b, y0b, x1b, y1b = B[bi]["bb"]
            near_wall |= (wx >= x0b - 8) & (wx <= x1b + 8) & (wy >= y0b - 8) & (wy <= y1b + 8)
            keep_b &= ~((wx >= x0b - 0.8) & (wx <= x1b + 0.8) & (wy >= y0b - 0.8) & (wy <= y1b + 0.8))
        if not keep_b.any():
            return None
        near_wall = near_wall[keep_b]
        wx, wy, px, py = wx[keep_b], wy[keep_b], px[keep_b], py[keep_b]

    # Trim to target count after filtering
    if len(wx) > n_target:
        wx, wy, px, py = wx[:n_target], wy[:n_target], px[:n_target], py[:n_target]

    near_wall = near_wall[:len(wx)]
    if world.hilly:
        wh = world.th_v(wx, wy).astype(np.float32)
        wh_x = world.th_v(wx + 0.75, wy).astype(np.float32)
        wh_y = world.th_v(wx, wy + 0.75).astype(np.float32)
        slope = np.hypot(wh_x - wh, wh_y - wh) / 0.75
        ok_s = slope <= 0.58
        if not ok_s.any():
            return None
        wx, wy, wh = wx[ok_s].astype(np.float32), wy[ok_s].astype(np.float32), wh[ok_s]
        near_wall = near_wall[ok_s]
        px, py = px[ok_s], py[ok_s]
    else:
        wx = wx.astype(np.float32)
        wy = wy.astype(np.float32)
        wh = np.zeros(len(wx), dtype=np.float32)

    n = len(wx)
    if n == 0:
        return None

    # Macro organic patchiness: smooth height & warmth variation across 15-40 m meadow patches
    patch_h = 0.5 + 0.5 * np.sin(wx * 0.085 + 1.3) * np.cos(wy * 0.092 - 0.7)
    drift = np.sin(wx * .74 + np.cos(wy * .55)) + np.cos(wy * .89 - wx * .24)
    patch_dry = 0.5 + 0.5 * np.sin(wx * 0.055 - wy * 0.048 + 2.4 + patch_h * 2.1 + drift * .28)

    pr = rgb[py, px, 0].astype(np.float32) / 255.0
    pg = rgb[py, px, 1].astype(np.float32) / 255.0
    pb = rgb[py, px, 2].astype(np.float32) / 255.0
    jit = rng.uniform(0.84, 1.18, n).astype(np.float32)
    # Blend lush olive patches with warmer sun-dried golden patches
    warm_r = 0.96 + 0.22 * patch_dry
    warm_g = 1.04 - 0.08 * patch_dry
    warm_b = 0.94 - 0.16 * patch_dry
    r8 = np.clip((pr * 1.00 + 0.04) * warm_r * jit * 255.0, 0, 255).astype(np.uint8)
    g8 = np.clip((pg * 0.98 + 0.03) * warm_g * jit * 255.0, 0, 255).astype(np.uint8)
    b8 = np.clip((pb * 0.86) * warm_b * jit * 255.0, 0, 255).astype(np.uint8)

    # Wide natural size distribution: short trimmed lawn to wild tall clumps
    tw = (rng.uniform(0.86, 1.42, n) * (0.85 + 0.35 * patch_h)).astype(np.float32) * 0.5
    th = (rng.uniform(0.32, 0.68, n) * (0.75 + 0.50 * patch_h)).astype(np.float32)
    # Mix meadow, seed stalks and broad leaves, with straw concentrated in drier patches.
    # Rosettes grow in colonies, seed heads above the sward. Reuse the flower drift.
    roll = rng.random(n)
    row = np.where(roll < .20 - .09 * drift, 3, np.where(roll > .72, 1, 0))
    row[rng.random(n) < .35 * patch_dry**3] = 2
    th *= np.where(row == 3, .55, np.where(row == 1, 1.08, 1.0))
    tw *= np.where(row == 3, .80, np.where(row == 1, .90, 1.0))
    var = row * 4 + rng.integers(0, 4, n)

    # Sample only approved grass positions. Prefer groups along garden walls and in enclosed lawns.
    chosen = np.flatnonzero(drift > np.where(near_wall, 1.05, 1.73))[:80 * detail]
    if len(chosen):
        # Keep a short cut around each flower group, blending back into the lawn.
        xz = np.column_stack((wx, wy))
        dist = cKDTree(xz[chosen]).query(xz, distance_upper_bound=1.2)[0]
        blend = np.clip((dist - .72) / .48, 0, 1)
        th = np.minimum(th, .17 + .09 * patch_h + .75 * blend)
        tw = np.minimum(tw, th * (.78 + .21 * patch_dry))

    tint = (np.column_stack((r8, g8, b8)).astype(np.uint16) + 230) // 2
    # Sort grass tufts into 30 m spatial sub-cells so high-detail instancing runs only on sub-cells within 19 m of the camera.
    gcell = np.floor(wx / 30.0).astype(np.int64) * 1000003 + np.floor(wy / 30.0).astype(np.int64)
    gord = np.argsort(gcell, kind="stable")
    arrays = medians.sprites(np.column_stack((wx[gord], wh[gord], wy[gord])), tw[gord], th[gord], 112 + var[gord], tint[gord])
    if len(chosen):
        roots = np.column_stack((wx[chosen], wh[chosen], wy[chosen]))
        blooms = medians.cards(rng, roots, rng.uniform(.56, .94, (len(roots), 1)))
        arrays = tuple(np.concatenate(pair) for pair in zip(blooms, arrays))
    return arrays


def flower_model(arrays):
    st = _ensure()
    if not st:
        return None
    m = gl3d.make_model(*arrays)
    if m is not None:
        # Flower vertices precede grass in both batches. Top view submits only this prefix.
        flower_n = int(np.count_nonzero(arrays[2][:, 3] < 112))
        m.materials[0].params[0] = flower_n
        m.materials[0].shader = st[0]
        m.materials[0].maps[0].texture = st[1]
        m.materials[0].maps[1].texture = st[13]
        gl3d.bind_lamp_maps(m.materials[0])
        if gl3d.SHADOW_TEX is not None:
            m.materials[0].maps[3].texture = gl3d.SHADOW_TEX
        # Record 30 m sub-cell vertex ranges for near-field extra instancing (tufts are 6 verts each)
        pos = arrays[0]
        if len(pos) > flower_n and (len(pos) - flower_n) % 6 == 0:
            roots = pos[flower_n::6]
            cx = np.floor(roots[:, 0] / 30.0).astype(np.int32)
            cz = np.floor(roots[:, 2] / 30.0).astype(np.int32)
            keys = cx.astype(np.int64) * 1000003 + cz.astype(np.int64)
            change = np.flatnonzero(np.concatenate(([True], keys[1:] != keys[:-1], [True])))
            cells = []
            for a, b in zip(change[:-1].tolist(), change[1:].tolist()):
                cells.append((float(cx[a]) * 30.0 + 15.0, float(cz[a]) * 30.0 + 15.0, flower_n + a * 6, (b - a) * 6))
            _GRASS_CELLS[m.meshes[0].vaoId] = cells
    return m


def _draw_extra_cells(m, cells, cx_w, cy_w, sh, loc_ibase, u_ibase0, u_ibase1, vp, scale):
    # Include the 15 m half-cell around the scaled 19 m instance radius.
    reach = 16. + 19.*scale
    near = [(first, count) for cell_x, cell_z, first, count in cells
            if abs(cell_x - cx_w) < reach and abs(cell_z - cy_w) < reach]
    if not near:
        return
    try:
        from renderer_v2.native import gl, U, I
        draw_inst = gl("glDrawArraysInstanced", None, U, I, I, I)
    except Exception:
        RL.DrawMeshInstanced(m.meshes[0], m.materials[0], _scatter, len(_scatter))
        return
    mat = m.materials[0]
    rl.rl_enable_shader(sh.id)
    rl.rl_set_uniform_matrix(sh.locs[rl.SHADER_LOC_MATRIX_MVP], vp)
    rl.rl_set_uniform(loc_ibase, u_ibase1, rl.SHADER_UNIFORM_INT, 1)
    for unit in (0, 1, 3, 5, 6, 10):
        tid = mat.maps[unit].texture.id
        if tid:
            rl.rl_active_texture_slot(unit)
            rl.rl_enable_texture(tid)
    rl.rl_enable_vertex_array(m.meshes[0].vaoId)
    for first, count in near:
        draw_inst(4, first, count, 11)
    rl.rl_disable_vertex_array()
    rl.rl_set_uniform(loc_ibase, u_ibase0, rl.SHADER_UNIFORM_INT, 1)
    for unit in (10, 6, 5, 3, 1, 0):
        rl.rl_active_texture_slot(unit)
        rl.rl_disable_texture()
    rl.rl_active_texture_slot(0)
    rl.rl_disable_shader()


def lawn_ages(age):
    """Pack eight half-metre samples per vec4 without raising the vertex uniform limit."""
    data = np.zeros(((age.size + 7) // 8, 8), np.float32)
    data.ravel()[:age.size] = np.rint(age.ravel() * 255)
    return data[:, ::2] + data[:, 1::2] * 256


def draw(cam, streamer, world, t, detail=2, frustum=None, overhead=False, shift=None):
    """Draw static grass VBOs for frustum-visible chunks within distance-adaptive range of the camera."""
    st = _ensure()
    if st is None:
        return
    sh, _tex, loc_cam, loc_right, loc_time, loc_fade, loc_ibase, u_cam, u_right, u_time, u_fade, u_ibase0, u_ibase1, _pbr = st
    cx_w, cy_w = cam.position.x, cam.position.z
    if overhead:
        cx_w, cy_w = cam.target.x, cam.target.z
    scale = 1. if overhead or frustum is None else min(1.7,max(.65,frustum.lod_fpx/935.))
    fade_end = 76.0 if detail >= 2 else 52.0
    if not overhead and cam.position.y - world.ground_y(cx_w, cy_w) > fade_end*scale+20.:
        return
    # Fallback orientation for a sprite immediately under the eye.
    fx = cam.target.x - cx_w
    fz = cam.target.z - cy_w
    fl = math.hypot(fx, fz) or 1.0
    rx, rz = -fz / fl, fx / fl

    fade_start = 40.0 if detail >= 2 else 28.0
    u_cam[0], u_cam[1], u_cam[2] = cx_w, cam.position.y, cy_w
    u_right[0], u_right[1], u_right[2] = rx, float(overhead), rz
    u_time[0] = float(t % 10000.0)
    u_fade[0], u_fade[1], u_fade[2] = fade_start, fade_end, scale
    fade_end *= scale
    rl.set_shader_value(sh, loc_cam, u_cam, rl.SHADER_UNIFORM_VEC3)
    rl.set_shader_value(sh, loc_right, u_right, rl.SHADER_UNIFORM_VEC3)
    rl.set_shader_value(sh, loc_time, u_time, rl.SHADER_UNIFORM_FLOAT)
    rl.set_shader_value(sh, loc_fade, u_fade, rl.SHADER_UNIFORM_VEC3)
    rl.set_shader_value(sh, loc_ibase, u_ibase0, rl.SHADER_UNIFORM_INT)

    boxes = np.zeros((9, 4), np.float32)
    loc = rl.get_shader_location(sh, "lawn")
    if shift and not overhead:
        for i, field in enumerate(shift.visible):
            boxes[i] = field.x, field.z, field.w, field.h
            rl.set_shader_value(sh, loc, rl.ffi.cast("void *", rl.ffi.from_buffer(boxes[i])), rl.SHADER_UNIFORM_VEC4)
            age = lawn_ages(shift.growth(field))
            rl.set_shader_value_v(sh, rl.get_shader_location(sh, "growth[0]"), rl.ffi.cast("void *", rl.ffi.from_buffer(age)),
                                  rl.SHADER_UNIFORM_VEC4, age.size//4)
            extra = shift.tufts(world, field)
            if extra:
                RL.DrawMesh(extra.meshes[0], extra.materials[0], _ident)
    rl.set_shader_value(sh, loc, rl.ffi.new("float[4]"), rl.SHADER_UNIFORM_VEC4)
    rl.set_shader_value_v(sh, rl.get_shader_location(sh, "grounds[0]"), rl.ffi.cast("void *", rl.ffi.from_buffer(boxes)),
                          rl.SHADER_UNIFORM_VEC4, 9)
    if detail <= 0:
        return
    S = world.chunk
    x0 = math.floor((cx_w - fade_end) / S)
    x1 = math.floor((cx_w + fade_end) / S)
    y0 = math.floor((cy_w - fade_end) / S)
    y1 = math.floor((cy_w + fade_end) / S)
    gmap = streamer.grass
    gsph = streamer.gsph
    fr_sphere = frustum.sphere if frustum is not None else None
    draw_mesh = RL.DrawMesh
    ident = _ident
    vp = None
    for gx in range(x0, x1 + 1):
        for gy in range(y0, y1 + 1):
            k_ = (gx, gy)
            chunk = streamer.meshes.get(k_)
            for m in (gmap.get(k_), chunk[0].get(24) if chunk else None):
                if m is None:
                    continue
                if fr_sphere is not None:
                    sp = gsph.get(k_)
                    if sp is not None and not fr_sphere(*sp):
                        continue
                if gl3d.SHADOW_TEX is not None and m.materials[0].maps[3].texture.id != gl3d.SHADOW_TEX.id:
                    m.materials[0].maps[3].texture = gl3d.SHADOW_TEX
                if overhead:
                    count = int(m.materials[0].params[0])
                    if count:
                        mesh = RL.ffi.new("Mesh *", m.meshes[0])
                        mesh.vertexCount, mesh.triangleCount = count, count // 3
                        draw_mesh(mesh[0], m.materials[0], ident)
                elif (detail >= 2 and m is gmap.get(k_) and
                        abs((gx + .5)*S - cx_w) < S*.5 + 22*scale and abs((gy + .5)*S - cy_w) < S*.5 + 22*scale):
                    draw_mesh(m.meshes[0], m.materials[0], ident)
                    cells = _GRASS_CELLS.get(m.meshes[0].vaoId)
                    if cells:
                        if vp is None:
                            vp = rl.matrix_multiply(rl.rl_get_matrix_modelview(), rl.rl_get_matrix_projection())
                        _draw_extra_cells(m, cells, cx_w, cy_w, sh, loc_ibase, u_ibase0, u_ibase1, vp, scale)
                else:
                    draw_mesh(m.meshes[0], m.materials[0], ident)


def close():
    global _state
    if _state and _state is not False:
        rl.unload_shader(_state[0])
        rl.unload_texture(_state[1])
        rl.unload_texture(_state[13])
    _state = None
    _GRASS_CELLS.clear()
