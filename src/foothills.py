"""Coarse terrain joining the playable city to the distant mountain sky."""
import os
import numpy as np
import gl3d

HEIGHTS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "sky", "foothills.npz")


def _axis(inner):
    outer = np.r_[np.arange(inner[-1]+80, 8001, 80),np.arange(8160,16001,160)]
    return np.r_[-outer[::-1], inner, outer]


def _summit(world):
    # Low-detail proxies at the mapped footprints, replaced by local detail on approach.
    points, colors = [], []
    def block(width, bottom, top, rgb):
        r = width/2
        corners = [(x+dx*r, z+dz*r) for dx,dz in ((1,1),(-1,1),(-1,-1),(1,-1))]
        for i in range(4):
            a,b = corners[i-1],corners[i]
            for u,v in ((a,bottom),(b,bottom),(b,top),(a,bottom),(b,top),(a,top)):
                points.append((u[0],base+v,u[1]))
                colors.append((*rgb,192))
    dark = (51,58,65)
    for x,z,tower in ((-2512,3532,True),(-2780,3586,False)):
        base = world.ground_y(x,z)-4
        if tower:
            block(10,-30,114,(147,144,141))
            for y,w in ((70,26),(81,32),(91,31),(104,24),(113,19)):
                block(w,y-3,y+1,dark)
            block(4,114,141,dark)
            block(2,141,155,(150,65,56))
        else:
            block(8,-30,66,dark)
            for i in (-1,1):
                x += i*13
                block(16,42,50,dark)
                x -= i*13
    return np.array(points),np.array(colors)


def blocks_sun(world, eye, dx, dy, dz, flight):
    """Continue the cockpit visibility ray across the rendered foothill triangles."""
    terrain = getattr(world, "sky_terrain", None)
    if terrain is None or dy <= 0. or dy > .4:
        return False
    xs, zs, heights = terrain
    distance = np.arange(768., min(28000., (2500.-eye.y)/dy), 20.)
    x, z = eye.x+dx*distance, eye.z+dz*distance
    inside = (abs(x)<16000.) & (abs(z)<16000.)
    x, z, distance = x[inside], z[inside], distance[inside]
    i, j = xs.searchsorted(x)-1, zs.searchsorted(z)-1
    u, v = (x-xs[i])/(xs[i+1]-xs[i]), (z-zs[j])/(zs[j+1]-zs[j])
    h = (heights[j,i]*(1-np.maximum(u,v)) + heights[j+1,i+1]*np.minimum(u,v)
         + heights[j,i+1]*np.maximum(u-v,0) + heights[j+1,i]*np.maximum(v-u,0))
    near, far = (4700.,7300.) if flight else (1800.,4200.)
    t = np.clip((distance*np.hypot(dx,dz)-near)/(far-near),0.,1.)
    return np.any(h*(1+.25*t*t*(3-2*t)) >= eye.y+dy*distance)


def build(world, X, Z, low):
    if (world.hx,world.hy)!=(6000,4000) or not world.hilly or not os.path.isfile(HEIGHTS):
        return None
    x,z = np.meshgrid(_axis(X),_axis(Z))
    with np.load(HEIGHTS) as data:
        grid = data['height']*.25
        # The city posts are 40 m apart, the regional grid is 80 m.
        def sample(a):
            f = a/80+200
            i = np.minimum(f.astype(int),399)
            return i,f-i
        i,u = sample(x)
        j,v = sample(z)
        h = ((1-v)*((1-u)*grid[j,i]+u*grid[j,i+1])+
             v*((1-u)*grid[j+1,i]+u*grid[j+1,i+1]))
    city = (abs(x)<=world.hx)&(abs(z)<=world.hy)
    h[city] = low.ravel()
    world.sky_terrain = (x[0], z[:,0], h)
    # Smooth per-vertex normals in RGB keep low-resolution slopes from looking faceted.
    dz,dx = np.gradient(h,z[:,0],x[0])
    normals = np.stack((-dx,np.ones_like(h),-dz),-1).reshape(-1,3)
    normals /= np.linalg.norm(normals,axis=1,keepdims=True)
    rgba = np.full((len(normals),4),255,np.uint8)
    rgba[:,:3] = np.round((normals+1)*127.5)
    pos = np.stack((x,h,z),-1).reshape(-1,3)
    uv = np.stack((.5+x/(2*world.hx),.5+z/(2*world.hy)),-1).reshape(-1,2)
    n = x.shape[1]
    i = np.arange(x.size).reshape(x.shape)[:-1,:-1].ravel()
    idx = (i[:,None]+[0,1,n+1,0,n+1,n]).ravel()
    summit,colors = _summit(world)
    return gl3d.make_model(np.vstack((pos[idx],summit)),np.vstack((uv[idx],np.zeros((len(summit),2)))),
                           np.vstack((rgba[idx],colors)))
