"""Hand-scale free-roam tools. Local +X points along the line of sight."""
import math
import numpy as np

BLACK, RUBBER, SILVER = (31, 40, 52), (61, 75, 88), (183, 199, 205)
GOLD, RED, BLUE = (247, 171, 37), (211, 52, 48), (66, 186, 218)
GLASS, WHITE = (44, 104, 151), (247, 242, 219)


def mesh(key):
    faces, colors = [], []

    def face(a, b, c, color):
        faces.extend((a, b, c))
        colors.extend([color]*3)

    def tube(start, end, radius, color, tip=None, sides=12):
        a, b = np.array(start), np.array(end)
        axis = b-a
        u = np.cross(axis, (0,0,1) if abs(axis[2]) < .9*np.linalg.norm(axis) else (0,1,0))
        u /= np.linalg.norm(u)
        v = np.cross(axis, u)
        v /= np.linalg.norm(v)
        rim = [math.cos(i*math.tau/sides)*u + math.sin(i*math.tau/sides)*v for i in range(sides)]
        left = [a + radius*d for d in rim]
        right = [b + (radius if tip is None else tip)*d for d in rim]
        for j in range(sides):
            i = j-1
            face(a, left[j], left[i], color)
            face(b, right[i], right[j], color)
            face(left[i], left[j], right[j], color)
            face(left[i], right[j], right[i], color)

    def box(x,y,z,w,h,d,color):
        for i in range(3):
            a,b,c = np.roll(np.diag([w,h,d])*.5,i,axis=0)
            for s in (-1,1):
                m = (x,y,z) + a*s
                face(m-b-c, m+b*s-c*s, m+b+c, color)
                face(m-b-c, m+b+c, m-b*s+c*s, color)

    def barrel(x, length, radius, col, y=.025, z=0., tip=None):
        tube((x,y,z),(x+length,y,z),radius,col,tip)

    if key == "camera":
        box(0,.044,0,.068,.106,.174,BLACK)
        box(0,.092,0,.075,.016,.178,SILVER)
        box(0,.107,0,.06,.025,.06,BLACK)
        box(-.036,.045,0,.005,.061,.099,GLASS)
        for x,r,c in ((.032,.053,RUBBER),(.058,.055,BLACK),(.084,.052,SILVER),(.11,.055,BLACK)):
            barrel(x,.026,r,c,.045)
        barrel(.136,.003,.045,GLASS,.045)
        barrel(.139,.002,.025,BLUE,.045)
        tube((0.,.10,.06),(0.,.112,.06),.012,RED)
    elif key == "binoculars":
        for z in (-.049,.049):
            for x,r,c in ((-.056,.031,BLACK),(-.012,.037,RUBBER),(.032,.042,BLACK),(.076,.046,RUBBER)):
                barrel(x,.044,r,c,z=z)
            barrel(.12,.004,.038,GLASS,z=z)
            barrel(.124,.002,.027,BLUE,z=z)
        barrel(-.025,.082,.021,GOLD)
        box(.03,.022,0,.036,.023,.1,BLACK)
    elif key == "torch":
        barrel(-.08,.21,.03,BLACK)
        for i in range(6):
            barrel(-.07+i*.024,.009,.032,RUBBER)
        barrel(.105,.066,.032,GOLD,tip=.058)
        barrel(.171,.025,.059,BLACK)
        barrel(.196,.004,.05,WHITE)
        box(.057,.058,0,.029,.012,.02,RED)
    elif key == "recorder":
        box(0,.025,0,.048,.161,.083,RUBBER)
        box(-.025,.048,0,.004,.042,.062,BLUE)
        barrel(-.029,.006,.014,RED,-.003)
        for s in (-1,1):
            tube((0.,.103,s*.015),(0.,.146,s*.033),.018,SILVER)
            for i in range(4):
                box(.025,.01+i*.011,s*.017,.004,.005,.026,BLACK)
    elif key == "spray":
        for y,h,r,col in ((-.10,.012,.044,SILVER),(-.088,.177,.042,BLUE),(.089,.014,.044,SILVER),
                          (.103,.019,.027,BLACK),(.122,.017,.013,RED)):
            tube((0.,y,0),(0.,y+h,0),r,col)
        barrel(.009,.013,.006,WHITE,.131)
        for i in range(3):
            tube((0.,-.06+.018*i,0),(0.,-.052+.018*i,0),.043,WHITE)
    elif key == "wrench":
        box(.085,0,0,.325,.043,.023,SILVER)
        barrel(-.08,.166,.027,RED,0)
        box(.154,0,0,.11,.015,.025,RUBBER)
        for s in (-1,1):
            tube((.233,0.,0),(.258,.048*s,0),.021,SILVER)
            box(.285,.048*s,0,.064,.03,.039,SILVER)
    elif key == "sponge":
        box(.035,0,0,.16,.077,.102,GOLD)
        box(.035,-.042,0,.16,.016,.102,(41,130,94))
        for i in range(6):
            barrel(-.031+i*.022,.012,.005,(204,126,26),.018*(i%2),.051)
    elif key == "rod":
        barrel(-.21,.39,.025,(187,125,66),0)
        barrel(.18,1.63,.016,BLACK,0,tip=.005)
        for x in (-.21,.14,.53,.98,1.44,1.79):
            barrel(x,.026,.027 if x < .18 else .015,RED,0)
        box(.105,-.039,0,.022,.075,.017,SILVER)
        tube((.105,-.093,-.035),(.105,-.093,.035),.056,GOLD)
        tube((.105,-.093,.035),(.105,-.093,.044),.039,BLACK)
        tube((.105,-.093,.044),(.161,-.126,.044),.008,SILVER)
        tube((.161,-.126,.044),(.161,-.126,.075),.012,BLACK)
    elif key == "magnet":
        for i in range(6):
            barrel(-.064+.019*i,.017,.088,(202,152,88),0)
        barrel(-.07,.14,.064,BLACK,0)
        tube((.045,0.,0),(.145,-.143,0),.008,GOLD)
        tube((.145,-.143,0),(.145,-.18,0),.078,SILVER)
        tube((.145,-.155,0),(.145,-.171,0),.08,RED)
    elif key == "umbrella":
        tube((0.,-.14,0),(0.,.62,0),.012,SILVER)
        tube((0.,-.15,0),(0.,.04,0),.021,BLACK)
        for i in range(12):
            a,b = i*math.pi/6,(i+1)*math.pi/6
            rim = [(.56*math.cos(t),.37,.56*math.sin(t)) for t in (a,b)]
            face((0.,.60,0.),rim[1],rim[0],RED if i%2 else GOLD)
            tube((0.,.60,0.),rim[0],.006,BLACK,sides=5)
    else:
        raise KeyError(key)
    pos = np.asarray(faces, np.float32)
    a,b,c = pos.reshape(-1,3,3).transpose(1,0,2)
    normals = np.cross(b-a,c-a)
    normals /= np.linalg.norm(normals,axis=1,keepdims=True)
    light = .85 + normals @ (.23,.4,.16)
    rgba = np.full((len(pos),4),255,np.uint8)
    rgba[:,:3] = np.clip(np.asarray(colors)*light.repeat(3)[:,None],0,255)
    return pos,rgba


def model(renderer, key):
    import gl3d
    cache = renderer.pick_models
    if key not in cache:
        pos, rgba = mesh(key)
        cache[key] = gl3d.make_model(pos, np.zeros((len(pos),2),np.float32), rgba)
    return cache[key]


def world_items(renderer, sim, rect, t):
    import pyray as rl
    kit = sim.kit
    x0,z0,x1,z1 = rect
    teal = rl.Color(79,237,211,185)
    for x,z,key in kit.sites:
        if not (x0-2 < x < x1+2 and z0-2 < z < z1+2):
            continue
        y = sim.w.ground_y(x,z)
        if not renderer._in(x,z,rect,gy=y):
            continue
        scale = {"rod":1.1, "umbrella":1.45, "magnet":3.4}.get(key,4.4)
        rl.draw_cylinder(rl.Vector3(x,y+.13,z),.78,.78,.024,24,teal)
        axis = rl.vector3_normalize(rl.Vector3(.7,1.,.3))
        rl.draw_model_ex(model(renderer,key),rl.Vector3(x,y+1.12+.14*math.sin(3*t+x),z),
                         axis,(65*t+x*12)%360,rl.Vector3(scale,scale,scale),rl.WHITE)
    for p,y in list(kit.marks.items()):
        x,z,r,_,top = p
        if x0 < x < x1 and z0 < z < z1:
            if not any(tuple(q[:5]) == p for q in sim.w.points_near(x,z,.2)):
                del kit.marks[p]
                continue
            for i in range(2):
                rl.draw_cylinder(rl.Vector3(x,min(top-.24,y)+i*.14,z),r+.018,r+.018,.09,18,teal)


def pose(ped, wk, kit):
    import characterart as art
    key = kit.key
    if not key or wk.weapon != "fist" or wk.health <= 0 or wk.duck_t or wk.roll_t or wk.z > .35:
        return ped
    if key == "umbrella" and kit.on:
        # Use the normal open canopy and left-arm animation, also in dry weather.
        frame = ped[6]
        if art.WALK_BASE <= frame < art.WALK_BASE+art.GAIT_STEPS:
            frame = art.UMB_WALK_BASE + frame-art.WALK_BASE
        elif art.RUN_BASE <= frame < art.RUN_BASE+art.GAIT_STEPS:
            frame = art.UMB_RUN_BASE + frame-art.RUN_BASE
        elif frame == 12:
            frame = art.UMB_IDLE
        return (*ped[:6],frame,*ped[7:12],max(0,ped[12]),*ped[13:])
    if key == "umbrella":
        return ped
    frame = art.GUN1_IDLE
    if wk.moving:
        frame = (art.GUN1_RUN_BASE if wk.run_anim else art.GUN1_WALK_BASE) + int(wk.anim*7)%8
    elif kit.anim:
        phase = min(3,int((1-kit.anim/.52)*4))
        frame = (art.SNIP_BASE if key in ("wrench","sponge") else art.GUN1_FIRE_BASE)+phase
    return (*ped[:6],frame,*ped[7:10],key,ped[11],-1,*ped[13:])


def angles(kit):
    u = 1.-kit.anim/.52
    arc = math.sin(math.pi*u)
    key = kit.key
    if key in ("rod","magnet"):
        return .25 + 1.15*arc*math.cos(u*math.pi), 0.
    if key in ("sponge","wrench","spray"):
        return .3*math.sin(4*math.pi*u), .48*math.sin(2*math.pi*u)
    return .18*arc, -.12*arc


def effects(kit, transform, world):
    import pyray as rl
    def point(x,y=0.,z=0.):
        return rl.vector3_transform(rl.Vector3(x,y,z),transform)

    if kit.cast or kit.reeling:
        x,z = kit.cast or kit.reeling
        start = point(1.81 if kit.key == "rod" else .15)
        u = kit.anim/.52 if kit.reeling else min(1.,kit.elapsed/.5)
        end = rl.Vector3(start.x+(x-start.x)*u,
                         start.y+(world.ground_y(x,z)+.16-start.y)*u+7*u*(1-u),
                         start.z+(z-start.z)*u)
        bite = kit.elapsed >= kit.bite
        end.y += (.17 if bite else .035)*math.sin(kit.elapsed*(28 if bite else 6))
        prev = start
        for i in range(1,13):
            f = i/12
            nxt = rl.vector3_lerp(start,end,f)
            nxt.y -= (0.25 if bite else 1.6)*f*(1-f)
            rl.draw_cylinder_ex(prev,nxt,.009,.009,5,rl.RAYWHITE)
            prev = nxt
        if kit.key == "magnet":
            rl.draw_cylinder(end,.12,.12,.065,16,rl.LIGHTGRAY)
            end.y += .02
            rl.draw_cylinder(end,.123,.123,.03,16,rl.RED)
        elif kit.reeling and bite:
            tail = rl.Vector3(end.x+.08*math.sin(kit.anim*40),end.y-.34,end.z)
            rl.draw_cylinder_ex(end,tail,.084,.026,10,rl.SKYBLUE)
            rl.draw_cylinder_ex(tail,rl.Vector3(tail.x,tail.y-.09,tail.z),.018,.085,6,rl.LIGHTGRAY)
            rl.draw_sphere(end,.065,rl.LIGHTGRAY)
        else:
            rl.draw_sphere(end,.105 if bite else .075,rl.YELLOW if bite else rl.RED)
    if kit.key == "torch" and kit.on:
        rl.draw_sphere(point(.2,.025),.067,rl.Color(255,244,185,220))
    if kit.key == "spray" and kit.anim:
        for i in range(22):
            d = (kit.anim*3+i*.117)%1.3
            rl.draw_sphere(point(.04+d,.13+.14*d*math.sin(i*17),.12*d*math.cos(i*13)),.022,rl.Color(70,219,196,155))
    if kit.key == "recorder" and kit.anim:
        rl.draw_sphere(point(.025,.069),.015,rl.RED)
