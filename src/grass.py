"""Per-chunk static-VBO sprited 3D grass tufts (crossed cards, GPU wind sway, distance shrink,
sun shadow, time-of-day tinting & aerial perspective). Zero disk assets, 1-4 DrawMesh calls/frame."""
import math
import numpy as np
from PIL import Image, ImageDraw
import pyray as rl
import raylib as RL

import gl3d

_state = None  # (shader, atlas_tex, loc_cam, loc_time, loc_fade)
_ident = None

GRASS_VS = """#version 330
in vec3 vertexPosition;
in vec2 vertexTexCoord;
in vec4 vertexColor; // rgb = terrain-matched tuft tint, a = blade tip factor (0=root, 1=tip)
uniform mat4 mvp;
uniform vec3 camPos;
uniform float time;
uniform vec2 fadeRange;
out vec2 fragTexCoord;
out vec4 fragColor;
out vec3 wp;
out float tipK;

void main(){
  vec3 p = vertexPosition;
  float d = length(p.xz - camPos.xz);
  if (d > fadeRange.y) {
    // Hardware-clip out-of-range tufts before rasterization (zero fragment cost)
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    fragTexCoord = vec2(0.0);
    fragColor = vec4(0.0);
    wp = p;
    tipK = 0.0;
    return;
  }
  float tip = vertexColor.a;
  float scale = 1.0 - smoothstep(fadeRange.x, fadeRange.y, d);
  // Smoothly sink distant tufts into the terrain so pop-in is invisible
  p.y -= (1.0 - scale) * 0.62 * tip;
  float phase = time * 2.4 + p.x * 0.22 + p.z * 0.17;
  float gust = sin(phase) * 0.09 + sin(phase * 2.3 + p.x * 0.5) * 0.035;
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
  if (fragColor.a <= 0.02) discard;
  vec4 tex = texture(texture0, fragTexCoord);
  if (tex.a < 0.40) discard;

  vec3 c = tex.rgb * fragColor.rgb;
  float darkK = hazeInfo.z;
  float sk = clamp(shd.x / 0.92, 0.0, 1.0);
  // Root ambient occlusion + sunlit golden-olive tip translucency
  c *= mix(0.64, 1.10, tipK);
  vec3 V = normalize(wetView - wp);
  float backLit = pow(max(dot(-V, SUNL), 0.0), 2.5);
  c += vec3(0.22, 0.26, 0.10) * SUNCOL * tipK * (0.24 + 0.50 * backLit) * sk * (1.0 - 0.85 * darkK);
  // Adapt to night darkness smoothly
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
    """Generate a 512x128 RGBA procedural atlas of 4 multi-blade grass bunch sprites."""
    w_a, h_a = 512, 128
    img = Image.new("RGBA", (w_a, h_a), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    rng = np.random.default_rng(42)

    palettes = (
        ((96, 114, 72), (144, 166, 102), (196, 208, 134)),   # lush meadow
        ((106, 118, 76), (156, 170, 108), (210, 212, 140)),  # sunlit olive
        ((112, 110, 78), (164, 158, 106), (216, 202, 140)),  # dry warm grass
        ((88, 112, 74), (134, 162, 102), (186, 204, 132)),   # deep park tuft
    )
    for v in range(4):
        x_off = v * 128
        c_root, c_mid, c_tip = palettes[v]
        for _ in range(24):
            bx = x_off + float(rng.uniform(12, 116))
            lean = float(rng.uniform(-30, 30))
            h = float(rng.uniform(58, 118))
            w_base = float(rng.uniform(4.4, 7.8))
            segs = 6
            pts_l, pts_r = [], []
            for s in range(segs + 1):
                t = s / segs
                cx = bx + lean * (t * t)
                cy = (h_a - 1) - h * t
                hw = w_base * (1.0 - t * 0.92)
                pts_l.append((cx - hw, cy))
                pts_r.append((cx + hw, cy))
            for s in range(segs):
                t = (s + 0.5) / segs
                if t < 0.5:
                    u = t * 2.0
                    col = tuple(int(c_root[k] * (1.0 - u) + c_mid[k] * u) for k in range(3))
                else:
                    u = (t - 0.5) * 2.0
                    col = tuple(int(c_mid[k] * (1.0 - u) + c_tip[k] * u) for k in range(3))
                j = float(rng.uniform(0.88, 1.12))
                col = tuple(max(0, min(255, int(c * j))) for c in col) + (255,)
                dr.polygon([pts_l[s], pts_r[s], pts_r[s + 1], pts_l[s + 1]], fill=col)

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
            loc_time = rl.get_shader_location(sh, "time")
            loc_fade = rl.get_shader_location(sh, "fadeRange")
            _state = (sh, tex, loc_cam, loc_time, loc_fade, rl.ffi.new("float[3]"), rl.ffi.new("float *"), rl.ffi.new("float[2]"))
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

    # Read back the already-baked 4 px/m chunk texture once to mask exact grass areas (skips roads/water/buildings/dirt)
    img = rl.load_image_from_texture(rt.texture)
    if not img.data or img.width <= 0 or img.height <= 0:
        return None
    try:
        iw, ih = img.width, img.height
        raw = np.frombuffer(rl.ffi.buffer(img.data, iw * ih * 4), dtype=np.uint8).reshape(ih, iw, 4)
        # RenderTexture2D is stored upside down in OpenGL; flip vertically to match world +y south
        rgb = raw[::-1, :, :3].copy()
    finally:
        rl.unload_image(img)

    # Identify green grass pixels (parks, lawns, embankments, road medians)
    r = rgb[:, :, 0].astype(np.int16)
    g = rgb[:, :, 1].astype(np.int16)
    b = rgb[:, :, 2].astype(np.int16)
    mask = (g - np.maximum(r, b) >= 12) & (g >= 95)

    # Restrict strictly to the inner chunk box (exclude margin overlap with neighbour chunks)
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

    # Scale tuft count smoothly with chunk grass coverage & detail setting
    inner_px = max(1, (iw - 2 * m_px) * (ih - 2 * m_px))
    cov = total_grass_px / float(inner_px)
    max_tufts = 12000 if detail >= 2 else 6000
    n_target = max(24, int(round(max_tufts * cov)))
    n_pick = min(n_target, total_grass_px)

    seed = ((key[0] * 73856093) ^ (key[1] * 19349663)) & 0x7FFFFFFF
    rng = np.random.default_rng(seed)
    sel = rng.choice(total_grass_px, size=n_pick, replace=False) if n_pick < total_grass_px else np.arange(total_grass_px)
    px = gx[sel]
    py = gy[sel]

    ox, oy = key[0] * S - M, key[1] * S - M
    # Add sub-pixel jitter so tufts never align on the 0.25 m pixel grid
    wx = ox + (px + rng.uniform(0.0, 1.0, n_pick)) * (side / iw)
    wy = oy + (py + rng.uniform(0.0, 1.0, n_pick)) * (side / ih)

    # Sample terrain height & filter out steep vertical walls
    if world.hilly:
        wh = world.th_v(wx, wy).astype(np.float32)
        wh_x = world.th_v(wx + 0.75, wy).astype(np.float32)
        wh_y = world.th_v(wx, wy + 0.75).astype(np.float32)
        slope = np.hypot(wh_x - wh, wh_y - wh) / 0.75
        ok = slope <= 0.58
        if not ok.any():
            return None
        wx, wy, wh = wx[ok].astype(np.float32), wy[ok].astype(np.float32), wh[ok]
        px, py = px[ok], py[ok]
    else:
        wx = wx.astype(np.float32)
        wy = wy.astype(np.float32)
        wh = np.zeros(n_pick, dtype=np.float32)

    n = len(wx)
    if n == 0:
        return None

    # Inherit underlying baked grass pixel color (naturalized to match our Balkan meadow shader palette)
    pr = rgb[py, px, 0].astype(np.float32) / 255.0
    pg = rgb[py, px, 1].astype(np.float32) / 255.0
    pb = rgb[py, px, 2].astype(np.float32) / 255.0
    jit = rng.uniform(0.90, 1.14, n).astype(np.float32)
    r8 = np.clip((pr * 1.02 + 0.05) * jit * 255.0, 0, 255).astype(np.uint8)
    g8 = np.clip((pg * 1.00 + 0.04) * jit * 255.0, 0, 255).astype(np.uint8)
    b8 = np.clip((pb * 0.88) * jit * 255.0, 0, 255).astype(np.uint8)

    yaw = rng.uniform(0.0, math.pi, n).astype(np.float32)
    tw = rng.uniform(0.72, 1.22, n).astype(np.float32) * 0.5
    th = rng.uniform(0.36, 0.66, n).astype(np.float32)
    var = rng.integers(0, 4, n).astype(np.float32)

    pos = np.empty((n, 12, 3), dtype=np.float32)
    uv = np.empty((n, 12, 2), dtype=np.float32)
    col = np.empty((n, 12, 4), dtype=np.uint8)

    u0 = var * 0.25 + 0.004
    u1 = (var + 1.0) * 0.25 - 0.004

    for card in range(2):
        a = yaw + card * (math.pi * 0.5)
        dx = np.cos(a) * tw
        dz = np.sin(a) * tw
        splay_x = -np.sin(a) * (th * 0.14)
        splay_z = np.cos(a) * (th * 0.14)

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


def draw(cam, streamer, world, t, detail=2):
    """Draw static grass VBOs for the 1-4 chunks within fade range of the camera."""
    if detail <= 0:
        return
    st = _ensure()
    if st is None:
        return
    sh, _tex, loc_cam, loc_time, loc_fade, u_cam, u_time, u_fade = st
    cx_w, cy_w = cam.position.x, cam.position.z
    # Auto-skip in high-altitude helicopter / far top-down views (0.00 ms cost)
    if cam.position.y - world.ground_y(cx_w, cy_w) > 30.0:
        return
    fade_end = 58.0 if detail >= 2 else 42.0
    fade_start = 32.0 if detail >= 2 else 24.0
    u_cam[0], u_cam[1], u_cam[2] = cx_w, cam.position.y, cy_w
    u_time[0] = float(t % 10000.0)
    u_fade[0], u_fade[1] = fade_start, fade_end
    rl.set_shader_value(sh, loc_cam, u_cam, rl.SHADER_UNIFORM_VEC3)
    rl.set_shader_value(sh, loc_time, u_time, rl.SHADER_UNIFORM_FLOAT)
    rl.set_shader_value(sh, loc_fade, u_fade, rl.SHADER_UNIFORM_VEC2)

    S = world.chunk
    x0 = math.floor((cx_w - fade_end) / S)
    x1 = math.floor((cx_w + fade_end) / S)
    y0 = math.floor((cy_w - fade_end) / S)
    y1 = math.floor((cy_w + fade_end) / S)
    gmap = streamer.grass
    draw_mesh = RL.DrawMesh
    ident = _ident
    for gx in range(x0, x1 + 1):
        for gy in range(y0, y1 + 1):
            m = gmap.get((gx, gy))
            if m is not None:
                if gl3d.SHADOW_TEX is not None and m.materials[0].maps[3].texture.id != gl3d.SHADOW_TEX.id:
                    m.materials[0].maps[3].texture = gl3d.SHADOW_TEX
                draw_mesh(m.meshes[0], m.materials[0], ident)


def close():
    global _state
    if _state and _state is not False:
        rl.unload_shader(_state[0])
        rl.unload_texture(_state[1])
    _state = None
