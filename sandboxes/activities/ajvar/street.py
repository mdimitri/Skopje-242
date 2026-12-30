"""Shared street props for the ajvar crew, lit by the city's object shader."""
import math
import numpy as np
import pyray as rl
import gl3d
from surfacepack import EXPANDED
from . import models as M


def flower_band(m):
    # Low relief enamel daisies follow the tapered side of the pan.
    for i in range(12):
        basis = M.rot(1,i*math.pi/6)@M.rot(0,.17)
        centre = M.rot(1,i*math.pi/6)@np.array((0,-54,183.5))
        for k in range(7):
            a = k*math.pi/3
            pos = centre if k==6 else centre+basis@np.array((15*math.cos(a),15*math.sin(a),0))
            color = M.BRASS if k==6 else M.CREAM if i%2 else (219,79,59)
            axes = basis@M.rot(2,a)@np.diag((7,7,2) if k==6 else (9,5,1.8))
            m.turn([(0,-1),(.85,-.6),(1,0),(.85,.6),(0,1)],color,origin=pos,basis=axes,sides=12)


def build(part):
    m = M.Mesh()
    if part in ("stove","pan"):
        m = M.stove() if part=="stove" else M.pan()
        if part=="stove":
            door = M.door()
            m.parts.extend((p+(-73,-97,245),uv,col,n) for p,uv,col,n in door.parts)
            for h in (-124,-72):
                m.bar((-75,h-10,248),(-75,h+10,248),6,M.STEEL)
            for i in range(18):
                a = i*math.pi/9
                u,v = math.sin(a),math.cos(a)
                m.bar((224*u,-59,224*v),(230*u,-59,230*v),3.7,M.STEEL,n=12)
        else:
            flower_band(m)
            m.turn([(0,-13),(173,-13),(173,-10),(0,-10)],(174,49,15),sides=48)
            for h,r in ((-21,189),(-87,177)):
                m.turn([(r-2,h-2),(r+2,h),(r+2,h+2),(r-2,h+4)],M.CREAM,sides=80)
    elif part=="crate":
        # Open slatted crate with rounded rope handles, recessed nails and wire bindings.
        for i in range(5):
            m.box((0,-.243,.09*(i-2)),(.535,.03,.085),(166,111,61))
        for side in (-1,1):
            for i in range(3):
                y = -.039-i*.076
                m.box((0,y,side*.202),(.5,.064,.026),(158,107+i*6,59))
                m.box((side*.252,y,0),(.026,.064,.43),(168,118,71))
                for k in (-1,1):
                    for dy in (-.016,.016):
                        m.bar((.21*k,y+dy,side*.212),(.21*k,y+dy,side*.218),.006,M.IRON)
                        m.bar((side*.26,y+dy,.164*k),(side*.268,y+dy,.164*k),.006,M.STEEL)
            for z in (-.166,.166):
                m.box((side*.209,-.124,z),(.054,.245,.055),(126,87,46))
            for j in range(15):
                def node(n):
                    a = n*math.pi/15
                    return side*(.26+.034*math.sin(a)),-.05+.077*math.sin(a),.081*math.cos(a)
                m.bar(node(j),node(j+1),.009,(202,160+7*(j%3),97),n=10)
    elif part=="door":
        for i in range(8):
            m.box((.055+.11*i,.91,0),(.108,1.8,.065),(65+i%3*6,91+i%3*7,73))
        for h in (.28,1.5):
            m.box((.44,h,-.05),(.86,.114,.05),(60,76,62))
            m.box((.13,h,-.082),(.32,.048,.014),M.IRON)
            m.bar((0,h-.065,-.076),(0,h+.065,-.076),.025,M.STEEL)
            for x in (.035,.24,.8):
                m.bar((x,h,-.08),(x,h,-.097),.011,M.STEEL)
        for x in (.12,.76):
            for h in (.28,1.5):
                m.bar((x,h,.033),(x,h,.043),.012,M.STEEL)
        m.box((.776,.83,-.044),(.082,.196,.035),M.IRON)
        m.bar((.77,.88,-.055),(.77,.88,-.12),.018,M.BRASS)
        m.bar((.77,.88,-.12),(.63,.88,-.12),.018,M.BRASS)
    elif part=="roof":
        m.box((0,2.14,.86),(2.09,.075,2.44),(79,73,66),basis=M.rot(0,.085))
        for i in range(26):
            x = i*.08-1
            m.bar((x,2.28,-.35),(x,2.08,2.06),.026,(99,97,88),n=8)
        m.box((0,2.19,-.36),(2.13,.14,.05),(69,68,64))
        m.box((0,2.03,-.08),(.19,.13,.13),M.IRON)
        m.box((0,2.,-.154),(.147,.08,.04),(255,196,93))
    elif part=="pepper" or part=="roast":
        a,t = np.meshgrid(np.linspace(0,math.tau,81),np.linspace(0,1,73))
        r = .055*(1.-t**2)**.72*np.minimum(1,t*10)**.38
        r *= 1+.123*np.cos(3*a+4*t)+.028*np.sin(29*t+2*a)
        p = np.stack((r*np.cos(a)+.045*t*t,.83*r*np.sin(a),.214*t),axis=-1)
        m.surface(p,(203,40,25) if part=="roast" else (227,47,26),0)
        m.bar((0,0,.014),(0,0,-.012),.019,M.GREEN)
        m.bar((0,0,-.01),(-.012,.013,-.052),.007,M.GREEN)
        if part=="roast":
            for j in range(6):
                b = j*9+11
                m.surface(p[b:b+5+j,14:26+j],(57,30,22),0,(0,.001,0))
    else:
        # Plastered walls, exposed stone plinth, dark stairwell and louvred vent.
        for side in (-1,1):
            m.box((side*.83,.93,.91),(.14,2.25,1.86),(192,178,146))
            m.box((side*.686,.96,0),(.43,2.25,.13),(204,188,154))
            m.box((side*.465,.93,-.068),(.06,1.89,.072),(83,71,55))
            m.box((side*.84,.085,.91),(.18,.47,1.94),(117,110,97))
            m.box((side*.692,.085,-.04),(.43,.47,.16),(125,118,104))
            for i in range(6):
                m.box((side*.913,1.42+.048*i,.61),(.047,.031,.61),(71,70,62))
        m.box((0,.94,1.78),(1.6,2.21,.17),(103,94,83))
        m.box((0,2.018,.01),(1.78,.366,.17),(182,168,139))
        m.box((0,2.078,.9),(1.79,.138,1.85),(127,117,99),basis=M.rot(0,.085))
        m.box((0,.94,1.62),(1.54,2.23,.04),(27,22,18))
        m.box((0,.056,.78),(1.53,.1,1.58),(41,33,26))
        for i in range(5):
            m.box((0,.114+i*.004,.19+i*.29),(.91,.018,.023),(114-i*17,98-i*14,76-i*11))
        for side in (-1,1):
            m.bar((side*.52,.84,.09),(side*.52,.27,1.55),.024,(94,72,48))
        # Individual uneven plinth stones and projecting mortar joints.
        for side in (-1,1):
            for row in range(3):
                for i in range(8):
                    col = 107+(i*19+row*13)%31
                    m.box((side*.922,.044+row*.103,.095+i*.229),(.034,.096,.222),(col,col-9,col-21))
            for i in range(18):
                z = i*.102
                m.bar((side*.924,1.96,z),(side*.946,1.96,z),.014,M.IRON,n=13)
    for i,(_,_,_,n) in enumerate(m.parts):
        if len(n)==6 and i%2==0:
            n *= -1
    pos,uv,col,norm = (np.concatenate(a) for a in zip(*m.parts))
    col[:,3] = 255
    role = {"door":"wood","crate":"wood","shed":"plaster","roof":"roof"}.get(part,"metal")
    # Keep grain at the same scale across neighbouring boards and under the eaves.
    xyz = pos*.0024 if part in ("stove","pan") else pos
    uv = np.where((abs(norm[:,1])>.7)[:,None],xyz[:,[0,2]],
                  np.where((abs(norm[:,0])>.7)[:,None],xyz[:,[2,1]],xyz[:,[0,1]]))
    col[:,:3] = np.clip(col[:,:3]*1.45*(.83+.17*norm[:,1:2]),0,255)
    model = gl3d.make_model(pos,uv,col,norm)
    texture = rl.load_texture(str(EXPANDED/(role+"_04.jpg")))
    rl.gen_texture_mipmaps(rl.ffi.addressof(texture))
    rl.set_texture_filter(texture,rl.TEXTURE_FILTER_TRILINEAR)
    gl3d.set_texture(model,texture)
    return gl3d.object_detail(model,role,3)


def prepare(cache, tick):
    """Upload all phases before play. The first visible courtyard can be mid-batch."""
    for part in ("stove","shed","roof","door","crate","pepper","roast","pan"):
        if part not in cache:
            cache[part] = build(part)
            tick()


def draw(cache,part,at,angle,scale=1.):
    if part not in cache:
        cache[part] = build(part)
    rl.rl_disable_backface_culling()
    try:
        rl.draw_model_ex(cache[part],at,(0,1,0),-math.degrees(angle),(scale,)*3,rl.WHITE)
    finally:
        rl.rl_enable_backface_culling()
