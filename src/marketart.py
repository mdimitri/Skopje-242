"""Close counter dressing. One shared mesh per stock pattern, local front at -Z."""
import math
import random

import numpy as np

LEAF, CREAM, INK = (55,117,43), (248,231,184), (35,39,42)
WOOD, STEEL = (167,103,54), (182,190,189)
STOCK = ((214,41,23),(126,178,42),(247,135,18),(85,40,89),(246,203,51),(44,128,63))
CLOTH = ((157,38,33),(40,107,94),(33,68,124),(191,113,29),(90,49,81))


def shapes():
    cube = np.array([(x,y,z) for x in (-.5,.5) for y in (-.5,.5) for z in (-.5,.5)])
    sides = np.array([[0,1,3,2],[4,6,7,5],[0,4,5,1],[2,3,7,6],[0,2,6,4],[1,5,7,3]])
    lon,lat = np.meshgrid(np.arange(10)*math.tau/10,np.linspace(-math.pi/2,math.pi/2,7))
    sphere = np.stack((np.cos(lat)*np.cos(lon),np.sin(lat),np.cos(lat)*np.sin(lon)),axis=-1)*.5
    i,j = np.indices((6,10))
    p,q = i*10+j,i*10+(j+1)%10
    tiles = np.stack((p,p+10,q+10,q),axis=-1).reshape(-1,4)
    def triangles(points,faces):
        a = points[faces[:,[0,1,2,0,2,3]]].reshape(-1,3,3)
        normal = np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0])
        return a[np.linalg.norm(normal,axis=1)>1e-6].reshape(-1,3).astype(np.float32)
    return triangles(cube,sides),triangles(sphere.reshape(-1,3),tiles)


BOX, ROUND = shapes()


# Keep silhouettes and colours at a distance without submitting hundreds of tiny spheres.
OCT = np.array([[(sx,0,0),(0,sy,0),(0,0,sz)][::sx*sy*sz]
                for sx in (-1,1) for sy in (-1,1) for sz in (-1,1)],np.float32).reshape(-1,3)*.52


def counter(pattern, distant=False):
    rng = random.Random(pattern)
    pieces = []
    def part(x,y,z,w,h,d,rgb,shape=BOX,tilt=0):
        if distant and shape is ROUND:
            shape = OCT
        points = shape * np.array([w,h,d],np.float32)
        if tilt:
            c,s = math.cos(tilt),math.sin(tilt)
            points[:,:2] = points[:,:2] @ np.array([[c,s],[-s,c]])
        points += (x,y,z)
        pieces.append((points,rgb))

    # Raised timber duckboard gives vendors a clear view over the fruit.
    for j in (-1,1):
        part(j*.35,.055,.8,.084,.185,.64,WOOD)
    for j in range(5):
        part(0,.17,.55+j*.126,1.08,.06,.12,WOOD)
    fabric = CLOTH[pattern%5]
    # Striped fabric, fringe and the timber lips on both sides of the packing board.
    part(0,.64,-.484,2.44,.45,.016,fabric)
    for i in range(-12,13):
        part(i*.096,.64,-.496,.014 if i%3 else .039,.45,.008,CREAM)
        part(i*.096,.394,-.49,.045,.06+rng.random()*.045,.015,fabric)
    for j in (() if pattern==24 else (-1,1)):
        u = j*.76
        crop = (pattern*5+j*7+pattern//3)%6
        for h in (1.01,1.095,1.16):
            part(u,h,-.365,.734,.051,.035,WOOD)
        for side in (-1,1):
            part(u+side*.334,1.08,-.385,.045,.235,.026,CREAM)
        # Mounded fruit, striped aubergines, cucumbers, citrus and stemmed apples.
        for layer,n in enumerate((4,3,2)):
            for ix in range(n):
                for iz in range(n):
                    x = u+(ix-(n-1)/2)*.155+rng.uniform(-.014,.014)
                    z = (iz-(n-1)/2)*.146+rng.uniform(-.012,.012)
                    h = 1.115+layer*.094+rng.uniform(-.013,.013)
                    col = tuple(min(255,max(0,k+rng.randint(-16,16))) for k in STOCK[crop])
                    tilt = rng.uniform(-.26,.26)
                    if crop in (3,5):
                        part(x,h,z,.112,.12,.23,col,ROUND,tilt)
                        part(x,h+.027,z-.106,.063,.071,.055,LEAF,ROUND)
                    else:
                        part(x,h,z,.157,.128 if crop==0 else .153,.146,col,ROUND,tilt)
                        if crop in (0,1):
                            part(x,h+.075,z,.014,.046,.014,WOOD,BOX,tilt)
                            part(x+.024,h+.079,z,.078,.018,.036,LEAF,ROUND,.34)
        # Chalk price boards on sticks.
        part(u,1.25,-.35,.02,.36,.02,WOOD)
        part(u,1.43,-.35,.286,.166,.019,INK)
        for index,digit in enumerate(str(10*(2+(pattern+j)%8))):
            for k in ("abcdef","bc","abged","abgcd","fgbc","afgcd","afgcde","abc","abcdefg","abcdfg")[int(digit)]:
                q = "abcdefg".index(k)
                part(u+(.055 if index==0 else -.055)+(0,-.038,-.038,0,.038,.038,0)[q],
                     1.43+(.056,.028,-.028,-.056,-.028,.028,0)[q],-.366,
                     .077 if q%3==0 else .012,.012 if q%3==0 else .056,.01,CREAM)

    # Work shelf behind the crates, smaller than the space between the sellers.
    side = -1 if pattern%2 else 1
    x = side*.84
    part(x,1.19,.33,.56,.05,.32,WOOD)
    for j in (-1,1):
        part(x+.24*j,1.02,.435,.048,.33,.04,STEEL)
    if pattern==24:
        pass
    elif pattern%3==0:
        part(x,1.29,.31,.45,.16,.3,fabric)
        part(x,1.55,.29,.357,.357,.086,STEEL,ROUND)
        part(x,1.55,.246,.312,.312,.025,CREAM,ROUND)
        for i in range(13):
            a = (i-6)*.36
            part(x+.132*math.sin(a),1.55+.132*math.cos(a),.229,.01,.025,.01,INK,BOX,-a)
        part(x+.036,1.587,.217,.015,.15,.015,(191,31,22),BOX,-.77)
        part(x,1.75,.3,.49,.055,.32,STEEL)
    elif pattern%3==1:
        for i in range(4):
            h = rng.uniform(.19,.29)
            part(x+i*.12-.18,1.22+h/2,.32,.107,h,.11,(185,67+21*i,27),ROUND)
            part(x+i*.12-.18,1.22+h,.32,.101,.027,.1,CREAM)
            part(x+i*.12-.18,1.22+h/2,.264,.07,.07,.008,CREAM)
    else:
        part(x,1.32,.31,.41,.19,.27,STEEL)
        part(x,1.34,.168,.34,.1,.02,INK)
        for i in range(6):
            part(x+(i-2.5)*.045,1.34,.155,.019,.045,.01,(107,246,146))
        part(x,1.44,.31,.46,.046,.31,INK)

    if pattern<12:
        # A rail, vendor bags, hanging garlic braids or pepper strings.
        part(0,2.46,.06,2.54,.038,.038,STEEL)
        for i in (-1,1):
            part(i*1.24,1.66,.06,.034,1.62,.034,STEEL)
        for i in range(2+pattern%3):
            u = -side*(.56+.165*i)
            part(u,2.25,.06,.009,.42,.009,WOOD)
            for k in range(6):
                hot = pattern%2
                part(u+(-1)**k*.032,2.34-.066*k,.06,.077,.172 if hot else .093,.076,
                     (182+8*k,36,16) if hot else CREAM,ROUND,(-1)**k*.48)
        for i in range(3):
            part(side*1.12,2.21+i*.02,.055+i*.014,.22,.33,.012,(232,213-12*i,164),BOX,.1*i)
            for m in (-1,1):
                part(side*1.12+.071*m,2.41,.05,.033,.125,.02,CREAM)

    pos = np.concatenate([p for p,_ in pieces])
    rgb = np.repeat(np.array([c for _,c in pieces],np.float32),[len(p) for p,_ in pieces],0)
    tri = pos.reshape(-1,3,3)
    normals = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    normals /= np.linalg.norm(normals,axis=1)[:,None]

    colors = np.full((len(pos),4),255,np.uint8)
    colors[:,:3] = np.clip(rgb,0,255)
    return pos,np.zeros((len(pos),2),np.float32),colors,np.repeat(normals,3,axis=0)


def row_bays(world, row, cache):
    if row not in cache:
        import pyray as rl
        import raylib as RL
        x,z,a,n,small = world.market_rows[row]
        bays = cache[row] = []
        produce = world.market_types[row] not in ("flowers","carsija")
        c,s = math.cos(a),math.sin(a)
        for side in ((1,) if small else (-1,1)):
            v = .54 if small else side*2.08
            angle = -math.degrees(a+(math.pi if side<0 else 0))
            # Match DrawModelEx's float degree conversion at the opaque/fade handoff.
            rotation = RL.MatrixRotate(rl.Vector3(0,1,0), np.float32(angle)*np.float32(math.pi/180))
            for i in range(n):
                u = (2*i+1-n)*1.3
                xx,zz = x+c*u-s*v,z+s*u+c*v
                y = world.th(xx,zz)+.1
                pattern = (round(xx*7)+round(zz*13)+i*5)%12
                transform = RL.MatrixMultiply(rotation,RL.MatrixTranslate(xx,y,zz))
                bays.append((pattern+12*small if produce else 24,xx,y,zz,angle,rl.Vector3(xx,y,zz),transform))
    return cache[row]


def nearby(world, px, pz, radius, cache):
    # Row positions, board heights and stock are fixed by the installed market.
    # Cache only rows reached by this camera. The fade and visibility stay live.
    for row,(x,z,a,n,small) in enumerate(world.market_rows):
        if (x-px)**2+(z-pz)**2>(radius+n*1.3+3)**2:
            continue
        for bay in row_bays(world,row,cache):
            if (bay[1]-px)**2+(bay[3]-pz)**2<radius**2:
                yield bay


def draw(renderer):
    import gl3d
    import pyray as rl
    import modelpool
    import raylib as RL
    from frame_native import driver
    fr = renderer.frustum
    px,py,pz = fr.p
    models = renderer.market_models
    scale = min(1.7,max(.65,fr.lod_fpx/935.))
    # Warm the shared meshes before the first visible bay, even when approaching backwards.
    built = 0
    up,unit = rl.Vector3(0,1,0),rl.Vector3(1,1,1)
    for pattern,x,y,z,angle,pos,transform in nearby(renderer.w,px,pz,68*scale,renderer.market_rows):
        distance = math.hypot(x-px,z-pz,y+1.4-py)/scale
        if distance >= 68:
            continue
        key = (pattern,distance>22)
        for variant in ((key,(pattern,False)) if 22<distance<36 else (key,)):
            if variant in models:
                continue
            job = ("counter",)+variant
            if modelpool._EX is not None and job not in renderer.mb.failed:
                renderer._want_model(job,job)
            elif built<2:
                models[variant] = gl3d.object_detail(gl3d.make_model(*counter(*variant)), "cloth", pattern)
                built += 1
        if key not in models:
            key = (pattern,not key[1])
        if distance>=51 or key not in models or not fr.sphere(x,y+1.4,z,2.):
            continue
        fade = min(1.,(51-distance)/15)
        tint = rl.WHITE if fade==1. else rl.Color(255,255,255,int(255*fade*fade*(3-2*fade)))
        scene = gl3d.geometry.ACTIVE
        if fade == 1.:
            model = models[key]
            if driver:
                driver.actor(model.meshes[0],model.materials[0],transform)
                continue
            if scene is not None:
                vao = model.meshes[0].vaoId
                if vao in scene.live:
                    if scene.submit(scene.live[vao],model.materials[0],transform):
                        continue
                else:
                    scene.request(vao)
        RL.DrawModelEx(models[key],pos,up,angle,unit,tint)
