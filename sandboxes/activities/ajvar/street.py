"""Shared street props for the ajvar crew, lit by the city's object shader."""
import math
import numpy as np
import pyray as rl
import gl3d
from surfacepack import EXPANDED
from . import models as M


def build(part):
    m = M.Mesh()
    if part in ("stove","pan"):
        m = M.stove() if part=="stove" else M.pan()
        if part=="stove":
            # Use the shut door over the orange opening on the cold stove.
            m.box((0,-97,241),(145,75,7),M.IRON)
            m.bar((45,-90,242),(45,-90,266),6,M.STEEL)
        else:
            m.turn([(0,-13),(173,-13),(173,-10),(0,-10)],(174,49,15),sides=48)
    elif part=="crate":
        for i in range(5):
            m.box((0,-.015,.09*(i-2)),(.535,.03,.085),(166,111,61))
        for side in (-1,1):
            for i in range(3):
                m.box((0,-.07-i*.081,side*.202),(.5,.064,.026),(158,107+i*6,59))
                m.box((side*.252,-.07-i*.081,0),(.026,.064,.43),(168,118,71))
            for z in (-.166,.166):
                m.box((side*.209,-.14,z),(.054,.259,.055),(126,87,46))
    elif part=="door":
        for i in range(8):
            m.box((.055+.11*i,.91,0),(.108,1.8,.065),(65+i%3*6,91+i%3*7,73))
        for h in (.28,1.5):
            m.box((.44,h,-.05),(.86,.114,.05),(60,76,62))
            m.box((.13,h,-.082),(.32,.048,.014),M.IRON)
            m.bar((0,h-.065,-.076),(0,h+.065,-.076),.025,M.STEEL)
            for x in (.035,.24,.8):
                m.bar((x,h,-.08),(x,h,-.097),.011,M.STEEL)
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


def draw(cache,part,at,angle,scale=1.):
    if part not in cache:
        cache[part] = build(part)
    rl.rl_disable_backface_culling()
    try:
        rl.draw_model_ex(cache[part],at,(0,1,0),-math.degrees(angle),(scale,)*3,rl.WHITE)
    finally:
        rl.rl_enable_backface_culling()
