"""Short-coated, broad-headed courtyard dog. The long axis of each bone is +X."""
import math
import numpy as np
import pyray as r
import gl3d
from .street import V

# Base, mask, socks and collar.
COATS=(
    ((179,112,62),(93,49,35),(254,235,202),(205,36,55)),
    ((69,62,69),(34,31,40),(240,230,212),(232,151,35)),
    ((227,211,182),(129,72,48),(254,242,219),(33,142,154)),
    ((107,115,131),(65,68,85),(246,231,211),(208,64,35)))
DARK=(27,20,28)
BRASS=(246,176,68)
STEEL=(168,174,186)


def build(hood,shader,low):
    fur,mask,cream,leather=COATS[hood%4]
    parts=[]
    count=10 if low else 16
    a=np.arange(count)*math.tau/count
    # A cross-section is distance, vertical centre, height and width radii.
    # Shared normals at the seams keep the transitions round in grazing light.
    def loft(bone,profile,color,z=0,square=1.,metal=False):
        x,y,h,w=np.array(profile,float).T[:,:,None]
        def bend(v):
            return np.sign(v)*abs(v)**square
        p=np.stack((x+0*a,y+h*bend(np.cos(a)),z+w*bend(np.sin(a))),axis=2)
        n=np.cross(np.roll(p,-1,1)-np.roll(p,1,1),np.gradient(p,axis=0))
        n/=np.maximum(1e-10,np.linalg.norm(n,axis=2,keepdims=True))
        rgb=np.broadcast_to(color,p.shape).copy()
        # A tapered bib runs up the brisket, and a white blaze up the nose.
        if bone==0:
            rgb[(p[:,:,0]>.43)&(abs(p[:,:,2])<.075)]=cream
        if bone==1 and color==fur:
            rgb[(p[:,:,1]<-.1)&(abs(p[:,:,2])<.075)]=cream
        if bone==2 and color==fur and z==0:
            rgb[(p[:,:,0]>.025)&(p[:,:,1]>.005)&(abs(p[:,:,2])<.033)]=cream
        v=np.concatenate((p,n,rgb),axis=2).reshape(-1,9)
        i=np.arange((len(x)-1)*count)
        j=i+1-(i%count==count-1)*count
        idx=np.stack((i,j,i+count,j,j+count,i+count),1).ravel()
        parts.append(np.column_stack((v[idx],np.full(len(idx),bone),np.full(len(idx),255 if metal else 0))))

    def oval(bone,x,y,z,l,h,w,c,metal=False):
        loft(bone,[(x+l*math.sin(t),y,h*math.cos(t),w*math.cos(t))
                   for t in np.linspace(-1.565,1.565,6 if low else 9)],c,z,metal=metal)

    # Rump, tucked waist, deep ribs and brisket.
    loft(0,[(-.157,0,.005,.006),(-.13,0,.086,.093),(-.066,.013,.141,.142),
            (.015,.022,.151,.146),(.135,.031,.127,.122),(.235,.005,.163,.149),
            (.34,-.024,.194,.169),(.423,-.025,.18,.157),(.491,-.026,.129,.124),
            (.523,-.016,.046,.054),(.526,-.01,.003,.004)],fur)
    loft(1,[(-.07,0,.12,.133),(.03,.004,.175,.164),(.16,0,.132,.135),(.261,0,.109,.098)],fur)
    # A raised leather band and its rolled edges. The brass disc sits below the throat.
    loft(1,[(.115,0,.14,.145),(.124,0,.157,.156),(.176,0,.145,.149),(.181,0,.12,.123)],leather)
    for x,rad in ((.124,.157),(.172,.15)):
        loft(1,[(x-.005,0,rad-.003,rad-.003),(x,0,rad+.002,rad+.002),
                (x+.005,0,rad-.003,rad-.003)],DARK)
    for t in np.arange(10)*math.pi/5:
        oval(1,.148,.152*math.cos(t),.154*math.sin(t),.011,.011,.011,BRASS,True)
    oval(1,.12,-.169,0,.032,.011,.032,BRASS,True)

    # Temple, stop and short muzzle with a squared nose leather.
    loft(2,[(-.139,0,.005,.006),(-.117,.012,.077,.089),(-.068,.022,.124,.141),
            (.022,.02,.137,.157),(.088,.012,.124,.141),(.128,.001,.083,.101),
            (.153,-.014,.055,.073),(.157,-.013,.003,.004)],fur,square=.83)
    loft(2,[(.09,-.03,.047,.075),(.139,-.018,.063,.101),(.208,-.026,.061,.092),
            (.231,-.029,.03,.075),(.232,-.023,.003,.003)],cream,square=.75)
    loft(2,[(.193,.007,.023,.04),(.22,.011,.035,.057),(.242,.01,.031,.051),
            (.248,.009,.021,.036),(.25,.01,.003,.004)],(33,28,33),square=.68,metal=True)
    # Jaw and tongue rotate about the hinge behind the lip.
    oval(3,.128,-.056,0,.108,.043,.088,DARK)
    oval(3,.135,-.078,0,.089,.028,.075,cream)
    loft(3,[(.14,-.053,.009,.028),(.19,-.053,.016,.045),(.228,-.061,.014,.042),
            (.25,-.078,.011,.036),(.259,-.087,.004,.012)],(237,99,117))
    for k in (-1,1):
        oval(2,.019,-.026,k*.09,.109,.083,.079,fur)
        oval(2,.166,-.042,k*.051,.074,.054,.063,cream)
        oval(2,.245,.013,k*.031,.005,.009,.012,(8,7,9))
        # Folded rose ears with a soft inner lip and a dark rim.
        loft(2,[(-.143,.047,.004,.004),(-.113,.081,.039,.037),(-.064,.125,.054,.047),
                (-.012,.133,.036,.045),(.011,.096,.014,.012)],mask,k*.117,.72)
        loft(2,[(-.124,.055,.003,.004),(-.078,.096,.025,.018),
                (-.043,.125,.016,.013),(-.021,.134,.002,.003)],(143,81,66),k*.149)
        # Eye patch, brow, lid, iris and pinpoint reflection.
        oval(2,.082,.043,k*.109,.062,.047,.039,mask)
        oval(2,.084,.08,k*.104,.055,.019,.036,fur)
        oval(2,.117,.042,k*.132,.027,.02,.021,DARK)
        oval(2,.129,.042,k*.139,.017,.016,.014,(148,80,31),True)
        oval(2,.138,.043,k*.144,.011,.013,.01,(13,10,14),True)
        oval(2,.142,.051,k*.15,.004,.004,.004,(255,255,248),True)
        if not low:
            for x,y in ((.176,-.04),(.194,-.026),(.194,-.05)):
                oval(2,x,y,k*.111,.003,.003,.003,DARK)

        # The hind legs flex at the knee and the hock. Elbows bend the other way.
        loft(4,[(-.11,0,.015,.012),(-.055,0,.087,.07),(.03,0,.119,.086),
                (.116,0,.096,.069),(.186,0,.059,.046),(.218,0,.012,.014)],fur,k*.094)
        loft(5,[(-.035,0,.018,.02),(.01,0,.068,.058),(.103,0,.051,.041),
                (.203,0,.039,.037),(.238,0,.008,.01)],fur,k*.105)
        oval(6,0,.041,k*.105,.04,.067,.039,fur)
        fore=7 if k<0 else 10
        loft(fore,[(-.105,0,.018,.017),(-.042,0,.083,.063),(.049,0,.085,.065),
                   (.124,0,.061,.048),(.184,0,.051,.046),(.218,0,.016,.018)],fur)
        loft(fore+1,[(-.038,0,.012,.011),(0,0,.052,.045),(.077,0,.043,.039),
                     (.18,0,.03,.029),(.2,0,.009,.011)],fur)
        for bone,z in ((6,k*.105),(fore+2,0)):
            oval(bone,.018,-.015,z,.058,.044,.048,cream)
            for toe in (-1,0,1):
                oval(bone,.067-.01*abs(toe),-.034,z+toe*.03,.039,.028,.02,cream)
                if not low:
                    oval(bone,.102-.011*abs(toe),-.041,z+toe*.03,.01,.007,.008,mask)

    loft(13,[(-.03,0,.038,.038),(.04,0,.032,.032),(.18,0,.021,.021),(.201,0,.017,.017)],fur)
    loft(14,[(-.02,0,.019,.019),(.09,0,.015,.015),(.184,0,.006,.006),(.196,0,.002,.002)],mask)
    mesh=np.concatenate(parts)
    model=gl3d.make_model(mesh[:,:3],mesh[:,9:11],mesh[:,[6,7,8,10]],mesh[:,3:6])
    model.materials[0].shader=shader
    return model



# A call, a short answer and two single accents across eight bars.
BARKS={6:0,7:1,19:0,30:1}


def pose(beat,clock=None):
    """Keep the back toes and supporting forepaw planted throughout the trick."""
    phase=beat%8
    u=max(0.,min(1.,phase-1,6.6-phase))
    sit=u*u*(3-2*u)
    lift=math.sin(math.pi*max(0.,min(1.,(phase-2.2)/2.6)))**2
    # The trick is offset by crew. The head and jaw follow the actual record.
    groove=beat if clock is None else clock
    pulse=math.sin(math.tau*groove)
    bark=0.
    if clock is not None and int(clock)%32 in BARKS:
        bark=math.sin(math.pi*min(1.,(clock%1)/.4))**2
    breath=.007*math.sin(beat*math.pi)+.011*pulse+.012*bark
    hip=(-.2-.04*sit,.39-.214*sit,0)
    shoulder=(.175-.078*sit,.423+.024*sit+breath,0)
    head=(.321-.157*sit+.03*bark,.625+.074*sit+breath+.012*pulse+.021*bark,0)
    bones=np.zeros((15,3,4),'f')
    def axis(b,p,theta,yaw=0.,scale=1.):
        # Left of the circle, facing the handler.
        c,s=math.cos(theta),math.sin(theta)
        a,d=math.cos(yaw),math.sin(yaw)
        bones[b]=((-a*c*scale,a*s,-d,-2.62-p[0]),
                  (s*scale,c,0,p[1]),(d*c*scale,-d*s,-a,1.39-p[2]))
    def span(b,p,q,length):
        x,y=q[0]-p[0],q[1]-p[1]
        axis(b,p,math.atan2(y,x),scale=math.hypot(x,y)/length)

    span(0,hip,shoulder,.375)
    span(1,shoulder,head,.25)
    look=.24+.28*math.sin(math.pi*beat*.5+.3)-.47*lift
    chin=.02+.17*sit+.12*lift+.084*pulse+.22*bark
    axis(2,head,chin,look)
    axis(3,head,chin-.18-.034*math.cos(beat*math.tau)-.32*bark,look)
    knee=(-.094+.022*sit,.237-.1*sit,0)
    hock=(-.272,.119-.04*sit,0)
    span(4,hip,knee,.186)
    span(5,knee,hock,.21)
    axis(6,(-.266,.062,0),0)
    for i,k in ((7,-1),(10,1)):
        raise_paw=lift if k<0 else 0
        z=.111*k
        top=(shoulder[0]+.018,shoulder[1]-.03,z)
        foot=(.188+.218*raise_paw,.062+.27*raise_paw,z)
        # Solve the elbow from the shoulder and wrist, bending rearward.
        dx,dy=foot[0]-top[0],foot[1]-top[1]
        offset=math.sqrt(max(0.,.19**2/(dx*dx+dy*dy)-.25))
        elbow=(top[0]+.5*dx+dy*offset,top[1]+.5*dy-dx*offset,z)
        span(i,top,elbow,.19)
        span(i+1,elbow,foot,.19)
        axis(i+2,foot,-.44*raise_paw)
    wag=.62*math.sin(math.pi*groove)+.13*pulse
    root=(hip[0]-.094,hip[1]+.035,0)
    tilt=math.pi-.18+.32*sit
    axis(13,root,tilt,wag)
    tip=(root[0]+.19*math.cos(tilt)*math.cos(wag),root[1]+.19*math.sin(tilt),
         -.19*math.cos(tilt)*math.sin(wag))
    axis(14,tip,tilt-.45+.46*sit,wag+.26*math.sin(beat*5.5-.65))
    return bones


def draw(stage,hand,beat,clock):
    bones=pose(beat,clock)
    r.set_shader_value_v(stage.shader,stage.loc['bones'],r.ffi.cast('void *',r.ffi.from_buffer(bones)),
                         r.SHADER_UNIFORM_VEC4,45)
    if not stage.low:
        stage.mode(2,1)
        r.draw_model(stage.dog,(0,0,0),1,r.WHITE)
    for i in (6,9,12):
        foot=bones[i,:,3]
        if foot[1]<.13:
            for z in ((-.105,.105) if i==6 else (0.,)):
                x=foot[0]-.034
                r.draw_cylinder_ex((x,.001,foot[2]+z),(x,.003,foot[2]+z),.083,.081,12,(18,13,18,98))
    stage.mode(2)
    r.draw_model(stage.dog,(0,0,0),1,r.WHITE)

    # Take the slack down from a ring on the side of the collar, clear of the muzzle.
    clip=bones[1]@np.array([.146,-.06,-.145,1])
    r.draw_sphere_ex(V(*clip),.018,6,8,(*BRASS,255))
    n=14
    u=np.linspace(0.,1.,n+1)[:,None]
    points=clip+(hand-clip)*u-u*(1-u)*[0.,.86,-.18]
    if stage.low:
        for a,b in zip(points,points[1:]):
            r.draw_cylinder_ex(V(*a),V(*b),.007,.007,5,(108,110,127,255))
        return
    # Alternating links follow the local tangent. The back edge stays in shade.
    cross=np.cross(np.diff(points,axis=0),np.tile(((0,0,1),(0,1,0)),(n//2,1)))
    cross*=.013/np.maximum(np.linalg.norm(cross,axis=1,keepdims=True),.001)
    for a,b,off in zip(points,points[1:],cross):
        step=(b-a)*.16
        corners=(a-step,a+step+off,b-step+off,b+step,b-step-off,a+step-off,a-step)
        for i,(p,q) in enumerate(zip(corners,corners[1:])):
            color=((126,130,148),STEEL,(214,216,221),(117,119,135),(65,66,79),(84,85,96))[i]
            r.draw_cylinder_ex(V(*p),V(*q),.0055,.0055,5,(*color,255))
