"""Static street and roof sky visibility at three elevations, in world metres."""
import numpy as np
from PIL import Image, ImageDraw

SIZE = 960
HEIGHTS = (2., 12., 36.)


def bake(world):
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
    # Sky visibility over a Lambertian horizontal hemisphere is cos²(horizon elevation).
    # Retain the first horizontal moment for wall-facing gradients.
    result = np.zeros((len(HEIGHTS),SIZE,SIZE,4),np.float32)
    result[:,:,:,3] = terrain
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
        weight = .125/(1.+slope*slope)
        result[:,:,:,0] += weight
        result[:,:,:,1] += weight*float(dx/distance)
        result[:,:,:,2] += weight*float(dz/distance)
    return result.astype(np.float16).reshape(-1,SIZE,4), pitch
