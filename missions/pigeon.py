"""Third-person flight along the Macedonia Square to Stone Bridge centreline."""
import math

# Stone Bridge south abutment and deck tangent, in world metres.
X, Z = 352.63, 93.58
YAW = math.atan2(-146.37, 161.86)
C, S = math.cos(YAW), math.sin(YAW)


def point(s, side):
    return X + C*s - S*side, Z + S*s + C*side


def floor(world, s, side):
    x,z = point(s,side)
    deck = world.deck_h(x,z)
    return max(world.ground_y(x,z), deck if deck is not None else -math.inf)


def runner(t):
    # The thief doubles back when the far exit is blocked. No miss can lock out either objective.
    phase = (4.8*t + 12) % 264
    s = 80-abs(phase-132)
    side = math.sin(s*.19) * (1.0+min(2.,max(0.,-s*.1)))
    return s,side,1 if phase<132 else -1


def start(wind):
    return dict(s=-43., side=0., height=6., speed=4.8, drift=0., time=0., wind=wind,
                yaw=YAW, hits=0, shot=None, splat=None, wiggle=0., finish=0.)


def update(c,world,dt,forward,strafe,lift,drop,follow):
    dt = min(dt,.06)
    c["time"] += dt
    t = c["time"]
    s,side,direction = runner(t)
    turn = math.remainder(YAW + (math.pi if direction<0 else 0) - c["yaw"], math.tau)
    c["yaw"] += turn*(1-math.exp(-4*dt))
    speed = direction*(4.8+forward*7)
    drift = direction*strafe*6
    if follow:
        speed = direction*4.8+max(-6,min(6,(s-c["s"])*2))
        drift = max(-5,min(5,(side-c["side"])*3))
    blend = 1-math.exp(-5*dt)
    c["speed"] += (speed-c["speed"])*blend
    c["drift"] += (drift-c["drift"])*blend
    c["s"] = min(85,max(-58,s-9,min(s+9,c["s"]+c["speed"]*dt)))
    c["side"] = max(-5,min(5,c["side"]+c["drift"]*dt))
    c["height"] = max(3.6,min(12,c["height"]+lift*dt*5))
    if drop and not c["shot"] and c["wiggle"]<=0 and c["hits"]<2:
        c["wiggle"] = .58
    if c["wiggle"]>0:
        before = c["wiggle"]
        c["wiggle"] = max(0,before-dt)
        if before>.34>=c["wiggle"]:
            y = floor(world,c["s"],0)+c["height"]-.15
            c["shot"] = [c["s"]-.25*direction,c["side"],y,c["speed"],c["drift"]+c["wind"],0.]
    shot = c["shot"]
    if shot:
        shot[0] += shot[3]*dt
        shot[1] += shot[4]*dt
        shot[2] += shot[5]*dt-4.905*dt*dt
        shot[5] -= 9.81*dt
        ground = floor(world,shot[0],shot[1])
        hit = (math.hypot(s-shot[0],side-shot[1])<1.12 and
               shot[2]<=floor(world,s,side)+1.78 and (s<0)==(c["hits"]==0))
        if hit or shot[2]<=ground:
            c["shot"] = None
            c["splat"] = [shot[0],shot[1],t,hit]
            if hit:
                c["hits"] += 1
                c["message"] = "Гу-гу! Сега на Камен мост!" if c["hits"]==1 else "Два од два! Полицијата го стигна."
            else:
                c["message"] = "Пробај пак. Внимавај на ветерот и на целната зона."
    if c["hits"]==2:
        c["finish"] += dt
    return c["finish"]>1.3


def camera(c,world):
    import pyray as rl
    x,z = point(c["s"],c["side"])
    y = floor(world,c["s"],0)+c["height"]
    dx,dz = math.cos(c["yaw"]),math.sin(c["yaw"])
    eye = rl.Vector3(x-2.15*dx,y+1.15,z-2.15*dz)
    cam = rl.Camera3D(eye,rl.Vector3(x+dx,y-1.8,z+dz),rl.Vector3(0,1,0),76,rl.CAMERA_PERSPECTIVE)
    return cam,(x-170,z-170,x+170,z+170)


def draw_bird(c,world):
    import pyray as rl
    def oval(x,y,z,a,b,d,color):
        rl.rl_push_matrix()
        rl.rl_translatef(x,y,z)
        rl.rl_scalef(a,b,d)
        rl.draw_sphere_ex(rl.Vector3(0,0,0),1.,8,12,rl.Color(*color,255))
        rl.rl_pop_matrix()

    t = c["time"]
    x,z = point(c["s"],c["side"])
    wave = math.sin(t*21)
    bounce = math.sin(math.pi*c["wiggle"]/.58)
    wiggle = bounce*math.sin(32*c["wiggle"])
    ash,pearl,ink = (157,172,196),(240,244,255),(39,45,73)
    rose,teal = (255,139,145),(45,164,151)
    rl.rl_push_matrix()
    rl.rl_translatef(x,floor(world,c["s"],0)+c["height"]+.023*wave+.09*bounce,z)
    rl.rl_rotatef(-math.degrees(c["yaw"])+wiggle*14,0,1,0)
    rl.rl_rotatef(-c["drift"]*3+wiggle*8,1,0,0)
    rl.rl_rotatef(-bounce*20,0,0,1)
    oval(0,0,0,.24,.17,.165,ash)
    oval(.07,-.04,0,.18,.145,.154,pearl)
    for i in range(-3,4):
        oval(-.26,.025+bounce*.05,i*.035,.155-.012*abs(i),.024,.033,ink if abs(i)==3 else ash)
    for sign in (-1,1):
        oval(-.15,-.115,sign*.066,.078,.024,.024,rose)
        for toe in (-1,0,1):
            oval(-.22,-.11,sign*.066+toe*.017,.033,.011,.009,rose)
        rl.rl_push_matrix()
        rl.rl_translatef(0,.045,sign*.115)
        rl.rl_rotatef(sign*(16+wave*38),1,0,0)
        oval(0,0,sign*.115,.15,.051,.165,ash)
        rl.rl_translatef(0,0,sign*.197)
        rl.rl_rotatef(sign*math.sin(t*21-.8)*24,1,0,0)
        for i in range(7):
            oval(.10-.044*i,0,sign*(.119-.012*i),.039,.021,.185-.012*i,pearl if i<2 else ink)
            oval(.10-.044*i,.012,sign*.038,.04,.021,.096,ash)
        rl.rl_pop_matrix()
    oval(.13,.105,0,.147,.122,.136,teal)
    oval(.13,.143,0,.137,.103,.139,(126,103,181))
    rl.rl_translatef(.165+.023*wave,.222,.0)
    rl.rl_rotatef(38*math.sin(t*2.7)+wiggle*35,0,1,0)
    oval(0,0,0,.146,.14,.15,(91,114,151))
    oval(.135,-.026,0,.082,.038,.046,(255,181,70))
    for sign in (-1,1):
        eye = .006 if t%3.8<.12 else .047
        oval(.022,.02,sign*.14,.043,eye,.021,ink)
        oval(.013,.034,sign*.16,.011,eye*.27,.006,pearl)
        oval(.007,-.039,sign*.136,.035,.017,.007,rose)
    rl.rl_pop_matrix()


def scene(c,world):
    import characterart
    import vehicles
    import pyray as rl
    draw_bird(c,world)
    t = c["time"]
    peds = []
    for i in range(3):
        gap = (1.3 if i==1 else 2.4)*max(0,1-c["finish"])
        s,side,direction = runner(t-gap)
        side += (0,.58,-.58)[i]
        x,z = point(s,side)
        h = floor(world,s,side)
        arch = vehicles.COP if i else vehicles.PED_IDS.index("Jogger")
        frame = characterart.RUN_BASE + int((t*1.7+i*.25)*characterart.GAIT_STEPS)%characterart.GAIT_STEPS
        peds.append((x,h,z,YAW+(math.pi if direction<0 else 0),arch,0,frame,0))
        if i==0:
            rl.draw_circle_3d(rl.Vector3(x,h+.07,z),1.12,rl.Vector3(1,0,0),90,rl.GOLD)
            rl.draw_sphere(rl.Vector3(x,h+2.17,z),.13,rl.GOLD)
    if c["shot"]:
        s,side,h = c["shot"][:3]
        x,z = point(s,side)
        rl.draw_sphere(rl.Vector3(x,h,z),.108,rl.RAYWHITE)
        rl.draw_sphere(rl.Vector3(x,h+.095,z),.071,rl.WHITE)
    if c["splat"]:
        s,side,at,hit = c["splat"]
        age = t-at
        if age<1.5:
            if hit:
                s,side,_ = runner(t)
            x,z = point(s,side)
            h = floor(world,s,side)+(1.73 if hit else .04)
            for i in range(11):
                a = i*2.4
                r = min(.43,age*2)*(i%4)/3
                rl.draw_sphere(rl.Vector3(x+math.cos(a)*r,h+max(0,age*(1.9-age*5)),z+math.sin(a)*r),
                               (.15 if not i else .055)*(1-age/1.5),rl.WHITE)
    return peds


def frame(sim,c,w,h,dt,renderer,streamer,ring_want,present,particles,t,aud,night):
    import font
    import pyray as rl
    from .caseview import INK, GOLD, PAPER, label
    world = sim.missions.world
    down = rl.is_key_down
    hits = c["hits"]
    dropping = rl.is_key_pressed(rl.KEY_SPACE) or font.clicked()
    won = update(c,world,dt,down(rl.KEY_W)-down(rl.KEY_S),down(rl.KEY_D)-down(rl.KEY_A),
                 down(rl.KEY_E)-down(rl.KEY_Q),dropping,down(rl.KEY_R))
    if hits!=c["hits"] or (dropping and c["wiggle"]==.58):
        aud.play("bird_pigeon",.75,1.35 if hits!=c["hits"] else 1.1)
    aud.update(paused=True)
    aud.reap()
    cam,rect = camera(c,world)
    x,z = point(c["s"],c["side"])
    if streamer.building_stream:
        streamer.building_stream.camera(cam,h)
    streamer.focus = (x,z)
    streamer.update(ring_want(x,z,170,125,cam_=cam)[0],True,3.)
    renderer.heli_view = False
    renderer.view_far,renderer.far_keys,renderer.far_sprite = 850.,(x,z),420.
    renderer.prepare_far(cam,0.)
    night.prepare(cam,rect,26.,sim,sim.clock.dark,h,True)
    rl.begin_drawing()
    present.begin()
    try:
        rl.clear_background(rl.Color(86,122,158,255))
        renderer.draw(cam,0.,rect,26.,sim,particles,t+c["time"],True,.13,True)
        night.footprints = getattr(renderer,"footprints",())
        night.draw(cam,rect,26.,sim,sim.clock.dark,t+c["time"],w,h,True,renderer.frustum)
        s,side,direction = runner(c["time"])
        gap = (s-c["s"])*direction
        wind = "→" if c["wind"]*direction>0 else "←"
        zone = "Плоштад Македонија" if not c["hits"] else "Камен мост"
        goal = f"{c['hits']}/2   ·   {zone}    /    Ветер {wind}    /    Висина {c['height']:.1f} м"
        rl.draw_rectangle(0,0,w,44,INK)
        label(goal,18,0,w-36,44,19,GOLD,True)
        rl.draw_rectangle(0,h-82,w,82,INK)
        status = "Целта е под тебе" if abs(gap)<1 else f"Целта е {abs(gap):.1f} м "+("напред" if gap>0 else "назад")
        if c["splat"] and c["time"]-c["splat"][2]<1.9:
            status = c["message"]
        label(status,18,h-80,w-36,36,19,GOLD,True)
        label("W/S  темпо    A/D  настрана    Q/E  висина    R  следи    Space  измет    Esc  назад",
              18,h-44,w-36,42,16,PAPER)
    finally:
        present.end(False,False)
        rl.end_drawing()
    if won or font.key_pressed(rl.KEY_ESCAPE):
        c.pop("flying")
        if won:
            sim.missions.submit_case()
