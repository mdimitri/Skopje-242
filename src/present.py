"""Presents the game frame: the world is always drawn into an offscreen buffer of the resolution chosen in the menu
and scaled to the window (windowed, maximized or fullscreen) with the chosen filter, letterboxed, optionally through FXAA.
While active, rl.get_screen_width/height and rl.get_world_to_screen report the buffer, not the window, so all drawing
code keeps working in the chosen resolution; the mouse is mapped back through rl.set_mouse_scale/offset."""
import math
import os
import pyray as rl
import renderer_v2

# Centred 4x4 grid. Every four frames visit all four quadrants, rows and columns.
FACADE_SAMPLES = tuple(((x-1.5)/4, (y-1.5)/4) for x,y in (
    (1,1),(3,2),(0,3),(2,0), (2,2),(0,1),(3,0),(1,3),
    (1,2),(3,1),(0,0),(2,3), (2,1),(0,2),(3,3),(1,0)))

def _color_target(w, h, hdr=False):
    """2D offscreen render texture WITHOUT a depth renderbuffer (saves 4 B/px on bloom, UI, reflections, resolve, ground)."""
    fbo = rl.rl_load_framebuffer()
    rl.rl_enable_framebuffer(fbo)
    want_hdr = hdr and os.environ.get("SK242_HDR") != "0"
    fmt = rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16 if want_hdr else rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8
    tid = rl.rl_load_texture(rl.ffi.NULL, w, h, fmt, 1)
    if tid:
        rl.rl_framebuffer_attach(fbo, tid, rl.RL_ATTACHMENT_COLOR_CHANNEL0, rl.RL_ATTACHMENT_TEXTURE2D, 0)
        if not rl.rl_framebuffer_complete(fbo):
            rl.rl_unload_texture(tid)
            tid = 0
    if not tid:
        fmt = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8
        tid = rl.rl_load_texture(rl.ffi.NULL, w, h, fmt, 1)
        rl.rl_framebuffer_attach(fbo, tid, rl.RL_ATTACHMENT_COLOR_CHANNEL0, rl.RL_ATTACHMENT_TEXTURE2D, 0)
    rl.rl_disable_framebuffer()
    return rl.RenderTexture(fbo, rl.Texture(tid, w, h, 1, fmt), rl.Texture(0, w, h, 1, 19))


def _hdr_target(w, h):
    """The world's render target with a half-float colour buffer: lamp and headlight light can go above 1.0 (and past the blue night
    multiply) and is compressed by the filmic curve in the final pass, instead of clipping at the tint colour. Falls back to 8 bit."""
    rt = rl.load_render_texture(w, h)
    if os.environ.get("SK242_HDR") == "0":                         # A/B switch for profiling
        return rt
    try:
        tex = rl.rl_load_texture(rl.ffi.NULL, w, h, rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16, 1)
        if tex:
            rl.rl_framebuffer_attach(rt.id, tex, rl.RL_ATTACHMENT_COLOR_CHANNEL0, rl.RL_ATTACHMENT_TEXTURE2D, 0)
            if rl.rl_framebuffer_complete(rt.id):
                rl.rl_unload_texture(rt.texture.id)
                rt.texture.id = tex
                rt.texture.format = rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16
                return rt
            rl.rl_unload_texture(tex)
        rl.unload_render_texture(rt)
        rt = rl.load_render_texture(w, h)
    except Exception as e:  # noqa: BLE001 - plain 8-bit target
        print(f"[present] HDR target off: {e}")
        rt = rl.load_render_texture(w, h)
    return rt


def prism_strength(health, now):
    damage = max(0.0, min(1.0, 1.0 - health / 50.0))
    if damage <= 0.5:
        return damage
    # Double beat at 80 bpm, with an increasing baseline even between beats.
    phase = now % 0.75
    beat = math.exp(-((phase - 0.12) / 0.055) ** 2) + 0.65 * math.exp(-((phase - 0.30) / 0.07) ** 2)
    return 0.5 + (damage - 0.5) * (0.55 + 0.45 * min(beat, 1.0))


FILMIC_FN = "#define SK242_V2\n" + """
uniform vec4 rush;   // motion strength, twilight/night, prism strength, top view
uniform vec4 travel; // camera right/up offset, forward component, moving streak phase
vec3 _effects(vec3 c, vec2 uv) {
    if (rush.x <= 0.0 && rush.z <= 0.0) return c;
    bool top = rush.w > 0.5;
    vec2 p = uv - vec2(0.5, top ? 0.50 : 0.65);
    vec2 d = p * vec2(px.y / px.x, 1.0);
    float r = length(d);
    float edge = smoothstep(0.15, 0.91, r);
    float mask = smoothstep(0.10, 0.51, r);
    if (!top) mask *= smoothstep(0.085, 0.245, abs(d.x) + max(d.y, 0.0));
    vec2 flowDir = (uv - 0.5) * vec2(px.y / px.x, 1.0) * travel.z - travel.xy;
    vec2 v = flowDir * vec2(px.x / px.y, 1.0) * (top ? 0.117 : 0.255);
    vec3 neon = mix(vec3(1.0, 0.025, 0.51), vec3(0.06, 0.79, 1.0), smoothstep(-0.43, 0.34, d.x));
    if (rush.x > 0.0 && edge + mask > 0.0) {
        vec3 blur = vec3(0.0), light = vec3(0.0);
        for (int i = 0; i < 12; i++) {
            vec2 q = clamp(uv + v * rush.x * (float(i) / 11.0 - 0.25), 0.001, 0.999);
            vec3 z = texture(texture0, q).rgb;
            blur += z;
            light += max(vec3(0.0), z - 0.58);
        }
        blur = pow(max(blur / 12.0, vec3(0.0)), vec3(0.89)) * 1.13;
        light /= 12.0;
        vec3 flow = mix(c, blur, mask * 0.83);
        vec3 effect;
        if (rush.y > 0.5) {
            float u = top ? dot(d, vec2(-travel.y, travel.x)) * 340.0 : atan(flowDir.y, flowDir.x + 0.00001) * 78.0;
            float t = top ? -dot(d, travel.xy) : length(flowDir);
            t -= travel.w * (top || travel.z >= 0.0 ? 1.0 : -1.0);
            float j = fract(sin(floor(u) * 43.37) * 4381.81);
            float line = pow(1.0 - abs(fract(u) - 0.5) * 2.0, 3.0) * step(0.74, j)
                       * smoothstep(0.25, 0.5, fract(t * 2.0 + j * 23.0));
            effect = flow * 0.77 + vec3(0.025, 0.025, 0.085) + neon * (edge * (0.36 + line * 0.88) + light * 2.0);
        } else {
            effect = flow * vec3(1.03, 1.01, 0.99) + edge * (vec3(1.0, 0.35, 0.04) * 0.24 + light * 1.35 - 0.095);
        }
        c = mix(c, effect, rush.x * smoothstep(0.0, 0.15, mask + edge));
    }
    if (rush.z > 0.0 && mask > 0.0) {
        vec2 shift = (top ? v : p * 0.255) * 0.22 * rush.z;
        vec3 split = vec3(texture(texture0, clamp(uv + shift, 0.001, 0.999)).r, c.g,
                          texture(texture0, clamp(uv - shift, 0.001, 0.999)).b);
        c = mix(c, split, mask * 0.8 * rush.z) + neon * edge * 0.12 * rush.z;
    }
    return clamp(c, 0.0, 1.0);
}

uniform float darkK;
uniform sampler2D bloomTex;     // quarter-res blurred light above the threshold (Bloom), added before tone mapping
uniform sampler2D meterTex;
uniform float adaptive;
uniform float bloomK;           // 0 = off
vec3 _aces(vec3 x) {
    const float a = 2.51, b = 0.03, c = 2.43, d = 0.59, e = 0.14;
    return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);
}
vec3 _cas(sampler2D tex, vec2 uv, vec2 px, vec3 c) {
    vec3 n = texture(tex, uv + vec2(0.0, -px.y)).rgb;
    vec3 s = texture(tex, uv + vec2(0.0,  px.y)).rgb;
    vec3 e = texture(tex, uv + vec2( px.x, 0.0)).rgb;
    vec3 w = texture(tex, uv + vec2(-px.x, 0.0)).rgb;
    vec3 mn = min(c, min(min(n, s), min(e, w)));
    vec3 mx = max(c, max(max(n, s), max(e, w)));
    vec3 amp = clamp(min(mn, 1.0 - mx) / max(mx, vec3(0.001)), 0.0, 1.0);
    vec3 sharp = clamp((c + (n + s + e + w) * (amp * -0.14)) / (1.0 + 4.0 * amp * -0.14), 0.0, 1.0);
    return mix(c, sharp, 0.72);
}
vec3 _filmic(vec3 c, vec2 uv) {
    vec3 lin = pow(max(c, vec3(0.0)), vec3(2.2));
    if (bloomK > 0.0) lin += texture(bloomTex, uv).rgb * bloomK;
#ifdef SK242_V2
    vec3 exposed = lin * mix(1.02, 1.08, darkK);
    if(adaptive>.5){
        vec3 meter=texelFetch(meterTex,ivec2(0),0).rgb;
        float bright=smoothstep(.28,1.15,max(lin.r,max(lin.g,lin.b)));
        // Darken the surroundings as the eye adapts, keeping the source
        // itself luminous. Roll off highlights through the filmic shoulder.
        exposed*=mix(meter.r,2.65,bright);
        float luma=dot(exposed,vec3(.2126,.7152,.0722));
        exposed*=mix(.82,1.16,smoothstep(.02,.38,luma));
    }
    vec3 mapped = _aces(exposed);
    float peak = max(exposed.r, max(exposed.g, exposed.b));
    vec3 hue = exposed * (_aces(vec3(peak)).x / max(peak, 0.00001));
    mapped = mix(mapped, hue, 0.42*smoothstep(0.45, 2.0, peak));
    return _effects(pow(mapped, vec3(1.0/2.2)), uv);
#else
    float ge = max(0.0, lin.g - max(lin.r, lin.b));
    lin.g -= ge * 0.14 * (1.0 - 0.6 * darkK);
    lin.r += ge * 0.05 * (1.0 - 0.6 * darkK);
    lin *= mix(1.05, 1.24, darkK);
    vec3 mapped = _aces(lin);
    float luma = dot(mapped, vec3(0.2126, 0.7152, 0.0722));
    vec3 splitTint = mix(vec3(0.93, 0.97, 1.05), vec3(1.04, 1.00, 0.95), smoothstep(0.15, 0.85, luma));
    mapped *= mix(splitTint, vec3(0.97, 0.99, 1.04), darkK * 0.6);
    vec3 outCol = pow(clamp(mapped, 0.0, 1.0), vec3(1.0 / 2.2));
    vec2 d = uv - 0.5;
    outCol *= 1.0 - dot(d, d) * mix(0.20, 0.12, darkK);
    return _effects(outCol, uv);
#endif
}
"""

FS = """#version 330
in vec2 fragTexCoord;
in vec4 fragColor;
uniform sampler2D texture0;
uniform vec2 px;
uniform float aa;
out vec4 finalColor;
""" + FILMIC_FN + """
float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
void main() {
    vec2 uv = fragTexCoord;
    vec3 rgbM = texture(texture0, uv).rgb;
    if (aa < 0.0) { // Equipment wheel: soften the world before compositing the UI.
        vec2 d = px * max(1.0, 0.0016 / px.y);
        vec3 sum = vec3(0.0);
        for (int i = -1; i <= 1; ++i)
            for (int j = -1; j <= 1; ++j)
                sum += texture(texture0, uv + vec2(i, j) * d).rgb * float((2-abs(i))*(2-abs(j)));
        finalColor = vec4(_filmic(sum / 16.0, uv), 1.0);
        return;
    }
    if (aa < 0.5) {
        finalColor = vec4(_filmic(_cas(texture0, uv, px, rgbM), uv), 1.0);
        return;
    }
    vec3 rgbNW = texture(texture0, uv + vec2(-1.0, -1.0) * px).rgb;
    vec3 rgbNE = texture(texture0, uv + vec2(1.0, -1.0) * px).rgb;
    vec3 rgbSW = texture(texture0, uv + vec2(-1.0, 1.0) * px).rgb;
    vec3 rgbSE = texture(texture0, uv + vec2(1.0, 1.0) * px).rgb;
    float lM = luma(rgbM), lNW = luma(rgbNW), lNE = luma(rgbNE), lSW = luma(rgbSW), lSE = luma(rgbSE);
    float lMin = min(lM, min(min(lNW, lNE), min(lSW, lSE)));
    float lMax = max(lM, max(max(lNW, lNE), max(lSW, lSE)));
    vec2 dir = vec2(-((lNW + lNE) - (lSW + lSE)), (lNW + lSW) - (lNE + lSE));
    float reduce = max((lNW + lNE + lSW + lSE) * 0.25 * (1.0 / 8.0), 1.0 / 128.0);
    float rcpMin = 1.0 / (min(abs(dir.x), abs(dir.y)) + reduce);
    dir = clamp(dir * rcpMin, vec2(-8.0), vec2(8.0)) * px;
    vec3 a = 0.5 * (texture(texture0, uv + dir * (1.0 / 3.0 - 0.5)).rgb + texture(texture0, uv + dir * (2.0 / 3.0 - 0.5)).rgb);
    vec3 b = a * 0.5 + 0.25 * (texture(texture0, uv + dir * -0.5).rgb + texture(texture0, uv + dir * 0.5).rgb);
    float lB = luma(b);
    vec3 res = (lB < lMin || lB > lMax) ? a : b;
    finalColor = vec4(_filmic(_cas(texture0, uv, px, res), uv), 1.0);
}
"""

_COC = """
float coc(float z) {
    float dz = z - dof.y;
    z = abs(dz) < keep ? dof.y : z - sign(dz) * keep;
    // A wide lens focused several metres away resolves distant features.
    // Keep the focus band and artistic curve, limiting only background blur.
    float limit = dof.x;
    if (z > dof.y && dof_t.w >= 0.0) {
        limit = dof_t.w * (1.0 - dof.y / z);
        if (limit <= 0.5) return limit;
    }
    float t = pow(clamp(z / dof.w, 0.0, 1.0), gam);
    float x = (t > dof_t.x ? (t - dof_t.x) * dof_t.y : (dof_t.x - t) * dof_t.z);
    return min(limit, dof.x * clamp((x - 0.05) * 1.1, 0.0, 1.0));
}
"""

DOF_FS = """#version 330
in vec2 fragTexCoord;
in vec4 fragColor;
uniform sampler2D texture0;     // the world colour
uniform sampler2D texture1;     // its depth (a depth texture attached to the same frame buffer)
uniform vec2 px;
uniform vec4 dof;               // x = blur radius at full defocus (buffer pixels), y = focus distance (m), z = near, w = far
uniform vec4 dof_t;             // x = tf = enc(focus), y = 1/(1-tf), z = 1/tf, w = far blur radius in pixels
uniform float aa;               // 1: sharp pixels still go through FXAA
uniform float keep;             // metres around the focus that never blur (the hero's own size)
uniform float gam;              // depth gamma: depth / far distance ^ gam drives the blur
out vec4 finalColor;
""" + FILMIC_FN + """
float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
float lin(vec2 uv) { float d = texture(texture1, uv).r * 2.0 - 1.0; return 2.0 * dof.z * dof.w / (dof.w + dof.z - d * (dof.w - dof.z)); }
""" + _COC + """
void main() {
    vec2 uv = fragTexCoord;
    float c0 = coc(lin(uv));
    if (c0 > 0.5) {                                     // out of focus: 14 taps on a rotated spiral
        float rot = 6.2831853 * fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
        vec3 sum = texture(texture0, uv).rgb;
        float wsum = 1.0;
        for (int i = 0; i < 14; i++) {
            float r = sqrt((float(i) + 0.5) / 14.0);
            float a = rot + float(i) * 2.3999632;
            vec2 o = vec2(cos(a), sin(a)) * r * c0;
            vec2 tuv = uv + o * px;
            float w = clamp(coc(lin(tuv)) - r * c0 + 1.0, 0.0, 1.0);
            sum += texture(texture0, tuv).rgb * w;
            wsum += w;
        }
        finalColor = vec4(_filmic(sum / wsum, uv), 1.0);
        return;
    }
    vec3 rgbM = texture(texture0, uv).rgb;
    if (aa < 0.5) { finalColor = vec4(_filmic(_cas(texture0, uv, px, rgbM), uv), 1.0); return; }
    vec3 rgbNW = texture(texture0, uv + vec2(-1.0, -1.0) * px).rgb;
    vec3 rgbNE = texture(texture0, uv + vec2(1.0, -1.0) * px).rgb;
    vec3 rgbSW = texture(texture0, uv + vec2(-1.0, 1.0) * px).rgb;
    vec3 rgbSE = texture(texture0, uv + vec2(1.0, 1.0) * px).rgb;
    float lM = luma(rgbM), lNW = luma(rgbNW), lNE = luma(rgbNE), lSW = luma(rgbSW), lSE = luma(rgbSE);
    float lMin = min(lM, min(min(lNW, lNE), min(lSW, lSE)));
    float lMax = max(lM, max(max(lNW, lNE), max(lSW, lSE)));
    vec2 dir = vec2(-((lNW + lNE) - (lSW + lSE)), (lNW + lSW) - (lNE + lSE));
    float reduce = max((lNW + lNE + lSW + lSE) * 0.25 * (1.0 / 8.0), 1.0 / 128.0);
    float rcpMin = 1.0 / (min(abs(dir.x), abs(dir.y)) + reduce);
    dir = clamp(dir * rcpMin, vec2(-8.0), vec2(8.0)) * px;
    vec3 a = 0.5 * (texture(texture0, uv + dir * (1.0 / 3.0 - 0.5)).rgb + texture(texture0, uv + dir * (2.0 / 3.0 - 0.5)).rgb);
    vec3 b = a * 0.5 + 0.25 * (texture(texture0, uv + dir * -0.5).rgb + texture(texture0, uv + dir * 0.5).rgb);
    float lB = luma(b);
    vec3 res = (lB < lMin || lB > lMax) ? a : b;
    finalColor = vec4(_filmic(_cas(texture0, uv, px, res), uv), 1.0);
}
"""

# Half-resolution bokeh gather + full-resolution sharp/FXAA composite (GPU Gems 3 / Jimenez SIGGRAPH 2014)
DOF_HALF_FS = """#version 330
in vec2 fragTexCoord;
uniform sampler2D texture0;
uniform sampler2D texture1;
uniform vec2 px;
uniform vec4 dof;
uniform vec4 dof_t;
uniform float keep;
uniform float gam;
out vec4 finalColor;
float lin(vec2 uv) { float d = texture(texture1, uv).r * 2.0 - 1.0; return 2.0 * dof.z * dof.w / (dof.w + dof.z - d * (dof.w - dof.z)); }
""" + _COC + """
void main() {
    vec2 uv = fragTexCoord;
    float c0 = coc(lin(uv));
    if (c0 <= 0.5) {
        finalColor = vec4(texture(texture0, uv).rgb, 0.0);
        return;
    }
    float rot = 6.2831853 * fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    vec3 sum = texture(texture0, uv).rgb;
    float wsum = 1.0;
    for (int i = 0; i < 12; i++) {
        float r = sqrt((float(i) + 0.5) / 12.0);
        float a = rot + float(i) * 2.3999632;
        vec2 o = vec2(cos(a), sin(a)) * r * c0;
        vec2 tuv = uv + o * px;
        float w = clamp(coc(lin(tuv)) - r * c0 + 1.0, 0.0, 1.0);
        sum += texture(texture0, tuv).rgb * w;
        wsum += w;
    }
    finalColor = vec4(sum / wsum, clamp((c0 - 0.5) * 0.5, 0.0, 1.0));
}
"""

DOF_COMP_FS = """#version 330
in vec2 fragTexCoord;
uniform sampler2D texture0;     // full-res sharp world colour
uniform sampler2D texture1;     // full-res depth
uniform sampler2D texture2;     // half-res bokeh gather (rgb = blur, a = blend)
uniform vec2 px;
uniform vec4 dof;
uniform vec4 dof_t;
uniform float aa;
uniform float keep;
uniform float gam;
out vec4 finalColor;
""" + FILMIC_FN + """
float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
float lin(vec2 uv) { float d = texture(texture1, uv).r * 2.0 - 1.0; return 2.0 * dof.z * dof.w / (dof.w + dof.z - d * (dof.w - dof.z)); }
""" + _COC + """
void main() {
    vec2 uv = fragTexCoord;
    float c0 = coc(lin(uv));
    vec3 sharp = texture(texture0, uv).rgb;
    if (c0 > 0.5) {
        vec4 b = texture(texture2, uv);
        float blend = clamp((c0 - 0.5) * 0.5, 0.0, 1.0);
        finalColor = vec4(_filmic(mix(sharp, b.rgb, max(blend, b.a * step(0.5, c0))), uv), 1.0);
        return;
    }
    if (aa < 0.5) { finalColor = vec4(_filmic(_cas(texture0, uv, px, sharp), uv), 1.0); return; }
    vec3 rgbNW = texture(texture0, uv + vec2(-1.0, -1.0) * px).rgb;
    vec3 rgbNE = texture(texture0, uv + vec2(1.0, -1.0) * px).rgb;
    vec3 rgbSW = texture(texture0, uv + vec2(-1.0, 1.0) * px).rgb;
    vec3 rgbSE = texture(texture0, uv + vec2(1.0, 1.0) * px).rgb;
    float lM = luma(sharp), lNW = luma(rgbNW), lNE = luma(rgbNE), lSW = luma(rgbSW), lSE = luma(rgbSE);
    float lMin = min(lM, min(min(lNW, lNE), min(lSW, lSE)));
    float lMax = max(lM, max(max(lNW, lNE), max(lSW, lSE)));
    vec2 dir = vec2(-((lNW + lNE) - (lSW + lSE)), (lNW + lSW) - (lNE + lSE));
    float reduce = max((lNW + lNE + lSW + lSE) * 0.25 * (1.0 / 8.0), 1.0 / 128.0);
    float rcpMin = 1.0 / (min(abs(dir.x), abs(dir.y)) + reduce);
    dir = clamp(dir * rcpMin, vec2(-8.0), vec2(8.0)) * px;
    vec3 a = 0.5 * (texture(texture0, uv + dir * (1.0 / 3.0 - 0.5)).rgb + texture(texture0, uv + dir * (2.0 / 3.0 - 0.5)).rgb);
    vec3 b = a * 0.5 + 0.25 * (texture(texture0, uv + dir * -0.5).rgb + texture(texture0, uv + dir * 0.5).rgb);
    float lB = luma(b);
    vec3 res = (lB < lMin || lB > lMax) ? a : b;
    finalColor = vec4(_filmic(_cas(texture0, uv, px, res), uv), 1.0);
}
"""

# Bloom (HDR glow): bright pass + 13-tap downsample to half res, then a separable 9-tap Gaussian at quarter res; the result is added
# in linear light inside _filmic, so lamps, headlights and the low sun glow instead of clipping. SK242_BLOOM=0 off, =k strength.
BRIGHT_FS = """#version 330
in vec2 fragTexCoord;
uniform sampler2D texture0;
uniform vec2 px;                // source texel size
uniform float thr;              // linear-light threshold
out vec4 finalColor;
vec3 lin(vec2 o) { return pow(max(texture(texture0, fragTexCoord + o * px).rgb, vec3(0.0)), vec3(2.2)); }
void main() {
    vec3 c = lin(vec2(0.0)) * 0.125
           + (lin(vec2(-1.0, -1.0)) + lin(vec2(1.0, -1.0)) + lin(vec2(-1.0, 1.0)) + lin(vec2(1.0, 1.0))) * 0.125
           + (lin(vec2(-2.0, 0.0)) + lin(vec2(2.0, 0.0)) + lin(vec2(0.0, -2.0)) + lin(vec2(0.0, 2.0))) * 0.0625
           + (lin(vec2(-2.0, -2.0)) + lin(vec2(2.0, -2.0)) + lin(vec2(-2.0, 2.0)) + lin(vec2(2.0, 2.0))) * 0.03125;
    float l = max(c.r, max(c.g, c.b));
    float soft = clamp(l - thr + 0.25, 0.0, 0.5);          // soft knee 0.25 wide
    float w = max(l - thr, soft * soft * 2.0) / max(l, 1e-4);
    finalColor = vec4(min(c * w, vec3(32.0)), 1.0);
}
"""
BLUR_FS = """#version 330
in vec2 fragTexCoord;
uniform sampler2D texture0;
uniform vec2 dir;               // one texel along the blur axis
out vec4 finalColor;
void main() {
    vec3 c = texture(texture0, fragTexCoord).rgb * 0.227027;
    c += (texture(texture0, fragTexCoord + dir * 1.384615).rgb + texture(texture0, fragTexCoord - dir * 1.384615).rgb) * 0.316216;
    c += (texture(texture0, fragTexCoord + dir * 3.230769).rgb + texture(texture0, fragTexCoord - dir * 3.230769).rgb) * 0.070270;
    finalColor = vec4(c, 1.0);
}
"""
try:
    BLOOM_K = float(os.environ.get("SK242_BLOOM", "0.16"))
except ValueError:
    BLOOM_K = 0.16
BLOOM_THR = 1.0

MARGIN = 2

_orig_w, _orig_h, _orig_w2s = rl.get_screen_width, rl.get_screen_height, rl.get_world_to_screen
_orig_w2s_ex = rl.get_world_to_screen_ex
vw = vh = 0                      # 0 = off: the helpers answer with the window
pending_quit = False             # the exit button was pressed while the frame buffer was active


def _sw():
    return vw or _orig_w()


def _sh():
    return vh or _orig_h()


def _w2s(pos, cam):
    return rl.get_world_to_screen_ex(pos, cam, vw, vh) if vw else _orig_w2s(pos, cam)


rl.get_screen_width, rl.get_screen_height, rl.get_world_to_screen = _sw, _sh, _w2s


def off():
    """Back to the plain window (menus and loaders draw to it directly)."""
    global vw, vh
    vw = vh = 0
    rl.set_mouse_scale(1.0, 1.0)
    rl.set_mouse_offset(0, 0)


def snap_cam(cam, w, h):
    """Free (street, chase, indoor) camera -> (camera snapped to the pixel lattice, (sx, sy) shift in buffer pixels).
    The view direction is rounded to whole pixels of the picture centre and the position to whole pixels at the distance of the
    look-at point (sideways and up only); the shift is where the true camera would show that point relative to the snapped one."""
    import math
    P, T = cam.position, cam.target
    fx, fy, fz = T.x - P.x, T.y - P.y, T.z - P.z
    D = math.sqrt(fx * fx + fy * fy + fz * fz)
    if D < 1e-3:
        return cam, (0.0, 0.0)
    f = (h / 2) / math.tan(math.radians(cam.fovy) / 2)
    q = 1.0 / f
    yq = round(math.atan2(fx, fz) / q) * q
    pq = round(math.asin(max(-0.999, min(0.999, fy / D))) / q) * q
    cp = math.cos(pq)
    F = (math.sin(yq) * cp, math.sin(pq), math.cos(yq) * cp)
    R = (F[2] / cp, 0.0, -F[0] / cp)                                   # F x up, normalised
    U = (R[1] * F[2] - R[2] * F[1], R[2] * F[0] - R[0] * F[2], R[0] * F[1] - R[1] * F[0])
    U = (-U[0], -U[1], -U[2]) if U[1] < 0 else U
    step = D / f
    a = P.x * R[0] + P.z * R[2]
    b = P.x * U[0] + P.y * U[1] + P.z * U[2]
    da, db = round(a / step) * step - a, round(b / step) * step - b
    P2 = rl.Vector3(P.x + da * R[0] + db * U[0], P.y + db * U[1], P.z + da * R[2] + db * U[2])
    T2 = rl.Vector3(P2.x + F[0] * D, P2.y + F[1] * D, P2.z + F[2] * D)
    cam2 = rl.Camera3D(P2, T2, cam.up, cam.fovy, cam.projection)
    p = _orig_w2s_ex(T, cam2, w, h)
    m = MARGIN - 0.1
    return cam2, (max(-m, min(m, w / 2 - p.x)), max(-m, min(m, h / 2 - p.y)))


class Present:
    _VS = "#version 330\nin vec3 vertexPosition; in vec2 vertexTexCoord; in vec4 vertexColor; uniform mat4 mvp; out vec2 fragTexCoord; out vec4 fragColor;\nvoid main(){ fragTexCoord = vertexTexCoord; fragColor = vertexColor; gl_Position = mvp * vec4(vertexPosition, 1.0); }"

    def __init__(self):
        self.soft_focus = False
        self.detail = 1.                 # the world is drawn this many times larger or smaller than the picture on screen (the pigeon's eyes)
        self.warp = None                 # (present, picture) -> picture: a lens over the finished world, under the HUD (the pigeon's eyes)
        self.rt = None
        self.resolve = None
        self.reflections = None
        self.motion = None
        self.motion_tex = None
        self.resolved = None
        self.sample = 0
        self.facade_sample = 0
        self.jitter = (0., 0.)
        self.camera = None
        self.hdr_adapt = False
        self.meter = None
        self.ui = None                   # HUD layer (transparent), drawn after the world is shifted by the camera's sub-pixel remainder
        self.stage = 0                   # 0: drawing the world, 1: drawing the HUD layer
        self.shift = None                # (sx, sy) buffer pixels, or None: plain full-frame blit
        self.sh = None
        self.loc = 0
        self.loc_aa = -1
        self.loc_dk = -1
        self.fade = self.phase = 0.0
        self.seen_pursuit = False
        self.dark = 0.0
        self.dsh = None                  # depth-of-field shader (built on first use)
        self.dhsh = None                 # half-resolution bokeh gather shader
        self.dcsh = None                 # full-resolution sharp + half-res bokeh composite shader
        self.dof_rt = None               # half-res bokeh render texture (for >= 1080p)
        self.dof = None                  # (radius px at full defocus, focus m, near, far) for this frame, or None: off
        self.depth = 0                   # id of the depth texture attached to rt (0 until depth of field is first used)
        self.bl = None                   # bloom buffers (half, quarter, quarter), float
        self.blsh = None                 # (bright pass shader, blur shader, their uniform locations)
        self.bl_locs = {}                # final shader id -> post-processing uniforms
        self.dest = (0.0, 0.0, 1.0, 1.0)
        self._u_v2 = rl.ffi.new("float[2]")
        self._dof_curve = rl.ffi.new("float[4]")
        self._u_v4 = rl.ffi.new("float[4]")
        self._u_f = rl.ffi.new("float *")

    def _shader(self):
        if self.sh is None:
            self.sh = rl.load_shader_from_memory(self._VS, FS)
            self.loc = rl.get_shader_location(self.sh, "px")
            self.loc_aa = rl.get_shader_location(self.sh, "aa")
            self.loc_dk = rl.get_shader_location(self.sh, "darkK")
        return self.sh

    def set_dark(self, dark):
        """Pass live GameClock.dark (0=day, 1=night) so filmic ACES grading preserves night visibility."""
        self.dark = float(max(0.0, min(1.0, dark)))

    def set_dof(self, strength, focus, near, far, gamma=1.0, keep=1.0, *, fovy=None):
        """This frame's world is a free 3D view: blur by depth around `focus` metres (strength 1 = 8 px at full defocus on a 1080-line frame).
        Call after the world is drawn, before end(); not calling it (or strength 0) leaves the frame exactly as without the effect."""
        self.dof = (strength * 8.0 * vh / 1080.0, max(1.0, focus), near, far) if strength > 0.01 and vh > 0 else None
        self.dof_g, self.dof_keep = gamma, keep
        # Thin lens at f/1.8 on a 24 mm high sensor. The radius at infinity
        # scales with output resolution and the player's DoF strength.
        self._dof_curve[3] = -1.
        if self.dof and fovy is not None:
            focal = .012 / math.tan(math.radians(fovy) * .5)
            self._dof_curve[3] = strength * vh * focal**2 / (2 * 1.8 * .024 * max(.001, self.dof[1]-focal))

    def _depth_tex(self):
        """A depth texture in place of the render texture's depth renderbuffer (sampled by the blur; same storage, no extra pass)."""
        if not self.depth:
            old_rb = self.rt.depth.id
            self.depth = rl.rl_load_texture_depth(self.rt.texture.width, self.rt.texture.height, False)
            rl.rl_framebuffer_attach(self.rt.id, self.depth, rl.RL_ATTACHMENT_DEPTH, rl.RL_ATTACHMENT_TEXTURE2D, 0)
            if old_rb:
                try:
                    import ctypes as c
                    from renderer_v2.native import gl, I, U, P
                    rb = (U * 1)(old_rb)
                    gl("glDeleteRenderbuffers", None, I, P)(1, rb)
                    self.rt.depth.id = 0
                except Exception:
                    pass
        return self.depth

    def facade_offset(self):
        if self.motion_tex is None or not self.depth or self.jitter != (0., 0.):
            return None
        dx, dy = FACADE_SAMPLES[self.facade_sample]
        self.facade_sample = (self.facade_sample+1)%len(FACADE_SAMPLES)
        return 2*dx/self.rt.texture.width, 2*dy/self.rt.texture.height

    def activate(self, w, h, reconstruct=False):
        """Loop start: choose the buffer size, map the mouse (call once per frame, before reading input)."""
        global vw, vh
        reconstruct = reconstruct and not getattr(self, "_ldr", False)
        k = min(self.detail, 8192/w)
        self.full = round(w*k), round(h*k)
        rw, rh = (round(self.full[0]*2/3), round(self.full[1]*2/3)) if reconstruct else self.full
        if (self.rt is None or (self.ui.texture.width, self.ui.texture.height) != (w,h)
                or (self.rt.texture.width,self.rt.texture.height) != (rw,rh)):
            if self.reflections is not None:
                self.reflections.previous = None
            self.sample = 0
            if self.motion_tex is not None:
                rl.rl_unload_texture(self.motion_tex.id)
                self.motion_tex = None
            if self.depth:
                rl.rl_unload_texture(self.depth)
                self.depth = 0
            if self.rt is not None:
                rl.unload_render_texture(self.rt)
                rl.unload_render_texture(self.ui)
            if self.dof_rt is not None:
                rl.unload_render_texture(self.dof_rt)
                self.dof_rt = None
            if self.bl is not None:
                for t_ in self.bl:
                    rl.unload_render_texture(t_)
                self.bl = None
            self.rt = _hdr_target(rw, rh)
            self._ldr = self.rt.texture.format != rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16
            self.motion = None
            if reconstruct and self._ldr:
                rl.unload_render_texture(self.rt)
                rw, rh = self.full
                self.rt = _hdr_target(rw, rh)
                reconstruct = False
            if not self._ldr:
                from renderer_v2.motion import Motion
                fmt = rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16
                tex = rl.rl_load_texture(rl.ffi.NULL, rw, rh, fmt, 1)
                if tex:
                    rl.rl_framebuffer_attach(self.rt.id, tex, rl.RL_ATTACHMENT_COLOR_CHANNEL1, rl.RL_ATTACHMENT_TEXTURE2D, 0)
                    if rl.rl_framebuffer_complete(self.rt.id):
                        self.motion_tex = rl.Texture(tex, rw, rh, 1, fmt)
                        self.motion = Motion()
                    else:
                        rl.rl_unload_texture(tex)
            if self.motion is None:
                from renderer_v2.motion import Motion
                self.motion = Motion(vectors=False)
            if not self._ldr:  # Both temporal reconstruction and heat refraction sample between texels.
                rl.set_texture_filter(self.rt.texture, rl.TEXTURE_FILTER_BILINEAR)
                rl.set_texture_wrap(self.rt.texture, rl.TEXTURE_WRAP_CLAMP)
            self.ui = _color_target(w, h, hdr=False)
        self.jitter = (0., 0.)
        if reconstruct:
            # Eight centred Halton samples, measured in source texels.
            dx, dy = ((0.,-1/6),(-.25,1/6),(.25,-7/18),(-.375,-1/18),
                      (.125,5/18),(-.125,-5/18),(.375,1/18),(-.4375,7/18))[self.sample]
            self.jitter = ((dx+.0546875)/rw,dy/rh)
            self.sample = (self.sample+1)%8
        self.shift = None
        vw, vh = w, h
        ww, wh = _orig_w(), _orig_h()
        s = min(ww / w, wh / h)
        dw, dh = w * s, h * s
        ox, oy = (ww - dw) / 2, (wh - dh) / 2
        self.dest = (ox, oy, dw, dh)
        rl.set_mouse_scale(w / dw, h / dh)
        rl.set_mouse_offset(-int(ox), -int(oy))

    def begin(self, dof=False):
        """dof: the effect is on this frame, so the world's depth must be kept in a texture."""
        self.camera = None
        self.stage = 0
        self.rush = (0.0, 0.0, 0.0, 0.0)
        self.travel = (0.0, 0.0, 0.0, 0.0)
        self.dof = None
        if dof:
            self._depth_tex()
        self.resolved = None
        rl.begin_texture_mode(self.rt)
        if self.motion_tex is not None:
            rl.rl_active_draw_buffers(2)
            rl.clear_background(rl.BLANK)
            rl.rl_active_draw_buffers(1)
        if (self.rt.texture.width,self.rt.texture.height) != (vw,vh):
            rl.rl_set_matrix_projection(rl.matrix_ortho(0.,vw,vh,0.,0.,1.))

    def player_effects(self, actor, foot, top, chase, neon, prism, now, cam, dt, searching=False):
        speed = actor.speed
        pace = min(1.0, speed / (12.0 if foot else 32.0))
        if not chase:
            self.seen_pursuit = False
        elif not searching:
            self.seen_pursuit = True
        active = chase and not (self.seen_pursuit and searching)
        self.fade = min(1.0, self.fade + dt / 1.2) if active else max(0.0, self.fade - dt / 0.45)
        motion = self.fade * (0.15 + 0.55 * pace)
        injury = prism_strength(actor.health, now) if prism else 0.0
        if not (motion or injury):
            return False
        self.rush = (motion, float(neon), injury, float(top))
        self.phase = (self.phase + dt * (0.12 + pace * 0.85)) % 1.0
        x, y = (actor.vx / speed, actor.vy / speed) if speed > 0.5 else (math.cos(actor.h), math.sin(actor.h))
        # Perspective flow is radial around the projected velocity, parallel when looking sideways.
        forward = rl.vector3_normalize(rl.vector3_subtract(cam.target, cam.position))
        right = rl.vector3_normalize(rl.vector3_cross_product(forward, cam.up))
        up = rl.vector3_cross_product(right, forward)
        scale = 1.0 if top else 0.5 / math.tan(math.radians(cam.fovy) * 0.5)
        self.travel = ((x * right.x + y * right.z) * scale, (x * up.x + y * up.z) * scale,
                       0.0 if top else x * forward.x + y * forward.z, self.phase)
        return True

    def set_shift(self, sx, sy):
        """The camera was snapped to whole buffer pixels; the world layer is shown moved by (sx, sy) buffer pixels (|s| <= 0.5) at window
        resolution, so the buffer never gets resampled while the motion stays smooth.  Call before ui()."""
        self.shift = (sx, sy)

    def ui_layer(self):
        """Everything drawn after this call is the HUD: it goes into its own transparent buffer and is not shifted."""
        if self.stage == 1:
            return
        rl.end_texture_mode()
        rl.begin_texture_mode(self.ui)
        rl.clear_background(rl.BLANK)
        rl.rl_set_blend_factors_separate(0x0302, 0x0303, 1, 0x0303, 0x8006, 0x8006)     # premultiplied colour, true alpha
        rl.begin_blend_mode(rl.BLEND_CUSTOM_SEPARATE)
        self.stage = 1

    def _pass(self, src, dst, sh):
        rl.begin_texture_mode(dst)
        rl.begin_shader_mode(sh)
        rl.draw_texture_pro(src.texture, rl.Rectangle(0, 0, src.texture.width, -src.texture.height),
                            rl.Rectangle(0, 0, dst.texture.width, dst.texture.height), rl.Vector2(0, 0), 0.0, rl.WHITE)
        rl.end_shader_mode()
        rl.end_texture_mode()

    def _bloom(self):
        """Blur the light above BLOOM_THR into the quarter-res buffer; returns it, or None when off or unsupported."""
        if BLOOM_K <= 0.0 or self.rt.texture.format != rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16 or vw < 64 or vh < 64:
            return None
        if self.blsh is None:
            try:
                b, g = rl.load_shader_from_memory(self._VS, BRIGHT_FS), rl.load_shader_from_memory(self._VS, BLUR_FS)
                ok = rl.is_shader_valid(b) and rl.is_shader_valid(g)
            except Exception as e:  # noqa: BLE001 - bloom is optional
                print(f"[present] bloom off: {e}")
                ok = False
            self.blsh = (b, g, rl.get_shader_location(b, "px"), rl.get_shader_location(b, "thr"), rl.get_shader_location(g, "dir")) if ok else False
        if not self.blsh:
            return None
        if self.bl is None:
            self.bl = (_color_target(vw // 2, vh // 2, hdr=True), _color_target(vw // 4, vh // 4, hdr=True), _color_target(vw // 4, vh // 4, hdr=True))
            for t_ in self.bl:
                rl.set_texture_filter(t_.texture, rl.TEXTURE_FILTER_BILINEAR)
                rl.set_texture_wrap(t_.texture, rl.TEXTURE_WRAP_CLAMP)
        b, g, lpx, lthr, ldir = self.blsh
        a, q1, q2 = self.bl
        self._u_v2[0], self._u_v2[1] = 1.0 / vw, 1.0 / vh
        rl.set_shader_value(b, lpx, self._u_v2, rl.SHADER_UNIFORM_VEC2)
        self._u_f[0] = BLOOM_THR
        rl.set_shader_value(b, lthr, self._u_f, rl.SHADER_UNIFORM_FLOAT)
        self._pass(self.rt, a, b)
        qw, qh = 1.0 / q1.texture.width, 1.0 / q1.texture.height
        for src, dst, dx, dy in ((a, q1, 1.0 / a.texture.width * 2.0, 0.0), (q1, q2, 0.0, qh), (q2, q1, qw * 2.0, 0.0), (q1, q2, 0.0, qh * 2.0)):
            self._u_v2[0], self._u_v2[1] = dx, dy
            rl.set_shader_value(g, ldir, self._u_v2, rl.SHADER_UNIFORM_VEC2)
            self._pass(src, dst, g)
        return q2.texture

    def _bind_bloom(self, sh, tex):
        """After begin_shader_mode(sh): the final pass adds `tex` (None: strength 0)."""
        locs = self.bl_locs.get(sh.id)
        if locs is None:
            locs = self.bl_locs[sh.id] = tuple(rl.get_shader_location(sh, k) for k in ("bloomTex", "bloomK", "rush", "travel", "adaptive", "meterTex"))
        self._u_v4[0:4] = self.rush
        rl.set_shader_value(sh, locs[2], self._u_v4, rl.SHADER_UNIFORM_VEC4)
        if self.rush[0] or self.rush[2]:
            self._u_v4[0:4] = self.travel
            rl.set_shader_value(sh, locs[3], self._u_v4, rl.SHADER_UNIFORM_VEC4)
        if locs[4] >= 0:
            self._u_f[0] = float(self.meter is not None)
            rl.set_shader_value(sh, locs[4], self._u_f, rl.SHADER_UNIFORM_FLOAT)
            if self.meter is not None:
                rl.set_shader_value_texture(sh, locs[5], self.meter)
        self._u_f[0] = BLOOM_K * (2.1 if self.meter is not None else 1.) if tex is not None else 0.0
        rl.set_shader_value(sh, locs[1], self._u_f, rl.SHADER_UNIFORM_FLOAT)
        if tex is not None:
            rl.set_shader_value_texture(sh, locs[0], tex)

    def end(self, nearest, fxaa):
        """Close the buffer and draw it onto the window (call before end_drawing)."""
        if self.stage == 1:
            rl.end_blend_mode()
        rl.end_texture_mode()
        if vw <= 0 or vh <= 0:   # window minimised: nothing to draw
            return
        self.meter = None
        if self.camera is None or self._ldr or not self.depth:
            if self.resolve is not None:
                self.resolve.last = None
            if self.reflections is not None:
                self.reflections.previous = None
            return self._display(nearest, fxaa)
        if self.resolve is None:
            from renderer_v2.resolve import Resolve
            self.resolve = Resolve()
        source = self.rt
        try:
            self.rt = self.resolve.run(source, self.depth, self.camera, lambda w, h: _color_target(w, h, hdr=True), self.full, self.jitter, self.motion_tex)
            self.resolved = self.rt.texture
            if self.hdr_adapt and not self.resolve.debug:
                self.meter = self.resolve.exposure(self.resolved, lambda w, h: _color_target(w, h, hdr=True))
            else:
                self.resolve.meter_time = None
            if self.reflections is not None:
                if self.resolve.debug:
                    self.reflections.previous = None
                else:
                    self.reflections.capture(self.rt.texture, self.camera)
            if self.warp is not None:
                self.rt = self.warp(self, self.rt)
            self._display(nearest, fxaa)
        finally:
            self.rt = source

    def _display(self, nearest, fxaa):
        bloom = self._bloom()
        flt = rl.TEXTURE_FILTER_POINT if nearest else rl.TEXTURE_FILTER_BILINEAR
        rl.set_texture_filter(self.rt.texture, flt)
        rl.clear_background(rl.BLACK)
        if self.shift is not None and vw > 2 * MARGIN and vh > 2 * MARGIN:     # one buffer pixel is cut off all round, the shift moves the window over it
            sx, sy = self.shift
            src = rl.Rectangle(MARGIN - sx, MARGIN + sy, vw - 2 * MARGIN, -(vh - 2 * MARGIN))
        else:
            src = rl.Rectangle(0, 0, self.rt.texture.width, -self.rt.texture.height)
        dst = rl.Rectangle(*self.dest)
        dof = self.dof if self.depth and not self.soft_focus else None
        if dof:
            gam = float(getattr(self, "dof_g", 1.0))
            keep = float(getattr(self, "dof_keep", 1.0))
            tf = max(0.0, min(1.0, dof[1] / max(dof[3], 1e-3))) ** gam
            self._u_v2[0], self._u_v2[1] = 1.0 / vw, 1.0 / vh
            self._u_v4[0], self._u_v4[1], self._u_v4[2], self._u_v4[3] = dof[0], dof[1], dof[2], dof[3]
            self._dof_curve[0], self._dof_curve[1], self._dof_curve[2] = tf, 1.0 / max(1.0 - tf, 1e-3), 1.0 / max(tf, 1e-3)
            depth_tex = rl.Texture(self.depth, self.rt.texture.width, self.rt.texture.height, 1, 19)
            if vw >= 1920 and vh >= 1080:
                if self.dof_rt is None:
                    self.dof_rt = _color_target(vw // 2, vh // 2, hdr=False)
                    rl.set_texture_filter(self.dof_rt.texture, rl.TEXTURE_FILTER_BILINEAR)
                    rl.set_texture_wrap(self.dof_rt.texture, rl.TEXTURE_WRAP_CLAMP)
                if self.dhsh is None:
                    self.dhsh = rl.load_shader_from_memory(self._VS, DOF_HALF_FS)
                    self.dhloc = {k: rl.get_shader_location(self.dhsh, k) for k in ("px", "dof", "dof_t", "gam", "keep", "texture1")}
                    self.dcsh = rl.load_shader_from_memory(self._VS, DOF_COMP_FS)
                    self.dcloc = {k: rl.get_shader_location(self.dcsh, k) for k in ("px", "dof", "dof_t", "aa", "gam", "keep", "darkK", "texture1", "texture2")}
                # Pass 1: half-resolution rotated bokeh gather (4x fewer pixels at 1080p/4K)
                hsh, hloc = self.dhsh, self.dhloc
                rl.set_shader_value(hsh, hloc["px"], self._u_v2, rl.SHADER_UNIFORM_VEC2)
                rl.set_shader_value(hsh, hloc["dof"], self._u_v4, rl.SHADER_UNIFORM_VEC4)
                rl.set_shader_value(hsh, hloc["dof_t"], self._dof_curve, rl.SHADER_UNIFORM_VEC4)
                self._u_f[0] = gam
                rl.set_shader_value(hsh, hloc["gam"], self._u_f, rl.SHADER_UNIFORM_FLOAT)
                self._u_f[0] = keep
                rl.set_shader_value(hsh, hloc["keep"], self._u_f, rl.SHADER_UNIFORM_FLOAT)
                rl.begin_texture_mode(self.dof_rt)
                rl.rl_disable_color_blend()      # alpha is the blur weight: blended, the old frames stayed as a ghost picture just beyond the focus
                rl.begin_shader_mode(hsh)
                rl.set_shader_value_texture(hsh, hloc["texture1"], depth_tex)
                rl.draw_texture_pro(self.rt.texture, rl.Rectangle(0, 0, vw, -vh),
                                    rl.Rectangle(0, 0, self.dof_rt.texture.width, self.dof_rt.texture.height),
                                    rl.Vector2(0, 0), 0.0, rl.WHITE)
                rl.end_shader_mode()
                rl.rl_enable_color_blend()
                rl.end_texture_mode()
                # Pass 2: full-resolution sharp + FXAA + half-res bokeh composite
                rl.clear_background(rl.BLACK)
                csh, cloc = self.dcsh, self.dcloc
                rl.set_shader_value(csh, cloc["px"], self._u_v2, rl.SHADER_UNIFORM_VEC2)
                rl.set_shader_value(csh, cloc["dof"], self._u_v4, rl.SHADER_UNIFORM_VEC4)
                rl.set_shader_value(csh, cloc["dof_t"], self._dof_curve, rl.SHADER_UNIFORM_VEC4)
                self._u_f[0] = gam
                rl.set_shader_value(csh, cloc["gam"], self._u_f, rl.SHADER_UNIFORM_FLOAT)
                self._u_f[0] = keep
                rl.set_shader_value(csh, cloc["keep"], self._u_f, rl.SHADER_UNIFORM_FLOAT)
                self._u_f[0] = 1.0 if fxaa else 0.0
                rl.set_shader_value(csh, cloc["aa"], self._u_f, rl.SHADER_UNIFORM_FLOAT)
                self._u_f[0] = self.dark
                rl.set_shader_value(csh, cloc["darkK"], self._u_f, rl.SHADER_UNIFORM_FLOAT)
                rl.begin_shader_mode(csh)
                rl.set_shader_value_texture(csh, cloc["texture1"], depth_tex)
                rl.set_shader_value_texture(csh, cloc["texture2"], self.dof_rt.texture)
                self._bind_bloom(csh, bloom)
            else:
                if self.dsh is None:
                    self.dsh = rl.load_shader_from_memory(self._VS, DOF_FS)
                    self.dloc = {k: rl.get_shader_location(self.dsh, k) for k in ("px", "dof", "dof_t", "aa", "gam", "keep", "darkK", "texture1")}
                sh = self.dsh
                rl.set_shader_value(sh, self.dloc["px"], self._u_v2, rl.SHADER_UNIFORM_VEC2)
                rl.set_shader_value(sh, self.dloc["dof"], self._u_v4, rl.SHADER_UNIFORM_VEC4)
                rl.set_shader_value(sh, self.dloc["dof_t"], self._dof_curve, rl.SHADER_UNIFORM_VEC4)
                self._u_f[0] = gam
                rl.set_shader_value(sh, self.dloc["gam"], self._u_f, rl.SHADER_UNIFORM_FLOAT)
                self._u_f[0] = keep
                rl.set_shader_value(sh, self.dloc["keep"], self._u_f, rl.SHADER_UNIFORM_FLOAT)
                self._u_f[0] = 1.0 if fxaa else 0.0
                rl.set_shader_value(sh, self.dloc["aa"], self._u_f, rl.SHADER_UNIFORM_FLOAT)
                self._u_f[0] = self.dark
                rl.set_shader_value(sh, self.dloc["darkK"], self._u_f, rl.SHADER_UNIFORM_FLOAT)
                rl.begin_shader_mode(sh)
                rl.set_shader_value_texture(sh, self.dloc["texture1"], depth_tex)
                self._bind_bloom(sh, bloom)
        else:
            sh = self._shader()
            self._u_v2[0], self._u_v2[1] = 1.0 / vw, 1.0 / vh
            rl.set_shader_value(sh, self.loc, self._u_v2, rl.SHADER_UNIFORM_VEC2)
            self._u_f[0] = -1.0 if self.soft_focus else float(fxaa)
            rl.set_shader_value(sh, self.loc_aa, self._u_f, rl.SHADER_UNIFORM_FLOAT)
            self._u_f[0] = self.dark
            rl.set_shader_value(sh, self.loc_dk, self._u_f, rl.SHADER_UNIFORM_FLOAT)
            rl.begin_shader_mode(sh)
            self._bind_bloom(sh, bloom)
        rl.draw_texture_pro(self.rt.texture, src, dst, rl.Vector2(0, 0), 0.0, rl.WHITE)
        rl.end_shader_mode()
        if self.stage == 1:
            rl.set_texture_filter(self.ui.texture, flt)
            rl.begin_blend_mode(rl.BLEND_ALPHA_PREMULTIPLY)
            rl.draw_texture_pro(self.ui.texture, rl.Rectangle(0, 0, vw, -vh), dst, rl.Vector2(0, 0), 0.0, rl.WHITE)
            rl.end_blend_mode()
