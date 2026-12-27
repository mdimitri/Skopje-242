"""Market performances in the street rig. Front is +Z, left is +X before skinning."""
import math
import numpy as np

BASE, STEPS = 50000, 64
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
        # Short secondary strokes between contact and release.
        pulse = weight*math.sin(math.tau*phase*(4+clip%3))
        if clip in (0,3,8,9,13,18,24,31):
            q[0 if clip in (0,13) else 1] += .046*pulse
        if clip in (10,11,26,27,29):
            q[5] += .068*pulse
            q[8] += 6*pulse
        pitch,yaw,nod,look = q[6:]
        lean = heromesh._rot(pitch,yaw,-yaw*.16)
        pivot = W['torso'][1]
        shift = np.array([yaw*.0018,-abs(pitch)*.0015,.018*weight])
        for name in ('pelvis','thigh1','thigh-1'):
            rot,pos = W[name]
            W[name] = rot,pos+shift
        for name in ('torso','head','arm1','arm-1'):
            rot,pos = W[name]
            turn = heromesh._rot(nod,look,2*pulse) if name=='head' else lean
            W[name] = turn@rot,pivot+shift+lean@(pos-pivot)
        for side,target in (('-1',q[:3]),('1',q[3:6])):
            g.leg(W,side,W['foot'+side][1])
            g.arm(W,side,target+shift)
    return apply


def carry(arrays, grip, clip, phase):
    """Build the object at the skinned hand sockets in engine coordinates."""
    from marketart import BOX, ROUND, WOOD, CREAM, LEAF
    item = CLIPS[clip][1]
    size = min(1.,phase*6,(1-phase)*6)
    # Pass a single bag at the same instant in the 4 s sale and 2.4 s stop.
    if clip==7:
        size = min(size,(.70-phase)*18)
    elif clip==23:
        size = min(size,(phase-.50)*12)
    if not item or size < .01:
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
    if item in ('bag','peppers'):
        at = mid if clip in (6,21) else r
        if item=='bag':
            for z in (-.052,.052):
                add(at+[0,-.061,z],(.023,.16,.022),CREAM)
            add(at+[0,-.23,0],(.23,.29,.26), (104,157,182),ROUND)
            add(at+[0,-.15,0],(.19,.08,.22), (145,190,204))
        else:
            add(at+[0,-.17,0],(.01,.36,.01),CREAM)
            for i in range(6):
                add(at+[.02,-.06-i*.052,(-1)**i*.032],(.073,.135,.062),(197,39,22),ROUND)
    elif item=='crate':
        width = max(.27,abs(r[2]-l[2]))
        for side in (-1,1):
            add(mid+[0,0,side*width/2],(.28,.19,.02),WOOD)
            for y in (-.07,0,.07):
                add(mid+[side*.14,y,0],(.02,.05,width),WOOD)
            for j in (-1,0,1):
                add(mid+[side*.064,.06,j*.1],(.13,.135,.12),(197,63,24),ROUND)
    elif item in ('cloth','paper','parcel','list','rag','note','coin'):
        if item=='coin':
            for i in range(3):
                add(l+[.086,.059,.038*i-.038],(.044,.018,.044),(245,190,47),ROUND)
        elif item=='note':
            for i in range(3):
                add(r+[.082+i*.017,.032+i*.025,0],(.096,.008,.163),(155,198-i*14,139),tilt=.43+i*.24)
        else:
            wide = max(.17,abs(r[2]-l[2]))
            at = r if item=='rag' else mid
            tilt = {'list':1.12, 'cloth':-.8+.42*math.sin(phase*math.tau*2), 'paper':-.45}.get(item,0.)
            add(at,(.19,.12 if item=='parcel' else .023,wide),CREAM,tilt=tilt)
            for j in (-1,1):
                add(at+[j*.062*math.cos(tilt),j*.062*math.sin(tilt)+.012,0],
                    (.016,.006,wide), (126,56,48),tilt=tilt)
    else:
        color = dict(apple=(197,36,19),melon=(65,136,54),pair=(250,129,20),
                     lemon=(246,208,38),pepper=(199,45,20))[item]
        for hand in ((r,l) if item=='pair' else (mid if clip==15 else l if clip==31 else r,)):
            at = hand+([.105,.043,0] if item=="apple" else [.052,.056,0])
            h = .232 if item=='melon' else .17 if item=='pepper' else .109
            w = .25 if item=='melon' else .108
            add(at,(w,h,w),color,ROUND)
            add(at+[0,h*.5,0],(.017,.036,.016),LEAF)
    xyz = np.concatenate([p for p,_ in parts]).astype(np.float32)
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
