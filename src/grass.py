"""Per-chunk static-VBO sprited 3D grass tufts (crossed cards, 8 varied tuft archetypes,
distance-adaptive expansion + stochastic thinning, GPU wind sway, sun shadow & aerial perspective).
Zero disk assets, 1-9 DrawMesh calls/frame."""
import math
import numpy as np
from PIL import Image, ImageDraw
import pyray as rl
import raylib as RL

import gl3d

_state = None  # (shader, atlas_tex, loc_cam, loc_right, loc_time, loc_fade, u_cam, u_right, u_time, u_fade)
_ident = None
_VARIANTS = 8

GRASS_VS = """#version 330
in vec3 vertexPosition;
in vec2 vertexTexCoord;
in vec4 vertexColor; // rgb = terrain-matched tuft tint, a = blade tip factor (0=root, 1=tip)
uniform mat4 mvp;
uniform vec3 camPos;
uniform vec3 camRight;
uniform float time;
uniform vec2 fadeRange; // x = fadeStart, y = fadeEnd
out vec2 fragTexCoord;
out vec4 fragColor;
out vec3 wp;
out float tipK;

float tuftHash(vec2 p){
  vec2 c = floor(p * 1.25);
  return fract(sin(dot(c, vec2(127.1, 311.7))) * 43758.5453);
}

void main(){
  vec3 p = vertexPosition;
  float d = length(p.xz - camPos.xz);
  // Stochastic distance thinning: ~60% of tufts thin out smoothly past 28 m while survivors expand
  float h = tuftHash(p.xz);
  float maxDist = mix(fadeRange.x * 0.70, fadeRange.y, h);
  if (d > maxDist) {
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    fragTexCoord = vec2(0.0);
    fragColor = vec4(0.0);
    wp = p;
    tipK = 0.0;
    return;
  }
  float tip = vertexColor.a;
  float fadeStart = maxDist * 0.70;
  float scale = 1.0 - smoothstep(fadeStart, maxDist, d);

  // Distance-adaptive expansion: surviving tufts widen & lift slightly at 18-72 m to cover distant meadows
  float farK = smoothstep(18.0, 62.0, d) * scale;
  float localU = fract(vertexTexCoord.x * 8.0) - 0.5;
  p += camRight * (localU * 0.82 * farK);
  p.y += (0.24 * farK - (1.0 - scale) * 0.65) * tip;

  // Multi-frequency GPU wind wave sway on blade tips only
  float phase = time * 2.3 + p.x * 0.19 + p.z * 0.15 + h * 1.4;
  float gust = sin(phase) * 0.10 + sin(phase * 2.4 + p.x * 0.48) * 0.04;
  p.x += gust * tip * scale;
  p.z += gust * 0.65 * tip * scale;

  fragTexCoord = vertexTexCoord;
  fragColor = vec4(vertexColor.rgb, scale);
  wp = p;
  tipK = tip;
  gl_Position = mvp * vec4(p, 1.0);
}
"""

GRASS_FS = """#version 330
in vec2 fragTexCoord;
in vec4 fragColor;
in vec3 wp;
in float tipK;
uniform sampler2D texture0;
uniform sampler2D texture3;
uniform mat4 lightVP;
uniform vec3 SUNL;
uniform vec3 SUNCOL;
uniform vec3 wetView;
uniform vec3 wetSkyH;
uniform vec4 hazeInfo;
uniform vec4 shd;
out vec4 finalColor;

float sunShadowGrass(vec3 p){
  if (shd.x <= 0.0) return 0.0;
  vec3 s = (lightVP * vec4(p + vec3(0.0, 0.25, 0.0), 1.0)).xyz * 0.5 + 0.5;
  float edge = smoothstep(0.0, 0.05, min(min(s.x, 1.0 - s.x), min(s.y, 1.0 - s.y)));
  if (edge <= 0.0) return 0.0;
  vec2 d = texture(texture3, s.xy).rg;
  float occ = (d.x + d.y / 255.0) < (s.z - shd.z) ? 1.0 : 0.0;
  return shd.x * edge * occ;
}

void main(){
  vec4 tex = texture(texture0, fragTexCoord);
  if (tex.a < 0.42 || fragColor.a <= 0.02) discard;

  vec3 c = tex.rgb * fragColor.rgb;
  float darkK = hazeInfo.z;
  float sk = clamp(shd.x / 0.92, 0.0, 1.0);
  // Root ambient occlusion + sunlit golden-olive tip translucency
  c *= mix(0.66, 1.12, tipK);
  vec3 V = normalize(wetView - wp);
  float backLit = pow(max(dot(-V, SUNL), 0.0), 2.5);
  c += vec3(0.22, 0.26, 0.10) * SUNCOL * tipK * (0.24 + 0.50 * backLit) * sk * (1.0 - 0.85 * darkK);
  // Adapt smoothly to night darkness
  c *= mix(vec3(1.0), vec3(0.32, 0.38, 0.52), darkK * 0.82);

  // Real-time sun shadow (single tap)
  float sh = sunShadowGrass(wp);
  c *= 1.0 - sh * vec3(0.46, 0.39, 0.25);

  // Matching 3D aerial perspective
  float dist = length(wp - wetView);
  float dAir = max(0.0, dist - 22.0);
  float fog = clamp((1.0 - exp(-dAir * 0.00185)) * (1.0 - 0.68 * darkK), 0.0, 0.72);
  c = mix(c, wetSkyH * mix(0.96, 0.65, darkK), fog);

  finalColor = vec4(c, 1.0);
}
"""


def _make_atlas():
    """Generate a 1024x128 RGBA procedural atlas of 8 varied Balkan grass & meadow tuft archetypes."""
    w_a, h_a = 128 * _VARIANTS, 128
    img = Image.new("RGBA", (w_a, h_a), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    rng = np.random.default_rng(77)

    # (root_rgb, mid_rgb, tip_rgb, n_blades, h_range, w_range, lean_range, flowers)
    archetypes = (
        ((96, 118, 72), (144, 170, 102), (196, 212, 134), 24, (58, 114), (4.4, 7.6), (-28, 28), None),   # 0: lush meadow
        ((104, 116, 74), (156, 172, 106), (212, 216, 140), 19, (76, 124), (3.8, 6.4), (-38, 38), None),  # 1: tall wild arched
        ((118, 112, 76), (170, 160, 104), (222, 204, 136), 22, (52, 108), (4.2, 7.2), (-32, 32), None),  # 2: sun-baked dry olive
        ((82, 112, 72), (126, 160, 98), (178, 202, 128), 26, (50, 102), (4.6, 8.2), (-24, 24), None),    # 3: deep shaded park clump
        ((92, 122, 76), (138, 172, 106), (186, 208, 136), 28, (36, 74), (5.5, 9.5), (-22, 22), None),    # 4: low broad clover/herb
        ((94, 116, 72), (144, 168, 102), (196, 210, 134), 22, (54, 110), (4.2, 7.0), (-30, 30), (242, 238, 190)),  # 5: meadow + white/cream buds
        ((108, 114, 72), (158, 162, 102), (210, 198, 132), 16, (64, 120), (3.2, 5.4), (-44, 44), None),  # 6: wispy wind-bent grass
        ((102, 114, 74), (152, 164, 104), (206, 204, 132), 23, (48, 108), (4.4, 7.4), (-30, 30), (236, 206, 112)),  # 7: mixed lush/dry + yellow buds
    )
    for v, (c_root, c_mid, c_tip, n_blades, h_rng, w_rng, l_rng, flower_col) in enumerate(archetypes):
        x_off = v * 128
        tip_pts = []
        for _ in range(n_blades):
            bx = x_off + float(rng.uniform(12, 116))
            lean = float(rng.uniform(*l_rng))
            h = float(rng.uniform(*h_rng))
            w_base = float(rng.uniform(*w_rng))
            segs = 6
            pts_l, pts_r = [], []
            for s in range(segs + 1):
                t = s / segs
                cx = bx + lean * (t * t)
                cy = (h_a - 1) - h * t
                hw = w_base * (1.0 - t * 0.90)
                pts_l.append((cx - hw, cy))
                pts_r.append((cx + hw, cy))
            tip_pts.append(((pts_l[-1][0] + pts_r[-1][0]) * 0.5, pts_l[-1][1]))
            for s in range(segs):
                t = (s + 0.5) / segs
                if t < 0.5:
                    u = t * 2.0
                    col = tuple(int(c_root[k] * (1.0 - u) + c_mid[k] * u) for k in range(3))
                else:
                    u = (t - 0.5) * 2.0
                    col = tuple(int(c_mid[k] * (1.0 - u) + c_tip[k] * u) for k in range(3))
                j = float(rng.uniform(0.84, 1.16))
                col = tuple(max(0, min(255, int(c * j))) for c in col) + (255,)
                dr.polygon([pts_l[s], pts_r[s], pts_r[s + 1], pts_l[s + 1]], fill=col)
        if flower_col is not None:
            for fx, fy in tip_pts[:4]:
                r_f = float(rng.uniform(2.2, 3.6))
                dr.ellipse([fx - r_f, fy - r_f, fx + r_f, fy + r_f], fill=flower_col + (255,))

    arr = np.ascontiguousarray(np.asarray(img, dtype=np.uint8))
    rimg = rl.Image(rl.ffi.from_buffer(arr), w_a, h_a, 1, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
    tex = rl.load_texture_from_image(rimg)
    rl.gen_texture_mipmaps(tex)
    rl.set_texture_filter(tex, rl.TEXTURE_FILTER_TRILINEAR)
    rl.set_texture_wrap(tex, rl.TEXTURE_WRAP_CLAMP)
    return tex


def _ensure():
    global _state, _ident
    if _state is False:
        return None
    if _state is None:
        _state = False
        try:
            sh = rl.load_shader_from_memory(GRASS_VS, GRASS_FS)
            if not sh.id or sh.id == rl.rl_get_shader_id_default():
                return None
            gl3d._sun_register(sh)
            tex = _make_atlas()
            loc_cam = rl.get_shader_location(sh, "camPos")
            loc_right = rl.get_shader_location(sh, "camRight")
            loc_time = rl.get_shader_location(sh, "time")
            loc_fade = rl.get_shader_location(sh, "fadeRange")
            _state = (
                sh, tex, loc_cam, loc_right, loc_time, loc_fade,
                rl.ffi.new("float[3]"), rl.ffi.new("float[3]"), rl.ffi.new("float *"), rl.ffi.new("float[2]"),
            )
            _ident = rl.matrix_identity()
        except Exception as exc:  # noqa: BLE001
            print(f"[grass] disabled: {exc}")
            return None
    return _state


def build_chunk(world, key, rt, detail=2):
    """Build ONE static crossed-card VBO for grass pixels in chunk `key` using its baked ground texture `rt`."""
    if detail <= 0 or rt is None:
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

    inner_px = max(1, (iw - 2 * m_px) * (ih - 2 * m_px))
    cov = total_grass_px / float(inner_px)
    max_tufts = 4800 if detail >= 2 else 2400
    n_target = max(24, int(round(max_tufts * cov)))
    # Oversample slightly before road/asphalt/building filtering so grass areas keep full density
    n_pick = min(int(n_target * 1.45), total_grass_px)

    seed = ((key[0] * 73856093) ^ (key[1] * 19349663)) & 0x7FFFFFFF
    rng = np.random.default_rng(seed)
    sel = rng.choice(total_grass_px, size=n_pick, replace=False) if n_pick < total_grass_px else np.arange(total_grass_px)
    px = gx[sel]
    py = gy[sel]

    ox, oy = key[0] * S - M, key[1] * S - M
    wx = ox + (px + rng.uniform(0.0, 1.0, n_pick)) * (side / iw)
    wy = oy + (py + rng.uniform(0.0, 1.0, n_pick)) * (side / ih)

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

    # 3. Exclude building footprints in this chunk (+0.8 m margin)
    ch = world.chunks.get(key)
    if ch and ch.get("b"):
        B = world.buildings
        keep_b = np.ones(len(wx), dtype=bool)
        for bi in ch["b"]:
            x0b, y0b, x1b, y1b = B[bi]["bb"]
            keep_b &= ~((wx >= x0b - 0.8) & (wx <= x1b + 0.8) & (wy >= y0b - 0.8) & (wy <= y1b + 0.8))
        if not keep_b.any():
            return None
        wx, wy, px, py = wx[keep_b], wy[keep_b], px[keep_b], py[keep_b]

    # Trim to target count after filtering
    if len(wx) > n_target:
        wx, wy, px, py = wx[:n_target], wy[:n_target], px[:n_target], py[:n_target]

    if world.hilly:
        wh = world.th_v(wx, wy).astype(np.float32)
        wh_x = world.th_v(wx + 0.75, wy).astype(np.float32)
        wh_y = world.th_v(wx, wy + 0.75).astype(np.float32)
        slope = np.hypot(wh_x - wh, wh_y - wh) / 0.75
        ok_s = slope <= 0.58
        if not ok_s.any():
            return None
        wx, wy, wh = wx[ok_s].astype(np.float32), wy[ok_s].astype(np.float32), wh[ok_s]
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
    patch_dry = 0.5 + 0.5 * np.sin(wx * 0.055 - wy * 0.048 + 2.4)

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

    yaw = rng.uniform(0.0, math.pi, n).astype(np.float32)
    # Wide natural size distribution: short trimmed lawn to wild tall clumps
    tw = (rng.uniform(0.72, 1.38, n) * (0.85 + 0.35 * patch_h)).astype(np.float32) * 0.5
    th = (rng.uniform(0.26, 0.70, n) * (0.75 + 0.50 * patch_h)).astype(np.float32)
    var = rng.integers(0, _VARIANTS, n).astype(np.float32)
    card_ang = rng.uniform(0.36 * math.pi, 0.64 * math.pi, n).astype(np.float32)  # non-orthogonal crossing for organic look

    pos = np.empty((n, 12, 3), dtype=np.float32)
    uv = np.empty((n, 12, 2), dtype=np.float32)
    col = np.empty((n, 12, 4), dtype=np.uint8)

    step_u = 1.0 / _VARIANTS
    u0 = var * step_u + 0.002
    u1 = (var + 1.0) * step_u - 0.002

    for card in range(2):
        a = yaw + (card_ang if card == 1 else 0.0)
        dx = np.cos(a) * tw
        dz = np.sin(a) * tw
        splay_k = rng.uniform(0.08, 0.24, n).astype(np.float32) * (1.0 if card == 0 else -1.0)
        splay_x = -np.sin(a) * (th * splay_k)
        splay_z = np.cos(a) * (th * splay_k)

        b0 = card * 6
        bl = np.stack([wx - dx, wh - 0.03, wy - dz], -1)
        br = np.stack([wx + dx, wh - 0.03, wy + dz], -1)
        tr = np.stack([wx + dx + splay_x, wh + th, wy + dz + splay_z], -1)
        tl = np.stack([wx - dx + splay_x, wh + th, wy - dz + splay_z], -1)

        pos[:, b0 + 0] = bl; pos[:, b0 + 1] = br; pos[:, b0 + 2] = tr
        pos[:, b0 + 3] = bl; pos[:, b0 + 4] = tr; pos[:, b0 + 5] = tl

        uv[:, b0 + 0, 0] = u0; uv[:, b0 + 0, 1] = 0.99
        uv[:, b0 + 1, 0] = u1; uv[:, b0 + 1, 1] = 0.99
        uv[:, b0 + 2, 0] = u1; uv[:, b0 + 2, 1] = 0.01
        uv[:, b0 + 3, 0] = u0; uv[:, b0 + 3, 1] = 0.99
        uv[:, b0 + 4, 0] = u1; uv[:, b0 + 4, 1] = 0.01
        uv[:, b0 + 5, 0] = u0; uv[:, b0 + 5, 1] = 0.01

        for vi, is_tip in ((0, 0), (1, 0), (2, 255), (3, 0), (4, 255), (5, 255)):
            col[:, b0 + vi, 0] = r8
            col[:, b0 + vi, 1] = g8
            col[:, b0 + vi, 2] = b8
            col[:, b0 + vi, 3] = is_tip

    m = gl3d.make_model(pos.reshape(-1, 3), uv.reshape(-1, 2), col.reshape(-1, 4))
    if m is not None:
        m.materials[0].shader = st[0]
        m.materials[0].maps[0].texture = st[1]
        if gl3d.SHADOW_TEX is not None:
            m.materials[0].maps[3].texture = gl3d.SHADOW_TEX
    return m


def draw(cam, streamer, world, t, detail=2, frustum=None):
    """Draw static grass VBOs for frustum-visible chunks within distance-adaptive range of the camera."""
    if detail <= 0:
        return
    st = _ensure()
    if st is None:
        return
    sh, _tex, loc_cam, loc_right, loc_time, loc_fade, u_cam, u_right, u_time, u_fade = st
    cx_w, cy_w = cam.position.x, cam.position.z
    if cam.position.y - world.ground_y(cx_w, cy_w) > 32.0:
        return
    # Compute horizontal camera-right unit vector for distance-adaptive tuft widening
    fx = cam.target.x - cx_w
    fz = cam.target.z - cy_w
    fl = math.hypot(fx, fz) or 1.0
    rx, rz = -fz / fl, fx / fl

    fade_end = 76.0 if detail >= 2 else 52.0
    fade_start = 40.0 if detail >= 2 else 28.0
    u_cam[0], u_cam[1], u_cam[2] = cx_w, cam.position.y, cy_w
    u_right[0], u_right[1], u_right[2] = rx, 0.0, rz
    u_time[0] = float(t % 10000.0)
    u_fade[0], u_fade[1] = fade_start, fade_end
    rl.set_shader_value(sh, loc_cam, u_cam, rl.SHADER_UNIFORM_VEC3)
    rl.set_shader_value(sh, loc_right, u_right, rl.SHADER_UNIFORM_VEC3)
    rl.set_shader_value(sh, loc_time, u_time, rl.SHADER_UNIFORM_FLOAT)
    rl.set_shader_value(sh, loc_fade, u_fade, rl.SHADER_UNIFORM_VEC2)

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
    for gx in range(x0, x1 + 1):
        for gy in range(y0, y1 + 1):
            k_ = (gx, gy)
            m = gmap.get(k_)
            if m is not None:
                if fr_sphere is not None:
                    sp = gsph.get(k_)
                    if sp is not None and not fr_sphere(*sp):
                        continue
                if gl3d.SHADOW_TEX is not None and m.materials[0].maps[3].texture.id != gl3d.SHADOW_TEX.id:
                    m.materials[0].maps[3].texture = gl3d.SHADOW_TEX
                draw_mesh(m.meshes[0], m.materials[0], ident)


def close():
    global _state
    if _state and _state is not False:
        rl.unload_shader(_state[0])
        rl.unload_texture(_state[1])
    _state = None
