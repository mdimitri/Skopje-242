"""Market performances in the street rig. Front is +Z, left is +X before skinning."""
import math
import numpy as np

BASE, STEPS = 50000, 112
# Top of the packing board, measured from the vendor platform and aisle.
BOARD = .68
AISLE = BOARD+.20
DISTANCE = .78
EDGE = DISTANCE-.50  # includes the striped cloth in front of the metal lip
# Four beats per action. Each beat controls right and left hand targets (cm),
# spine pitch/twist and head pitch/turn (degrees). Heights track the performer.
SELL = (
    ("polish apple","apple",
     (-27,108,48, 16,112,29, 14,-13,19,-9),(-6,132,34, 4,129,34, 3,0,22,0),
     (5,126,35, 9,132,37, 7,9,16,5),(-15,148,49, 18,108,26,-4,-10,0,-12)),
    ("hang peppers","peppers",
     (-14,111,39, 19,114,42, 16,4,19,3),(-7,151,35, 13,137,37,-2,5,-12,6),
     (4,193,25, 16,165,27,-9,12,-29,9),(-6,181,30, 7,185,26,-5,-4,-24,-8)),
    ("weigh a lemon","lemon",
     (6,111,52, 23,115,41, 12,15,20,7),(-14,148,38, 6,135,25, 1,-4,4,-18),
     (-39,154,47,-16,116,44, 9,-21,5,-14),(-35,146,49,-18,119,38, 12,-15,21,-24)),
    ("tare scale",None,
     (-34,127,45,-8,118,36, 10,-18,8,-22),(-24,135,54,-7,123,52, 17,-18,4,-17),
     (-30,133,51,13,141,18, 8,-15,6,-23),(-14,110,24,21,115,28,-5,2,-5,0)),
    ("spread paper","paper",
     (-27,98,28,-4,105,24, 11,-24,24,-17),(-17,139,32,14,147,32,-3,6,6,3),
     (-30,132,39,31,132,38, 3,0,9,0),(-28,111,56,28,111,56,18,0,22,0)),
    ("fold parcel","parcel",
     (-26,114,46,16,115,45,13,-4,22,0),(-3,126,38,19,111,42,8,7,18,9),
     (-17,113,36,-1,125,32,8,-9,20,-7),(-9,113,50,10,113,49,17,0,19,1)),
    ("tie bag","bag",
     (-20,127,37,17,127,37,4,0,19,0),(-3,143,28,4,131,32,0,-3,13,0),
     (6,134,35,-6,139,34,5,12,16,8),(-12,153,39,12,142,38,-3,-5,5,-7)),
    ("pass purchase","bag",
     (-33,115,25,9,102,31,8,-18,20,-18),(-12,146,34,2,123,32,-3,1,1,4),
     (0,155,60,8,133,49,16,10,-10,-6),(-1,152,62,20,109,23,11,7,-4,0)),
    ("count change","coin",
     (-30,94,15,11,106,28,9,-14,24,-13),(-9,127,26,6,119,31,4,0,20,0),
     (4,125,32,6,119,33,8,8,24,2),(-5,139,55,14,117,30,7,12,-2,1)),
    ("fan banknotes","note",
     (-4,113,23,10,114,24,7,0,19,0),(-17,133,29,5,129,30,3,-7,12,-7),
     (-32,140,33,15,133,25,-2,-12,4,-15),(-4,135,25,2,131,26,4,0,15,4)),
    ("call across aisle",None,
     (-11,146,24,18,97,5,-2,-19,-6,-22),(-8,154,20,9,154,20,-7,-9,-11,-18),
     (-9,156,21,9,155,20,-5,14,-10,22),(-36,170,39,15,104,14,-4,20,-6,19)),
    ("beckon shoppers",None,
     (-48,153,32,15,104,3,-3,-26,-5,-25),(-19,179,24,19,97,5,-7,-10,-9,-16),
     (-16,139,49,23,102,8,12,6,-6,7),(-5,132,18,17,100,6,-4,8,-3,9)),
    ("shake out cloth","cloth",
     (-24,108,39,25,109,39,13,4,16,0),(-28,155,32,29,154,32,-5,0,-4,0),
     (-29,122,57,29,122,57,13,0,12,0),(-30,139,43,23,135,42,2,-8,10,-5)),
    ("wipe counter","rag",
     (-37,112,45,20,103,23,16,-24,20,-17),(-15,108,56,25,102,20,20,-10,22,-9),
     (17,112,47,30,116,12,15,21,19,17),(-21,113,48,14,104,12,11,-7,18,-5)),
    ("hoist crate","crate",
     (-34,66,34,10,66,36,30,-14,18,-8),(-22,95,34,22,95,34,16,0,15,0),
     (-23,127,38,23,127,38,-5,4,3,7),(-9,120,41,36,120,38,10,19,16,17)),
    ("present daily special","melon",
     (-17,111,43,16,112,43,12,2,17,0),(-15,137,33,15,137,33,-6,-6,4,-3),
     (-24,152,38,5,152,41,-5,-20,-6,-18),(-4,147,42,25,147,37,-3,18,-4,16)),
)
BUY = (
    ("smell apple","apple",
     (-19,123,49,19,95,12,9,-11,12,-9),(-7,142,27,6,121,29,3,1,14,2),
     (-3,151,19,13,114,24,7,-6,15,0),(-19,146,32,21,108,12,-4,-14,-4,-9)),
    ("check pepper tip","pepper",
     (5,116,48,23,115,43,15,16,19,11),(-14,140,35,4,137,35,3,-6,9,-8),
     (-14,135,27,1,143,29,5,-13,14,-7),(-26,140,44,17,116,22,-1,-9,3,-12)),
    ("test lemon","lemon",
     (-26,122,44,23,91,5,13,-19,14,-8),(-8,134,33,8,137,31,1,0,16,0),
     (-4,127,34,4,129,35,6,4,21,-4),(-16,148,38,16,111,27,-3,-7,1,5)),
    ("read dial",None,
     (-21,92,5,12,93,13,6,19,3,22),(-14,144,14,19,113,21,17,23,3,20),
     (8,136,51,23,116,36,21,15,5,14),(-25,117,26,15,100,3,-1,1,-6,-7)),
    ("unfold shopping list","list",
     (-6,96,12,13,103,15,9,-12,21,-12),(-8,127,34,8,127,35,3,0,16,0),
     (-4,141,32,14,141,32,0,11,8,10),(-13,137,32,1,137,34,4,-10,11,-11)),
    ("open tote","bag",
     (-26,91,20,28,95,18,10,3,21,6),(-13,118,26,8,115,28,7,-6,22,-3),
     (-21,134,34,23,132,33,4,0,19,0),(-19,113,34,12,108,38,11,9,23,7)),
    ("search pockets",None,
     (-21,85,2,17,102,6,13,-12,25,-17),(-17,96,3,19,86,1,8,14,23,18),
     (-15,89,6,16,97,9,10,6,18,4),(-12,123,28,12,119,24,4,0,10,0)),
    ("receive bag","bag",
     (-22,99,19,18,104,22,4,0,5,0),(-3,148,59,12,137,50,17,9,-6,-4),
     (-6,144,38,6,142,37,0,-2,9,0),(-33,102,11,17,104,19,-3,-14,16,-18)),
    ("check change","coin",
     (-8,136,49,16,123,27,10,12,1,5),(-3,129,34,6,124,32,6,1,20,2),
     (-14,134,33,5,125,32,11,-6,24,-7),(-24,142,45,13,114,20,-5,-12,0,-3)),
    ("pay cash","note",
     (-17,96,10,7,118,24,8,-11,20,-8),(-8,130,31,10,125,29,4,1,17,0),
     (-7,147,56,11,102,13,16,7,-5,3),(-4,138,58,18,96,9,11,9,-3,2)),
    ("answer back",None,
     (-22,100,7,16,99,8,-3,-10,-3,6),(-15,143,32,14,105,10,6,13,-5,0),
     (-8,159,47,25,118,29,14,9,-9,-4),(-37,136,37,33,128,34,-8,-5,-6,10)),
    ("reject price",None,
     (-10,132,29,9,131,32,-3,0,-3,-12),(6,143,34,-5,139,35,-6,3,-5,16),
     (-41,137,35,41,136,34,-9,0,-3,-19),(-34,105,19,30,115,22,0,10,2,12)),
    ("shield eyes",None,
     (-13,124,23,22,97,6,0,9,-8,16),(-5,169,19,21,94,12,-5,19,-15,21),
     (2,168,21,21,107,9,-3,-18,-12,-23),(-17,145,22,17,98,8,3,-13,0,-9)),
    ("counteroffer",None,
     (-6,144,14,9,123,31,1,-6,9,3),(-15,125,29,11,127,30,6,2,14,-3),
     (-3,146,42,5,124,36,12,8,-6,0),(-17,134,53,27,132,39,-4,-3,-8,7)),
    ("compare oranges","pair",
     (-22,119,44,17,116,48,11,0,17,0),(-26,145,34,21,117,33,1,-14,9,-18),
     (-19,115,29,23,148,36,3,19,8,18),(-8,135,33,10,135,33,4,0,17,0)),
    ("tap watermelon","melon",
     (-16,114,39,15,113,38,13,4,17,0),(-13,144,33,17,121,35,5,-4,14,-7),
     (-7,133,35,15,120,35,10,0,20,0),(-20,136,28,18,122,36,3,5,4,3)),
)
CLIPS = SELL + BUY


def active(frame):
    return BASE <= frame < BASE + len(CLIPS)*STEPS


def ease(x, start, end):
    u = min(1.,max(0.,(x-start)/(end-start)))
    return u*u*(3-2*u)


def window(t, a,b,c,d):
    return ease(t,a,b)*(1-ease(t,c,d))


def exchange(clip,t):
    """One object slides across the board. Coordinates are relative to each actor."""
    buyer = clip>=16
    paying = clip%16==9
    sending = buyer==paying
    u = ease(t,.39,.66)
    front = .49+2*(DISTANCE-.49)*(u if sending else 1-u)
    height = (AISLE if buyer else BOARD)+(.315 if clip%16==7 else .023)
    return sending,front,height


def articulate(q,clip,t):
    # Targets are in rig space. Keep work-surface contacts independent of stature.
    r,l = q[:3],q[3:6]
    def aim(hand,at,amount):
        hand += (np.asarray(at)-hand)*amount
    work = window(t,.18,.32,.71,.87)
    beat = math.tau*t
    wave = math.sin(beat*4)
    sway = math.cos(beat*3)
    q[9] += 5*window(t,.03,.13,.2,.34)*math.sin(beat*2)
    if clip==0:  # rub around the fruit, then rotate it for inspection
        aim(r,(-.05,1.10,.32),work)
        aim(l,r+(.095+.035*wave,.075+.047*math.cos(beat*4),.065),work)
        q[9] += 7*wave*work
    elif clip==1:
        aim(l,r+(.084,-.15+.09*sway,.015),work)
        q[6] -= 6*window(t,.4,.52,.62,.75)
    elif clip in (2,3):
        touch = window(t,.31,.47,.69,.79)
        aim(r,(-.19,BOARD+.275,.43) if clip==2 else (-.17,BOARD+.09+.013*wave,.36),touch)
        aim(l,(.025,BOARD+.09,.45),work)
        q[8] += 9*touch
    elif clip==4:
        press = window(t,.47,.62,.82,.92)
        for hand,side in ((r,-1),(l,1)):
            aim(hand,(side*(.06+.21*ease(t,.56,.82)),BOARD+.048,.41+.04*wave),press)
    elif clip==5:
        for hand,side,delay in ((r,-1,0),(l,1,.23)):
            fold = ease(t,.22+delay,.39+delay)
            aim(hand,(side*(.23-.21*fold),BOARD+.09+.105*math.sin(math.pi*fold),.41),work)
    elif clip in (6,21):
        spread = .048+.135*ease(t,.32,.61) if clip==21 else .13-.107*ease(t,.22,.52)
        twist = math.sin(beat*3)*work
        for hand,side in ((r,-1),(l,1)):
            aim(hand,(side*spread,(1.025 if clip==6 else 1.22)+side*.037*twist,.4+side*.062*wave),work)
    elif clip%16 in (7,8,9):
        sending,front,h = exchange(clip,t)
        reach = window(t,.20,.38,.50,.63) if sending else window(t,.43,.57,.70,.83)
        aim(r,(-.055,h,min(.59,front)-.035),reach)
        aim(l,(.17,h-.055,.35),reach)
        if sending:
            release = window(t,.51,.63,.79,.91)
            aim(r,(-.2,.96,.29),release)
        q[6] += (13-q[6])*reach
        q[7] *= 1-reach
        q[8] += (17-q[8])*reach
        count = window(t,.08,.14,.23,.33) if sending else window(t,.7,.76,.86,.94)
        if clip%16!=7:
            aim(l,(.06,1.08,.31),count)
            aim(r,(.01+.044*wave,1.14+.034*sway,.32),count)
    elif clip==10:
        q[7] += 12*work*sway
        q[8] -= 6*abs(wave)*work
        r[0] -= .032*work
        l[0] += .032*work
    elif clip==11:
        r[2] += .11*wave*work
        r[1] += .085*math.cos(beat*4)*work
    elif clip==12:
        r[1] += .14*wave*work
        l[1] += .14*math.sin(beat*4-.67)*work
    elif clip==13:
        aim(r,(.235*math.sin(beat*2.7),BOARD+.042,.424+.10*wave),work)
        aim(l,(.27,.99,.31),work)
        q[7] += 14*work*math.sin(beat*2.7)
    elif clip in (14,15):
        center = (r+l)*.5
        if clip==14:
            center[1] = max(BOARD+.12,center[1]-.08)
            center[2] = max(.42,center[2])
        span = .209 if clip==14 else .122
        for hand,side in ((r,-1),(l,1)):
            aim(hand,center+(side*span,.018*side*sway,side*.039*wave),window(t,.05,.17,.85,.98))
        q[6] += 7*window(t,.16,.23,.28,.4)
    elif clip==16:
        q[8] += 5*wave*work
        r[2] += .024*work*wave
    elif clip in (17,18):
        aim(l,r+(.096+.028*wave,.07+.044*sway,.048),work)
        q[9] += 8*work*sway
    elif clip==19:
        q[6] += 6*work
        q[9] += 6*work*wave
        aim(r,(.13,1.27,.5),window(t,.45,.6,.7,.81))
    elif clip==20:
        q[9] += 11*work*math.sin(beat*2)
        q[8] += 7*work*ease(t,.43,.54)
        r[0] -= .058*work
    elif clip==22:
        r[1] += .056*wave*window(t,.08,.15,.37,.48)
        l[1] -= .06*wave*window(t,.36,.47,.66,.76)
    elif clip==26:
        r[2] += .105*work*wave
        q[8] += 9*work*wave
    elif clip==27:
        q[9] += 15*work*math.sin(beat*3)
        l[2] += .077*work*sway
    elif clip==28:
        q[7] += 10*sway*work
        r[0] += .066*work*sway
    elif clip==29:
        aim(r,l+(-.058,.085+.055*wave,.012),window(t,.21,.3,.49,.59))
        q[8] += 6*work*sway
    elif clip==30:
        l[1] += .052*work*wave
        r[1] -= .052*work*wave
        q[9] += 9*work*sway
    elif clip==31:
        # Two quick taps and a third after a listening pause.
        hit = sum(window(t,b-.073,b,b+.013,b+.085) for b in (.35,.49,.71))
        aim(l,(.07,1.045-.016*hit,.39),work)
        aim(r,(-.012,1.415-.205*hit,.421),work)
        q[8] += 7*hit


def performance(clip, phase):
    """Catmull-Rom through four contact poses with a lead-in and recovery."""
    import heromesh
    def apply(g, W):
        scale = W['head'][1][1]/1.32
        rest = np.r_[g.fist(W,'-1'),g.fist(W,'1'),0.,0.,0.,0.]
        beats = np.array(CLIPS[clip][2:],float)
        beats[:,:6] *= .01*scale
        keys = np.vstack((rest,rest,beats,rest,rest))
        i = min(4,int(phase*5))
        t = phase*5-i
        a,b,c,d = keys[i:i+4]
        q = b+.5*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a)))
        weight = math.sin(math.pi*phase)**2
        articulate(q,clip,phase)
        pulse = weight*math.sin(math.tau*phase*2)
        pitch,yaw,nod,look = q[6:]
        # Keep the elbows above the counter while the hands work over its edge.
        for hand in (q[:3],q[3:6]):
            height = BOARD if clip<16 else AISLE
            clearance = .115
            if clip in (13,4,5,8,9,24,25):
                clearance = .068
            if clip in (6,7,21,23):
                clearance = .315
            if clip==31 and hand[0]>0:
                clearance = .19
            hand[1] = max(hand[1],(height+clearance)*ease(hand[2],.085,.22))
            hand[0] = np.clip(hand[0],-.275,.275)
        lean = heromesh._rot(pitch,yaw,-yaw*.16)
        pivot = W['torso'][1]
        lift = window(phase,.12,.23,.29,.45) if clip==14 else 0.
        shift = np.array([yaw*.0018+.019*pulse,-abs(pitch)*.0015-.061*lift,.032*weight])
        for name in ('pelvis','thigh1','thigh-1'):
            rot,pos = W[name]
            W[name] = rot,pos+shift
        for name in ('torso','head','arm1','arm-1'):
            rot,pos = W[name]
            turn = heromesh._rot(nod,look,2*pulse) if name=='head' else lean
            W[name] = turn@rot,pivot+shift+lean@(pos-pivot)
        for side,target in (('-1',q[:3]),('1',q[3:6])):
            g.leg(W,side,W['foot'+side][1])
            # Keep the elbow behind the lip instead of driving it through the board.
            reach = ease(target[2],.17,.38)
            g.arm(W,side,target,(int(side)*(.55+.45*reach),-1.+.84*reach,-.35-.92*reach))
            # Roll the wrist around the grasp, keeping its socket stationary.
            rot,pos = W['hand'+side]
            socket = g.fist(W,side)
            twist = (32 if clip in (0,3,6,17,18) else 12)*math.sin(math.tau*phase*4)
            rot = rot@heromesh._rot(0,int(side)*weight*(twist+16),0)
            W['hand'+side] = rot,pos
            W['hand'+side] = rot,pos+socket-g.fist(W,side)
    return apply


def carry(arrays, grip, clip, phase):
    """Build the object at the skinned hand sockets in engine coordinates."""
    from marketart import BOX, ROUND, WOOD, CREAM, LEAF
    height = BOARD if clip<16 else AISLE
    # Guard the outer edges of loose sleeves and aprons after skinning. The
    # work area is 74 cm wide. Preserve points that are already clear.
    x,y,z = arrays[0].T
    below = y<height+.018
    x[below] = np.minimum(x[below],EDGE-.018)
    over = x>EDGE-.018
    z[over] = np.clip(z[over],-.32,.32)
    item = CLIPS[clip][1]
    t = phase
    size = window(t,0,.115,.89,1.)
    transfer = clip%16 in (7,8,9)
    if transfer:
        sending,front,h = exchange(clip,t)
        if sending != (t<.525):
            return arrays
    if (not item and clip!=3) or size<.001:
        return arrays
    r,l = np.array(grip[0]),np.array(grip[2])
    mid = (r+l)*.5
    parts = []
    def add(at, dims, color, shape=BOX, tilt=0.):
        points = shape*np.asarray(dims)*size
        if tilt:
            c,s = math.cos(tilt),math.sin(tilt)
            points[:,:2] = points[:,:2] @ np.array([[c,s],[-s,c]])
        parts.append((points+at,color))
    def strap(a,b,width,color):
        delta = b-a
        length = np.linalg.norm(delta)
        if length<.001:
            return
        along = delta/length
        cross = np.cross(along,(1,0,0) if abs(along[0])<.9 else (0,0,1))
        cross *= width/np.linalg.norm(cross)
        axes = np.stack((cross,delta,np.cross(cross,along)))
        parts.append((BOX@axes+(a+b)*.5,color))

    hold = window(t,.24,.39,.66,.79)
    if transfer:
        anchor = np.array([front,h,0.])
        r = (1-hold)*r+hold*anchor
    wave = math.sin(math.tau*4*t)
    if clip in (2,3):
        # Spring pan reacts after the fruit lands. The pointer overshoots, then settles.
        load = window(t,.43,.49,.68,.75) if clip==2 else 0.
        bounce = math.sin(62*(t-.43))*math.exp(-13*max(0.,t-.43))*load
        drop = .028*load+.012*bounce
        base = np.array([.5,BOARD,.19])
        add(base+[0,.057,0],(.27,.114,.24),(43,122,107))
        add(base+[0,.143-drop,0],(.067,.10,.07),CREAM)
        add(base+[0,.196-drop,0],(.28,.023,.255),(191,198,193))
        angle = -1.05+load*1.83+.35*bounce if clip==2 else .85*(1-ease(t,.28,.66))+.11*wave*hold
        for direction in (-1,1):
            dial = base+[direction*.139,.079,0]
            add(dial,(.02,.148,.148),CREAM,ROUND)
            for k in range(-4,5):
                add(dial+[direction*.009,.059*math.cos(k*.35),.059*math.sin(k*.35)],(.005,.011,.006),(47,53,51))
            strap(dial+[direction*.015,0,0],dial+[direction*.015,.055*math.cos(angle),.055*math.sin(angle)],.009,(217,43,21))
        if clip==2:
            land = window(t,.31,.44,.69,.8)
            add((1-land)*(r+[.049,.048,0])+land*(base+[0,.265-drop,0]),(.129,.113,.11),(249,212,37),ROUND)
    elif item=='bag':
        at = mid.copy() if clip in (6,21) else r.copy()
        at[1] = max(at[1],((BOARD if clip<16 else AISLE)+.315)*ease(at[0],.115,.245))
        width = max(.13,min(.39,abs(r[2]-l[2]))) if clip==21 else .215
        lag = .046*math.sin(5*math.pi*t)*(1-hold if transfer else 1)
        bottom = at+np.array([lag,-.201,.034*wave*(1-hold)])
        add(bottom,(.208,.225,width),(56,122,154),ROUND)
        add(bottom+[0,.062,0],(.186,.074,width),(106,170,196))
        for sign,hand in ((-1,l),(1,r)):
            end = hand if clip in (6,21) else at
            for dx in (-.062,.062):
                strap(bottom+[dx,.092,sign*width*.36],end,.017,CREAM)
            add(bottom+[0,.11,sign*width*.23],(.083,.066,.081),(212,73,34) if sign>0 else LEAF,ROUND)
        if clip==6:
            add(mid,(.052,.049,.061),CREAM,ROUND)
    elif item=='peppers':
        prev = r
        for i in range(7):
            at = prev+[.016*math.sin(14*t-i*.55),-.048,.014*math.cos(15*t-i*.5)]
            strap(prev,at,.01,CREAM)
            add(at+[.02,-.023,(-1)**i*.032],(.073,.135,.062),(197,39,22),ROUND,.21*wave)
            prev = at
    elif item=='crate':
        # The crate stays rigid even while the two hands tilt it.
        mid[1] = max(mid[1],BOARD+.10)
        across = r-l
        across /= max(.001,np.linalg.norm(across))
        forward = np.cross((0,1,0),across)
        forward /= max(.001,np.linalg.norm(forward))
        up = np.cross(across,forward)
        for side in (-1,1):
            add(mid+[0,0,side*.205],(.28,.19,.02),WOOD)
            for y in (-.07,0,.07):
                add(mid+[side*.14,y,0],(.02,.05,.41),WOOD)
            for j in (-1,0,1):
                add(mid+[side*.064,.06,j*.123],(.13,.135,.12),(197,63,24),ROUND)
        parts = [((points-mid)@np.stack((forward,up,across))+mid,col) for points,col in parts]
    elif item in ('coin','note'):
        for i in range(3):
            fan = window(t,.07+i*.04,.17+i*.04,.73+i*.04,.83+i*.04)*(1-hold)
            if item=='coin':
                at = r+[.041*(1-hold),.026*(1-hold)-.011*hold,.039*(i-1)]
                add(at,(.039,.014,.039),(234,171,45),ROUND)
                add(at+[0,.006,0],(.026,.005,.026),CREAM,ROUND)
            else:
                at = r+[.046*(1-hold),.007*i-.016*hold,.041*(i-1)*fan]
                add(at,(.091,.006,.153),(127,185-i*13,130),tilt=(.5+i*.25)*fan)
                add(at+[0,.004,.046],(.087,.004,.01),CREAM,tilt=(.5+i*.25)*fan)
    elif item=='parcel':
        center = np.array([.415,BOARD+.062,0.])
        add(center,(.22,.12,.19),(181,129,76))
        for sign,delay in ((1,0),(-1,.23)):
            angle = math.pi*.5*ease(t,.22+delay,.39+delay)
            add(center+[0,.062+.061*math.cos(angle),sign*(.095-.061*math.sin(angle))],
                (.215,.009,.126),CREAM,BOX@np.array([[1,0,0],[0,math.sin(angle),-sign*math.cos(angle)],[0,sign*math.cos(angle),math.sin(angle)]]))
        add(center+[0,.068,0],(.018,.012,.2*ease(t,.62,.83)+.001),WOOD)
    elif item in ('cloth','paper','list','rag'):
        # Segmented fabric trails the wrists. Paper creases open and settles flat.
        for j in range(10):
            u = (j+.5)/10
            at = r*(1-u)+l*u
            angle = 0.
            if item=='rag':
                at = r+[0,-.038,.14*(u-.5)]
            elif item=='cloth':
                at[1] += math.sin(math.pi*u)*(-.09+.055*math.sin(25*t-4*u))
                angle = -.61+.63*math.sin(25*t-4*u)
            elif item=='list':
                angle = 1.18
                at[1] += .029*abs(u-.5)
            else:
                angle = -.65*(1-ease(t,.39,.69))
                at[1] -= .033
            width = .015 if item=='rag' else max(.012,abs(r[2]-l[2])*.108)
            add(at,(.19,.012,width),(154,63,45) if j in (1,8) else CREAM,tilt=angle)
    else:
        color = dict(apple=(197,36,19),melon=(65,136,54),pair=(250,129,20),
                     lemon=(246,208,38),pepper=(199,45,20))[item]
        for hand in ((r,l) if item=='pair' else (mid if clip==15 else l if clip==31 else r,)):
            at = hand+([.085,.043,0] if item=="apple" else [.052,.056,0])
            h = .232 if item=='melon' else .17 if item=='pepper' else .109
            w = .25 if item=='melon' else .108
            tilt = .56*wave*hold
            if clip==18:
                w -= .013*hold*(1+wave)
            add(at,(w,h,w),color,ROUND,tilt)
            add(at+[-math.sin(tilt)*h*.5,math.cos(tilt)*h*.5,0],(.017,.036,.016),LEAF,tilt=tilt)
            if item=='melon':
                for z in (-.078,-.036,0,.036,.078):
                    d = math.sqrt(1-(2*z/w)**2)
                    add(at+[0,0,z],(w*d+.007,h*d+.008,.026),(41,96,39),ROUND)
    xyz = np.concatenate([p for p,_ in parts]).astype(np.float32)
    # Lift the entire held assembly together when a rim, cloth hem or handle
    # would enter the worktop. Leave the resting scale and parcel planted.
    if clip not in (2,3,5):
        xyz[:,1] += max(0.,height+.001-xyz[xyz[:,0]>EDGE-.015,1].min(initial=height+.001))
        xyz[:,2] = np.clip(xyz[:,2],-.323,.323)
    return attach(arrays, xyz, parts)


def attach(arrays, xyz, parts):
    """Prepend hand props while preserving the face at the end of the mesh."""
    tri = xyz.reshape(-1,3,3)
    normals = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    normals /= np.maximum(1e-8,np.linalg.norm(normals,axis=1)[:,None])
    normals = normals.repeat(3,0)
    rgba = np.full((len(xyz),4),255,np.uint8)
    rgb = np.repeat([color for _,color in parts],[len(p) for p,_ in parts],axis=0)
    rgba[:,:3] = rgb*(.76+.24*normals[:,1:2])
    # LiveFace reserves the last vertices for the inside of the mouth.
    extra = xyz,np.tile((.125,.25),(len(xyz),1)).astype(np.float32),rgba,normals
    return tuple(np.concatenate((b,a)) for a,b in zip(arrays,extra))
