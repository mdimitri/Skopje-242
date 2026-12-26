"""Static street and roof sky visibility at three elevations, in world metres."""
import numpy as np
from PIL import Image, ImageDraw

SIZE = 800
PLANES = 3
HEIGHTS = (2., 12., 36.)


def inputs(world):
    # Square cells keep diagonal and cardinal ray lengths in the same units.
    pitch = max(4., 2.*max(world.hx,world.hy)/(SIZE-2))
    axis = (np.arange(SIZE)-(SIZE-1)*.5)*pitch
    terrain = np.empty((SIZE,SIZE),np.float32)
    for i in range(0,SIZE,32):
        x,z = np.meshgrid(axis,axis[i:i+32])
        terrain[i:i+32] = world.th_v(x.ravel(),z.ravel()).reshape(x.shape)
    image = Image.new("F",(SIZE,SIZE))
    draw = ImageDraw.Draw(image)
    for building in sorted(world.buildings,key=lambda b:b["h"]):
        ring = [(x/pitch+(SIZE-1)*.5,z/pitch+(SIZE-1)*.5) for x,z in building["ring"]]
        if len(ring)>=3:
            draw.polygon(ring,fill=float(building["h"]))
    obstacles = terrain+np.asarray(image)
    # Broad secondary street glow only. The direct lamp and its shadow
    # remain in the material pass. Reject light travelling through roofs.
    from scipy.ndimage import gaussian_filter
    bulbs = np.zeros_like(terrain)
    hidden = {tuple(p[:2]) for p in getattr(world,"broken",()) if p[4]=="hidden"}
    for lamp in getattr(world,"lamps",()):
        x,z = lamp[:2]
        i,j = round(x/pitch+(SIZE-1)*.5),round(z/pitch+(SIZE-1)*.5)
        if 0<=i<SIZE and 0<=j<SIZE and (x,z) not in hidden:
            bulbs[j,i] += 1.
    sigma = max(1.,9./pitch)
    glow = gaussian_filter(bulbs,sigma)*sigma**2*5.
    return terrain, obstacles, glow, pitch


def bake(world):
    return project(*inputs(world))


def project(terrain, obstacles, glow, pitch):
    # Project the visible sky onto the nine real order-2 spherical harmonic
    # components in Cartesian form. Each elevation uses three RGBA planes.
    result = np.zeros((PLANES,len(HEIGHTS),SIZE,SIZE,4),np.float32)
    first, second, cross = result
    first[...,3] = terrain
    for dx,dz in ((1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1)):
        distance = np.hypot(dx,dz)
        slope = np.zeros((len(HEIGHTS),SIZE,SIZE),np.float32)
        for k in (1,2,3,5,8,13):
            h = np.roll(obstacles,(-k*dz,-k*dx),axis=(0,1))-terrain
            if dx>0:
                h[:, -k:] = 0
            elif dx<0:
                h[:, :k] = 0
            if dz>0:
                h[-k:] = 0
            elif dz<0:
                h[:k] = 0
            inv = float(1./(k*pitch*distance))
            for i,height in enumerate(HEIGHTS):
                np.maximum(slope[i],(h-height)*inv,out=slope[i])
        # Analytic elevation integral of the clamped cosine projected to
        # bands 0..2: 3/32 + t/2 + 15*t²/32, t = dot(normal,sky direction).
        c = 1./np.sqrt(1.+slope*slope)
        u = slope*c
        horiz = .5*(np.arccos(u)-u*c)
        yy = (1.-u**3)/3.
        rr = 1.-u-yy
        hx,hz = float(dx/distance),float(dz/distance)
        # One azimuth bin covers pi/4, normalised by pi. Eliminate ny².
        first[...,0] += .25*(.09375*(1.-u)+.25*c*c+.46875*yy)
        first[...,1] += .125*horiz*hx
        first[...,2] += .125*horiz*hz
        second[...,0] += .0625*c*c
        second[...,1] += .1171875*(rr*hx*hx-yy)
        second[...,2] += .1171875*(rr*hz*hz-yy)
        second[...,3] += .234375*rr*hx*hz
        cross[...,0] += .078125*c**3*hx
        cross[...,1] += .078125*c**3*hz
    for i,height in enumerate(HEIGHTS):
        cross[i,...,2] = np.minimum(glow,1.)*np.exp(-abs(height-4.)/13.)*(obstacles<=terrain+height)
    return result.astype(np.float16).reshape(-1,SIZE,4), pitch


def project_gpu(texture, terrain, obstacles, glow, pitch):
    """Write all nine sky planes straight to the reflection atlas on the GL thread."""
    import ctypes as c
    from .native import I, U, P, gl, buffer, delete
    from .submission import compile_kernel, SSBO

    dispatch = gl("glDispatchCompute", None, U, U, U)
    barrier = gl("glMemoryBarrier", None, U)
    bind = gl("glBindImageTexture", None, U, U, I, c.c_ubyte, I, U, U)
    base = gl("glBindBufferBase", None, U, U, U)
    use = gl("glUseProgram", None, U)
    cells = np.empty((SIZE, SIZE, 4), np.float32)
    # Image stores can truncate floats. Preserve the CPU atlas's round-to-nearest heights.
    cells[...,0], cells[...,1], cells[...,2], cells[...,3] = terrain, obstacles, glow, terrain.astype(np.float16)
    program = compile_kernel(name="sky_bake.comp")
    handle = 0
    previous = I()
    gl("glGetIntegerv", None, U, P)(0x8B8D, c.byref(previous))
    try:
        handle = buffer(SSBO, cells.nbytes, cells.ctypes.data, 0x88E4)
        base(SSBO, 0, handle)
        bind(0, texture.id, 0, 0, 0, 0x88B9, 0x881A)  # write-only RGBA16F
        use(program)
        location = gl("glGetUniformLocation", I, U, c.c_char_p)(program, b"pitch")
        gl("glUniform1f", None, I, c.c_float)(location, pitch)
        dispatch(SIZE//8, SIZE//8, len(HEIGHTS))
        barrier(0x0008 | 0x0400 | 0x0100)  # texture fetch, framebuffer, texture updates
        error = gl("glGetError", U)()
        if error:
            raise RuntimeError(f"sky compute GL error {error:#x}")
    finally:
        use(previous.value)
        bind(0, 0, 0, 0, 0, 0x88B9, 0x881A)
        base(SSBO, 0, 0)
        delete(handle)
        gl("glDeleteProgram", None, U)(program)
