"""CPU-only skyline geometry. Spawned workers need no renderer or graphics context."""
import math
import numpy as np
import treegen

WALLS = np.array([(214, 204, 186), (226, 220, 206), (196, 186, 170), (232, 214, 190), (186, 184, 180), (210, 196, 172)], np.float32)
ROOFS = np.array([(150, 148, 146), (168, 92, 70), (128, 128, 130), (176, 170, 160)], np.float32)


# Base walls and roofs from the bmesh stage, before relief, fixtures and
# clutter. There are far fewer corners here than in the general solid stream.
SHELL_MATS = (0,1,2,4,5,7,8,9,10,11)


def shells(world, key, ids):
    """Reuse an actual shell only when its footprint identifies one owner."""
    ch = world.chunks.get(key,{})
    records = ch.get("lod",())
    if not records:
        return None,ids
    owners = {}
    for i in ids:
        box = tuple(round(float(v),2) for v in world.buildings[i]["bb"])
        owners[box] = i if box not in owners else None
    used, parts, streams = set(), [], {}
    for _,_,spans in records:
        runs = [(m,s,s+n) for m,s,n in spans if m in SHELL_MATS and n]
        if not any(m==2 for m,_,_ in runs):
            continue
        walls = []
        for m,a,b in runs:
            if m not in streams:
                streams[m] = world.mesh_arrays(*ch["m"][m])
            if m!=2:
                walls.append(streams[m][0][a:b])
        if not walls:
            continue
        p = walls[0] if len(walls)==1 else np.concatenate(walls)
        x,_,z = p.min(axis=0)
        X,_,Z = p.max(axis=0)
        i = owners.get(tuple(round(float(v),2) for v in (x,z,X,Z)))
        if i is None or i in used:
            continue
        used.add(i)
        for m,a,b in runs:
            pos,uv,col = streams[m]
            rgba = col[a:b].copy()
            rgba[:,3] = 255-m
            parts.append((pos[a:b],uv[a:b],rgba))
    if not parts:
        return None,ids
    return tuple(np.concatenate(group) for group in zip(*parts)),[i for i in ids if i not in used]


def region(chunks, sun):
    return [(key, mesh(rows, sun)) for key, rows in chunks]


def mesh(buildings, sun):
    tris, cols, uvs = [], [], []
    PL = (0.08, 0.06)                                    # a plain patch of facade texture A (above the windows): roofs, trees
    for b, g in buildings:
        ring = b["ring"]
        x0, y0, _, _ = b["bb"]
        top = g + b["h"]
        hsh = (int(x0 * 7.1) ^ int(y0 * 3.3)) & 1023
        wc, rc = WALLS[hsh % len(WALLS)], ROOFS[(hsh // 7) % len(ROOFS)]
        m = len(ring)
        for j in range(m):
            (ax, ay), (bx, by) = ring[j], ring[(j + 1) % m]
            p0, p1, p2, p3 = (ax, g - 0.5, ay), (bx, g - 0.5, by), (bx, top, by), (ax, top, ay)
            tris += [(p0, p1, p2), (p0, p2, p3)]
            cols += [wc, wc]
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
    if not tris:
        return None
    t = np.asarray(tris, np.float32).reshape(-1, 3, 3)
    cols, uvs = np.asarray(cols, np.float32).reshape(-1, 3), np.asarray(uvs, np.float32).reshape(-1, 3, 2)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    n *= np.where(n[:, 1:2] < -0.2, -1.0, 1.0)            # roofs / tree faces lit from above whichever way they wind
    c = cols * np.clip(0.62 + 0.45 * np.abs(n @ sun), 0, 1.15)[:, None]

    rgba = np.full((len(t) * 3, 4), 255, np.uint8)
    rgba[:, :3] = np.clip(np.repeat(c, 3, 0), 0, 255)
    return t.reshape(-1, 3), uvs.reshape(-1, 2), rgba


def forest(first, sites, h, shapes):
    instances = np.empty((len(sites),9),np.float32)
    for i,(a,b,radius,kind) in enumerate(sites.tolist()):
        sp,v,yaw,scale,tint = treegen.pick(a,b,radius,kind)
        width,height,column,row = shapes[sp,v] if shapes else treegen.silhouette(sp,v)
        if sp == "bush":
            u,v0 = treegen.far_uv(column,row)
            yaw = -1.
        else:
            u,v0 = treegen.capture_uv(column,row)
        instances[i] = a,h[i],b,width*scale,height*scale,u,v0,tint,yaw
    return first, instances
