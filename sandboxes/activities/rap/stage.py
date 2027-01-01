"""Practice courtyard. Skin the street cast with the game's own IK and hand sockets."""
from functools import lru_cache
import math
import random

import numpy as np
import pyray as r
import font
import gl3d
import vehicles
import heromesh as h

from sandboxes.activities.rap.paint import PANEL, backdrop, paint
from sandboxes.activities.rap import breaking, sidelines, pitbull
from sandboxes.activities.rap.breaking import ease
from sandboxes.activities.rap.street import PAINT, details, furniture, unit_box, deck, rod, BLACK, GOLD, RED, STEEL
from sandboxes.activities.rap.battle import HERE, CREWS

V = r.Vector3
UP = V(0,1,0)
MALE = ('Jogger','Telefonash','Teretana Brat','Influenser','Dostavuvach','bilder','srednoskolec','navivac','Student','Hipster')
FEMALE = ('fitka','Muzicharka','Trenerka','Studentka','Navivachka','Maratonka','Blogerka','Programerka','Trendseterka','Cvekarka','Mehanicharka')
# Three MCs, platter, percussion, floor, two regulars
CAST = ('fmfmffmf','mfmffmmf','fmfmfffm','mfmfmfmm','mfmfmffm','fmfmmfmf','mfmfmffm',
        'fmffmmmf','mfmmfmfm','fmfmfmff','mfmmmffm','fmfmmffm','mfmfmmff',
        'fmmmmffm','mfffmfmf','fmmfmfmf','mfffmmfm','fmmmmffm')


def streetwear(key,tier,base,pop,tint):
    """Ring profiles follow the same joint matrices as the hands and shoes."""
    joints=h.rig(key).J
    count=12 if tier==1 else 20
    theta=np.arange(count)*math.tau/count
    indices=np.arange(count)
    triangles=np.stack((indices,indices+count,(indices+1)%count,
                        (indices+1)%count,indices+count,(indices+1)%count+count),1).flatten()
    parts=[]
    def tube(start,end,bones,profile):
        axis=end-start
        side=np.cross(axis,[0,0,1])
        side/=np.linalg.norm(side)
        u=np.outer(np.cos(theta),side)
        v=np.outer(np.sin(theta),[0,0,1])
        normal=u+v
        b1,b2=(h.BONES.index(b) for b in bones)
        panel=1+tint if bones[0]=='pelvis' else 0
        prev=None
        for t,width,depth,weight,shade in profile:
            ring=start+axis*t+u*width+v*depth
            data=np.column_stack((ring,normal,np.arange(count)/count,np.full(count,t),
                                  np.tile((*shade,panel,b1,b2,weight,0),(count,1))))
            if prev is not None:
                # Duplicate the edge for a hard screen-printed colour change.
                prev[:,8:11]=shade
                parts.append(np.vstack((prev,data))[triangles])
            prev=data
    pants=[(30,34,52),(52,72,98),(47,42,61),(94,76,56)][tint%4]
    stripe=pop if tint%3 else (246,238,206)
    width=abs(joints['arm1'][0])+.064
    trim=pop if tint%3==0 else base
    band=stripe if tint%3==0 else base
    tube(joints['pelvis'],joints['head'],('pelvis','torso'),[
        (-.17,width*.92,.174,0,base),(-.12,width,.182,0,trim),
        (.13,width,.181,.12,base),(.39,width*.96,.17,.7,base),
        (.46,width,.174,.82,trim),(.52,width,.177,.94,band),
        (.78,width+.01,.188,1,base),(.89,width*.88,.14,1,base),
        (.97,.102,.107,1,base),(1.04,.096,.095,1,pop)])
    for a in ('-1','1'):
        tube(joints['foot'+a],joints['thigh'+a],('calf'+a,'thigh'+a),[
            (-.08,.089,.092,0,pants),(.02,.096,.107,0,pants),
            (.08,.11,.128,0,stripe),(.17,.115,.141,0,pants),
            (.43,.103,.119,.08,pants),(.57,.114,.132,.79,pants),
            (.84,.125,.147,1,pants),(1.22,.119,.149,1,pants)])
        tube(joints['hand'+a],joints['arm'+a],('fore'+a,'arm'+a),[
            (-.02,.054,.054,0,base),(.13,.066,.071,0,pop),
            (.25,.083,.086,0,base),(.45,.088,.09,.08,base),
            (.57,.096,.094,.92,base),(.68,.098,.097,1,stripe),
            (.8,.102,.101,1,pop),(1,.102,.105,1,base),(1.17,.063,.071,1,base)])
    return np.vstack(parts)


def actor(key, shader, atlas, tier, tint):
    m = h.model(key,tier)
    f = m.faces[True]
    order = np.argsort(m.weight,axis=1)[:,-2:]
    w = np.take_along_axis(m.weight,order,axis=1)
    skin = np.column_stack((order[:,1],order[:,0],w[:,0]/w.sum(axis=1),m.jaw))
    col = m.rgb.copy()
    # Resize clothes in bind space only. The hand sockets and shoes keep their scale.
    material=np.array(m.materials)
    pos=m.pos.copy()
    top=np.isin(material,['Top','Hood'])
    pants=material=='Legs'
    base,pop=[
        ((213,55,47),(255,216,90)), ((36,154,168),(212,255,124)),
        ((247,155,27),(34,46,87)), ((74,54,170),(54,235,219)),
        ((196,45,125),(255,186,58)), ((41,104,75),(251,231,173)),
        ((32,40,67),(255,94,46)), ((218,205,172),(116,55,163)),
        ((86,58,139),(232,246,79))][tint]
    col[top]=base
    col[np.isin(material,['Hat','Shoe'])]=base
    col[np.isin(material,['Trim','Brim','Laces','Accent'])]=pop
    col[pants]=[(39,46,62),(61,75,94),(49,47,49),(94,83,66)][tint%4]
    wear=streetwear(key,tier,base,pop,tint)
    # Retain heads, shoes, hands and accessories. Remove clothes under the new shell.
    bone=order[:,1]
    covered=~np.isin(bone,[h.BONES.index(b) for b in ('head','foot1','foot-1','hand1','hand-1')])
    covered &= ~np.isin(material,['Hat','Hood','Hair','Brim','Shoe','Sole','Laces','ShoeTrim'])
    keep=np.repeat(~covered[f].reshape(-1,3).all(1),3)
    tex=m.uv[True][keep]
    f=f[keep]
    mesh = r.Mesh()
    mesh.vertexCount=len(f)+len(wear)
    mesh.triangleCount=mesh.vertexCount//3
    arrays = []
    for field,a in [('vertices',pos[f]),('normals',m.nrm[f]),('texcoords',tex),
                    ('colors',np.column_stack((col[f],np.full(len(f),255)))),('tangents',skin[f])]:
        offset={'vertices':0,'normals':3,'texcoords':6,'colors':8,'tangents':12}[field]
        a=np.vstack((a,wear[:,offset:offset+a.shape[1]]))
        byte = field == 'colors'
        arrays.append(np.ascontiguousarray(a,np.uint8 if byte else np.float32))
        setattr(mesh,field,r.ffi.cast('unsigned char *' if byte else 'float *',r.ffi.from_buffer(arrays[-1])))
    r.upload_mesh(r.ffi.addressof(mesh),False)
    mesh.vertices=mesh.normals=mesh.texcoords=mesh.colors=mesh.tangents=r.ffi.NULL
    model = r.load_model_from_mesh(mesh)
    gl3d.set_texture(model,atlas)
    model.materials[0].shader=shader
    return model


def courtyard(hood,shader):
    rng = random.Random(hood)
    tri,normals=unit_box()
    parts,colors = [],[]

    def block(x,y,z,w,b,d,c,glass=False):
        parts.append(tri*(w,b,d)+(x,y,z))
        colors.append((*c,255 if glass else 180))

    block(0,-.08,0,48,.16,48,(154,142,127))
    for side in (-1,1):
        for axis in (0,1):
            def wall(x,y,depth,w,height,d,color,glass=False):
                # Leave room for the follow camera behind the player at the far end.
                z=side*(11+axis*4+depth)+(5 if side>0 and not axis else 0)
                if axis:
                    block(z,y,x,d,height,w,color,glass)
                else:
                    block(x,y,z,w,height,d,color,glass)
            paint = PAINT[(hood+axis+side)%6]
            for i in range(-5,6):
                x=i*3.1
                levels=6+((hood+i//4+axis)%4)
                wall(x,levels*1.45,2,3.1,levels*2.9,4,(181,172,154) if i%4 else paint)
                wall(x,.7,-.02,3.1,1.4,.15,(94,91,87))
                for j in range(levels):
                    y=j*2.9+1.6
                    wall(x,y,-.09,2.13,1.67,.16,(222,215,193))
                    wall(x,y,-.19,1.95,1.5,.08,(48,72,83),True)
                    wall(x-.28,y,-.26,.06,1.55,.09,(221,218,206))
                    if i%3==0:
                        wall(x,y-.88,-.7,3,.16,1.6,(170,161,142))
                        wall(x,y-.45,-1.45,3,.78,.12,paint)
                        wall(x,y,-1.46,3,.05,.06,(41,48,53))
                    elif rng.random()<.38:
                        wall(x+.77,y-.99,-.35,.73,.45,.4,(206,202,182))
                        for k in range(5):
                            wall(x+.8,y-1.11+k*.06,-.57,.54,.028,.03,(64,66,69))
                    if rng.random()<.32:
                        wall(x,y+.62,-.25,2,.48,.06,(152,140,126))
    furniture(block,hood)
    for x in (-4.65,4.65):
        block(x,.22,-3.6,2.3,.44,1.6,(113,105,98))
        block(x,.446,-3.6,2.16,.025,1.45,(76,89,48))
        block(x,1.86,-3.6,.24,3.1,.27,(91,65,42))
        for i in range(6):
            dx=.24*(1 if i%2 else -1)
            for k in range(4):
                block(x+dx*k,1.93+i*.16+k*.26,-3.6+.2*(i%3-1)*k,.29,.34,.25,(84,62,49))
    # Low concrete wings carry the crew stencil. Keep the centre clear for the DJ.
    block(0,1.05,-4.95,6.1,2.1,.24,(101,94,84))
    for side in (-1,1):
        block(side*3.94,.83,-4.95,1.77,1.66,.25,(158,145,132))
        block(side*3.94,1.69,-4.95,1.83,.07,.29,(91,85,81))
        for _ in range(34):
            x=side*3.94+rng.uniform(-.82,.82)
            b=rng.uniform(.04,.61)
            block(x,1.65-b/2,-4.818,rng.uniform(.012,.08),b,.008,(118,107,93))
    # Small found objects from the neighbourhood set lists.
    iron=(55,59,61)
    wood=(156,102,57)
    cream=(221,204,163)
    accent=PAINT[hood%6]
    for j in range(4):
        x=(-1 if j%2 else 1)*(1.43+j*.14)
        block(x,.085,-1.03,.079,.17,.079,accent if j%2 else cream)
        block(x,.173,-1.03,.082,.009,.082,iron)
    for j in range(68):
        x=rng.choice((-1,1))*rng.uniform(1.3,4)
        block(x,.004,rng.uniform(-2.2,-.4),rng.uniform(.02,.13),.006,.052,rng.choice((cream,iron,wood)))
    details(block,hood)
    # Washing lines, clips, outdoor AC units, and a few lights in occupied flats.
    for side in (-1,1):
        for floor in range(3):
            y=3.35+floor*2.9
            x=side*(2.2+((floor+hood)%3)*2.1)
            block(x,y+1.15,-9.6,3.8,.016,.018,iron)
            for k in range(5):
                hgt=rng.uniform(.36,.78)
                dx=x-1.42+.69*k
                block(dx,y+1.14-hgt*.5,-9.6,.57,hgt,.027,rng.choice((cream,accent,wood,PAINT[3])))
                for clip in (-.21,.21):
                    block(dx+clip,y+1.15,-9.57,.026,.087,.028,wood)
            block(x+side*2.18,y,-9.68,.78,.49,.35,cream)
            for j in range(6):
                block(x+side*2.18,y+.15-.06*j,-9.49,.62,.022,.03,iron)
    # Clusters of small two-sided leaves around the branch tips.
    gen=np.random.default_rng(hood)
    centres=gen.normal(size=(2,22,1,1,3))*(.7,.53,.49)
    centres+=np.array([[-4.65,3.8,-3.6],[4.65,3.8,-3.6]])[:,None,None,None,:]
    leaf=centres+gen.normal(size=(2,22,140,1,3))*(.38,.34,.35)
    offsets=gen.uniform(-1,1,(2,22,140,3,3))*(.27,.20,.25)
    leaves=(leaf+offsets)[:,:,:,[0,1,2,2,1,0]].reshape(-1,3,3)
    N=np.cross(leaves[:,1]-leaves[:,0],leaves[:,2]-leaves[:,0])
    N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),.00001)
    green=gen.uniform(.62,1.4,(len(N),1))*[73,110,45]
    a=np.vstack((np.concatenate(parts),leaves.reshape(-1,3)))
    rgb=np.vstack((np.repeat(colors,36,axis=0),np.repeat(np.column_stack((green,np.full(len(N),180))),3,axis=0)))
    n=np.vstack((np.tile(normals,(len(parts),1)),np.repeat(N,3,axis=0)))
    # Side parking pockets behind the benches, beyond the playable walk strip.
    fleet=('BMW E46 Tjunirana','Golf Dvojka','BMW E36 Bavarka','Zastava Yugo')
    for side in (-1,1):
        car=vehicles.IDS.index(fleet[(hood+(side+1)//2*3)%len(fleet)])
        points,_,paint=gl3d.car_arrays(car,(hood+side+5)%12)
        angle=side*(.21+.04*(hood%3))
        c,sn=math.cos(angle),math.sin(angle)
        points=points@np.array([[c,0,sn],[0,1,0],[-sn,0,c]])+[side*6.82,0,-1.03]
        faces=points.reshape(-1,3,3)
        normal=np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])
        normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),.00001)
        a=np.vstack((a,points))
        n=np.vstack((n,np.repeat(normal,3,axis=0)))
        rgb=np.vstack((rgb,np.column_stack((paint[:,:3],np.full(len(paint),212)))))
    model=gl3d.make_model(a,np.zeros((len(a),2)),rgb,n)
    model.materials[0].shader=shader
    return model


# Hand goals in actor space. Four-count gestures return to the same rest pose.
def gesture(action,a,p):
    wave=math.sin(p)
    nod=math.cos(p)
    left=a<0
    rest=(a*.31,.58,.21)
    return (
        (a*(.06+.14*(1-nod)),1.08,.38),                      # clap
        (a*.36,1.52+.16*wave,.19),                           # both fists
        (.37+.17*wave,1.66,.08) if not left else rest,       # hail
        (-.26,1.34+.16*nod,.42) if left else rest,           # point
        (a*.14,1.42,.19),                                    # call out
        (a*.23,.87,.10),                                     # hands on hips
        (a*.53,.92+.28*a*wave,.22),                          # seesaw
        (a*.16,1.48,.06) if left else rest,                  # listen
        (a*.49,1.67,.04),                                    # wide cheer
        (a*.10,1.65+.08*wave,.19),                           # overhead bounce
        (a*.25,1.22+.14*wave,.46+.13*a*nod),                 # shadow box
        (a*.32,.94+.15*a*wave,.46),                          # drum along
        (a*.18,1.15,.29) if left else (.46,1.34+.2*wave,.23),# salute the MC
        (a*.46,.82,.22+.17*nod),                             # push down
        (a*.08,1.13,.24),                                    # hands to heart
        (a*.26+.22*wave,1.62,.24),                           # sway overhead
        (a*.12,1.33,.33) if not left else (-.48,1.01,.26),   # chin tap
        (a*.24,1.11+.22*wave,.40+.14*nod),                   # roll arms
        (a*.54,1.20,.12),                                    # open arms
        (a*.06,1.43,.31) if left else (.29,1.57,.31),        # gasp
        (a*(.33+.18*nod),1.03,.43),                          # spread the beat
        (a*.45,1.03+.29*wave,.20) if left else rest,         # conduct
        (a*.24,1.31+.25*max(0,nod),.31),                     # fist pump
        (a*.31,.71+.09*wave,.27),                            # low bounce
    )[action]


MOVES=(
    'Indian step','Side rock','Double kick','Two step','Knee pop','Cross rock',
    'Kick ball change','Back rock','Heel dig','Quick shuffle','Salsa back','Double cross',
    'Knee switch','Out step','Criss cross','Front kick',
    'Six step','CC kick','Coffee grinder','Kick through','ZULU spin','Baby sweep','Scissors','Crab freeze',
)+breaking.POWER
# Cross step, forward reach, knee lift, arm sweep, torso twist, footwork speed.
STEPS=(
    (-.24,.29,.12,.17,18,1),(.21,.32,.18,-.16,22,1),
    (-.12,.39,.09,.19,-15,2),(.29,.11,.08,.08,26,1),
    (.04,.23,.32,-.13,9,1),(-.32,.16,.13,.12,29,1),
    (.12,.34,.19,-.18,19,2),(.23,-.15,.10,.14,-18,1),
    (-.10,.44,.12,.08,7,1),(.25,.07,.15,-.20,16,2),
    (.11,-.18,.19,.15,26,1),(-.29,.21,.08,-.13,23,2),
    (.18,.18,.28,.09,-19,1),(.29,.20,.16,.19,11,1),
    (-.26,.32,.15,-.10,17,1),(.07,.38,.22,.20,-14,1),
    (-.11,.20,.28,-.18,14,1),(.24,-.14,.11,.09,-27,2),
    (.18,.27,.12,-.17,6,2),(-.21,.33,.18,.11,-21,1),
    (.12,.12,.29,.19,24,1),(.29,.15,.17,-.12,-26,1),
    (-.23,.20,.14,.08,22,2),(.14,.28,.19,.20,-25,1),
)


# Keep the approach clear down the middle. City crews stay inside the street prop.
ONLOOKERS=((-1.15,-1.62,28),(1.21,-1.72,-31),(-2.95,-.22,54),
           (2.96,-.24,-64),(-.74,-1.07,19),(.5,-1.29,-18))


def mural(hood,target):
    # Paint the name onto the low retaining wall behind the DJ.
    rng=random.Random(hood)
    r.begin_texture_mode(target)
    r.clear_background((76,68,72,255))
    for i in range(7600):
        x,y=rng.randrange(1024),rng.randrange(256)
        r.draw_rectangle(x,y,rng.randrange(1,13),rng.randrange(1,5),(21,20,20,rng.randrange(12,65)))
    accent=backdrop(hood)
    name=CREWS[hood][0].upper()
    size=min(185,94000/max(1,font.measure_text(name,100,'cond')))
    x=(1024-font.measure_text(name,size,'cond'))/2
    for dx,dy,col in ((16,23,accent),(13,19,BLACK),(7,12,BLACK),(-7,1,BLACK),
                      (7,-3,BLACK),(0,-7,BLACK),(0,7,RED),(0,0,GOLD)):
        font.draw_text(name,x+dx,116-size*.55+dy,size,col,'cond')
    # Old roller marks, rain streaks and spots where the render flaked away.
    for _ in range(96):
        u,v=rng.randrange(1024),rng.randrange(256)
        r.draw_rectangle(u,v,rng.randrange(2,12),rng.randrange(27,139),(28,22,18,rng.randrange(24,62)))
        for _ in range(12):
            r.draw_rectangle(u+rng.randrange(-12,13),v+rng.randrange(-8,9),
                             rng.randrange(1,12),rng.randrange(1,6),(123,113,99,rng.randrange(46,189)))
    for _ in range(2800):
        u,v=rng.randrange(1024),rng.randrange(256)
        r.draw_rectangle(u,v,rng.randrange(1,6),rng.randrange(1,4),(43,38,34,rng.randrange(22,108)))
    r.end_texture_mode()
    pos=np.array([[-3,.60,-4.8],[3,.60,-4.8],[3,2.10,-4.8],[-3,2.10,-4.8]])
    ids=[0,1,2,0,2,3]
    wall=gl3d.make_model(pos[ids],np.array([[0,0],[1,0],[1,1],[0,1]])[ids],np.full((6,4),255))
    gl3d.set_texture(wall,target.texture)
    return wall


def shot_number(index,answer,age):
    return (index*2+int(answer)+int(age>=8)*3)%7


def replay_camera(index,answer,age):
    """Cut on the handoff. Keep the two MCs on their sides of the screen."""
    side=-1 if answer else 1
    # Hold a single for a short line. Give long verses a second angle on bar 3.
    shot=shot_number(index,answer,age)
    u=ease((age-8 if age>=8 else age)/8)
    if shot in (0,5):
        # Establish the court, passing above the line of dancers.
        a=side*(.42-.78*u)
        eye=(6.1*math.sin(a),3.1-1.6*u,6.1*math.cos(a))
        aim=(side*.26,.72,.44)
        fov=46-5*u
    elif shot in (1,4):
        # Cross the front of the stage on the mic side. Keep the far MC in frame.
        eye=(-side*(2.18-1.46*u),1.41+.38*u,2.52+.44*u)
        aim=(side*.46,1.06,0.)
        fov=43+5*u
    elif shot==3:
        # Crane down to the break circle on a response.
        eye=(1.6-3.2*u,4.85-1.4*u,4.8+.6*u)
        aim=(0.,.39,.9)
        fov=48
    else:
        # Tight on the mic, with space below the eyes for the subtitles.
        eye=(-side*(.68+.54*u),1.28+.28*u,2.17-.62*u)
        aim=(side*.84,1.16,.02)
        fov=38-4*u
    return r.Camera3D(eye,aim,UP,fov,0)


class Lens:
    """The host draws the HUD onto its own target after this depth-aware pass."""
    def __init__(self,w=1280,h=720):
        from present import _color_target
        self.frame=_color_target(w,h)
        self.depth=r.Texture(r.rl_load_texture_depth(w,h,False),w,h,1,19)
        r.rl_framebuffer_attach(self.frame.id,self.depth.id,r.RL_ATTACHMENT_DEPTH,r.RL_ATTACHMENT_TEXTURE2D,0)
        self.shader=r.load_shader(r.ffi.NULL,str(HERE/'lens.fs'))
        self.ready=r.rl_framebuffer_complete(self.frame.id) and self.shader.id!=r.rl_get_shader_id_default()
        self.loc={k:r.get_shader_location(self.shader,k) for k in ('lens','sceneDepth','aperture','cutFX')}
        r.set_texture_filter(self.frame.texture,r.TEXTURE_FILTER_BILINEAR)
        r.set_texture_wrap(self.frame.texture,r.TEXTURE_WRAP_CLAMP)
        r.set_texture_wrap(self.depth,r.TEXTURE_WRAP_CLAMP)

    def close(self):
        r.unload_render_texture(self.frame)
        r.unload_shader(self.shader)

    def resolve(self,stage):
        cam=stage.camera
        forward=r.vector3_normalize(r.vector3_subtract(cam.target,cam.position))
        def depth(p):
            return r.vector3_dot_product(forward,r.vector3_subtract(p,cam.position))
        # Wide shots retain the whole cypher and the crew mural, even on an
        # oblique orbit. Tight shots pull to the actual voice, just past the cap.
        far=max(depth(V(x,0,z)) for x in (-3.75,3.75) for z in (-4.86,1.5))
        tight=stage.spot if stage.auto else 0.
        if stage.auto and stage.shot:
            tight=0. if shot_number(*stage.shot) in (0,3,5) else ease(stage.shot[2]/1.3)
        limit=far+(depth(stage.performer)+.47-far)*tight
        values=[r.rl_get_cull_distance_near(),r.rl_get_cull_distance_far(),limit,5.-2.4*tight]
        r.begin_shader_mode(self.shader)
        r.set_shader_value(self.shader,self.loc['lens'],r.ffi.new('float[]',values),r.SHADER_UNIFORM_VEC4)
        r.set_shader_value(self.shader,self.loc['cutFX'],r.ffi.new('float[]',[stage.cut_fx]),r.SHADER_UNIFORM_FLOAT)
        r.set_shader_value(self.shader,self.loc['aperture'],r.ffi.new('float[]',[3.7+1.6*tight]),r.SHADER_UNIFORM_FLOAT)
        r.set_shader_value_texture(self.shader,self.loc['sceneDepth'],self.depth)
        w,h=self.frame.texture.width,self.frame.texture.height
        r.draw_texture_rec(self.frame.texture,(0,0,w,-h),(0,0),r.WHITE)
        r.end_shader_mode()


class Stage:
    def __init__(self,city=False):
        self.city=city
        self.pan=self.sweep=0.
        self.turnout=random.randrange(4)
        self.routines=[]
        self.powers=[]
        self.steps=[]
        self.floor=[]
        self.response=None
        self.shader=r.load_shader(str(HERE/'stage.vs'),str(HERE/'stage.fs'))
        self.loc={s:r.get_shader_location(self.shader,s) for s in ('mode','eye','bones')}
        self.atlas=gl3d.ped_atlas(3)
        self.stencil=r.load_render_texture(PANEL if city else 3*PANEL,PANEL)
        self.paint=None if city else r.load_render_texture(1024,256)
        self.models=[]
        self.dog=None
        self.hood=-1
        self.night=False
        self.low=False
        self.angle=0
        self.distance=5.45
        self.auto=True
        self.focus=.66
        self.spot=0.
        self.phrase=-1
        self.partner=None
        self.fans={}
        self.bags={}
        self.slow_motion=False
        self.cut_fx=0.
        self.shot=None
        self.heads={}
        self.performer=V(.94,1.46,0.)

    def unload_cast(self):
        self.pose.cache_clear()
        if self.dog:
            r.unload_model(self.dog)
            self.dog=None
        if self.models:
            for model in self.models+([] if self.city else [self.world,self.wall]):
                r.unload_model(model)

    def close(self):
        self.unload_cast()
        r.unload_render_texture(self.stencil)
        if not self.city:
            r.unload_render_texture(self.paint)
        r.unload_texture(self.atlas)
        r.unload_shader(self.shader)

    def load(self,hood):
        if self.hood==hood and self.tier==(1 if self.low else 2):
            return
        self.unload_cast()
        if self.hood!=hood:
            paint(hood,self.stencil)
            self.phrase=-1
            self.routines.clear()
            self.fans.clear()
            self.bags.clear()
        self.hood=hood
        self.tier=1 if self.low else 2
        rng=random.Random(242+hood)
        pools={'m':rng.sample(MALE,len(MALE)), 'f':rng.sample(FEMALE,len(FEMALE))}
        self.keys=[pools[sex].pop() for sex in CAST[hood]]+['Skejter']
        self.keys.extend((pools['f' if hood%2 else 'm'].pop(),
                          ('navivac','Teretana Brat','bilder')[hood%3]))
        colors=rng.sample(range(9),9)+[(hood+2)%9,(hood+4)%9]
        self.extras=0 if self.city else 2*((self.turnout+hood)%4)
        for i in range(self.extras):
            self.keys.append(pools['mf'[i%2]].pop())
            colors.append((hood+3*i+1)%9)
        self.models=[actor(k,self.shader,self.atlas,self.tier,t) for k,t in zip(self.keys,colors)]
        if hood%5 in (0,1,3):
            self.dog=pitbull.build(hood,self.shader,self.low)
        if self.city:
            return
        self.world=courtyard(hood,self.shader)
        gl3d.set_texture(self.world,self.stencil.texture)
        self.wall=mural(hood,self.paint)

    def set_phrase(self,motion):
        if self.phrase!=int(motion//16):
            self.routine(int(motion//16))

    def routine(self,phrase,rng=random):
        # A regular steps out of the crowd for a mirrored, traded or linked set.
        # Each travels on the first and last four counts. Both power moves have
        # their own landing room in between.
        self.phrase=phrase
        if not self.routines:
            self.routines=['solo','solo','centre','mirror','trade','linked']
            rng.shuffle(self.routines)
        self.stunt=self.routines.pop()
        if not self.steps:
            self.steps=rng.sample(range(16),16)
        if not self.floor:
            self.floor=rng.sample(range(16,len(STEPS)),len(STEPS)-16)
        if not self.powers:
            self.powers=rng.sample(range(len(STEPS),len(MOVES)-1),len(breaking.POWER)-1)
        first,last=self.steps.pop(),self.floor.pop()
        a,b=self.powers.pop(),self.powers.pop()
        if self.stunt=='linked':
            b=len(MOVES)-1
        self.dance_set=(first,a,b,last)
        self.partner=None
        if self.stunt in ('mirror','linked'):
            self.partner=self.dance_set
        elif self.stunt=='trade':
            self.partner=(first,b,a,last)

    def mode(self,body=0,shadow=0,jaw=0):
        r.set_shader_value(self.shader,self.loc['mode'],r.ffi.new('float[]',[body,shadow,int(self.night),jaw]),r.SHADER_UNIFORM_VEC4)

    @lru_cache(maxsize=3200)
    def pose(self,i,x,z,yaw,role,beat,energy,steps=None):
        key=self.keys[i]
        g=h.rig(key)
        phase=beat*math.tau
        s,c=math.sin(phase),math.cos(phase)
        sit=role=='sit'
        dance=role=='dance'
        rap=role in ('mic','box')
        style=(i+3*self.hood)%5
        sway=math.sin(phase/2+style)
        bounce=(1-c)*(.009 if sit else .017+.003*style)
        sign=-1 if i==6 else 1
        power=False
        if dance:
            count=beat%4
            move=(steps or self.dance_set)[int(beat//4)%4]
            enter=ease(min(beat,16-beat)/4)
            if energy=='centre':
                x-=1.98*enter
                z+=.72*enter
                yaw+=35*enter
            elif energy in ('mirror','trade','linked'):
                x+=(sign*1.80-x)*enter
                z+=(1.27-z)*enter
                yaw*=1-enter
            power=move>=len(STEPS)
        if dance and not power:
            t=min(1.,count/.73,(4-count)/.73)
            low=t*t*(3-2*t) if move>=16 else 0
            if move==20:
                yaw+=sign*360*(.5-.5*math.cos(math.pi*count/4))
            side_step,forward,knee,sweep,twist,speed=STEPS[move]
            # Ease to a common planted stance before the next four-count.
            blend=min(1.,min(beat%4,4-beat%4)*3)
            rock=sign*math.sin(math.pi*count*speed)*blend*(2-blend)
            accent=sign*math.sin(math.pi*count/2)
            yaw+=19*rock+12*accent+sign*low*26*math.sin(phase/2)
        turn=h._rot(0,yaw)
        displacement=np.array([x,0.,z])
        if power:
            W,tilt,air=breaking.power(g,MOVES[move],count,sign)
            turn=turn@tilt
            origin=W['pelvis'][1]
            displacement-=turn@origin
            displacement[1]=-breaking.ground(key,self.tier,W,turn)
            if air:
                displacement[1]=max(displacement[1],origin[1]+air-(turn@origin)[1])
            if MOVES[move]=='Sole check':
                breaking.meet(g,W,turn,displacement,sign,count,x)
            return self.skin(g,W,turn,displacement,True)
        root=np.array([.025*math.sin(phase/2),(.48-g.J['pelvis'][1] if sit else -.025)-bounce,0])
        pose={b:np.eye(3) for b in h.BONES}
        pose['torso']=h._rot(7+4*s if rap else 4+2*s,8*s if rap else 0,3*c)
        pose['head']=h._rot(5*c,8*math.sin(phase*.25),0)
        ready=ease(1-min(beat,16-beat)/.62) if i==6 and role=='fan' else 0
        if role=='ground':
            root[1]-=.32
            pose['torso']=h._rot(48,0,0)
            pose['head']=h._rot(19,0,0)
        elif role=='walk':
            root[0]=-.035*c
            root[1]=-.047-.034*s*s
            pose['torso']=h._rot(8+2*s*s,-10*s,4*c)
            pose['head']=h._rot(-4,7*s,-3*c)
        elif dance:
            root[0]=.105*rock
            root[1]-=.34*low+.045*abs(rock)
            pose['torso']=h._rot(12+6*c-39*low,twist*rock,10*accent-14*sign*low)
            pose['head']=h._rot(4*c+18*low,-14*rock,0)
        elif not sit:
            root[0]+=.032*sway
            pose['torso']=pose['torso']@h._rot(0,7*sway,3*sway)
        # The second dancer waits on the same mark between sets. Ease the
        # shoulders and hands back to the shared stance across the bar line.
        if ready:
            root=root*(1-ready)+np.array([0.,-.025,0.])*ready
            pose['torso']=h._rot(4+2*s+12*ready,0,3*c)@h._rot(0,7*sway*(1-ready),3*sway*(1-ready))
            pose['head']=h._rot(5*c-ready,8*math.sin(phase*.25)*(1-ready),0)
        W=g.fk(pose,root)
        mouth=W['head'][1]+W['head'][0]@(h.model(key,self.tier).mouth-g.J['head'])
        for side in ('-1','1'):
            a=int(side)
            foot=[a*.155,.113,.28 if sit else .035*a]
            hand=[a*.31,.58,.21]
            if role=='idle' and style in (1,3):
                hand=[a*(.22+.08*sway),.86+.09*c,.29]
            if role=='walk':
                # Stance foot travels backwards exactly as far as the hips travel
                # forwards. The other foot swings past it before the heel strike.
                u=(beat+(.5 if a<0 else 0)+.25)%1
                swing=max(0.,2*u-1)
                foot=[a*.106,.117+.104*math.sin(math.pi*swing)**2,
                      .247-.988*u if u<.5 else .494*ease(swing)-.247]
                hand=[a*.27,.65+.04*abs(s),a*.24*s+.08]
                if energy:
                    foot=np.array(foot)*(1-energy)+np.array([a*.155,.113,.035*a])*energy
                    hand=np.array(hand)*(1-energy)+np.array([a*.31,.58,.21])*energy
            if rap:
                if a<0 or role=='box':
                    hand=mouth+[a*.067,-.083,.116]
                else:
                    hand=[.28+.13*sway,1.01+.12*s+.1*math.cos(phase/2+style),.36+.12*c]
            if role in ('writer','ground'):
                if a<0:
                    hand=[-.16+.26*s,.25 if role=='ground' else 1.15+.22*c,.53]
                elif role=='ground':
                    hand=[.33,.46,.34]
            if role=='trainer':
                hand=[a*.21,.80 if a<0 else 1.12+.17*c,.38]
            if role=='dj':
                hand=[a*.3,.94,.46+.09*math.sin(phase*2+a)]
            if sit:
                hand=[a*.22,.66+.07*sway,.32]
                if style==2 and a>0:
                    hand=[.25,.95+.12*c,.28]
            if role=='fan':
                weight=math.sin(math.pi*beat/4)**2
                base,reply,u=energy if isinstance(energy,tuple) else (energy,0,0.)
                goal=gesture(base,a,phase*.5)
                hand=np.array(hand)*(1-weight)+np.array(goal)*weight
                if u:
                    f=math.sin(math.pi*u)**2
                    hand=hand*(1-f)+np.array(gesture(reply,a,phase*.5))*f
            if energy and role=='idle':
                hand=[a*(.36+.14*s),1.32+.22*c+.14*energy,.18]
            if role=='bump':
                hand=[a*.04,1.0,.51] if a<0 else hand
            if dance:
                step=max(0,a*rock)
                reach=max(0,a*accent)
                upright=[a*(.16+side_step*step),.113+knee*step,forward*step]
                sweep_out=max(0,-a*rock)
                floor=[a*(.19+.23*reach+side_step*sweep_out),
                       .113+.11*reach+knee*sweep_out,.28+.29*reach+forward*sweep_out]
                # Feet circle the planted hand or alternate through the open hip.
                arc=math.tau*(count-.75)/2.5
                circle=math.sin(arc)
                if move==16:
                    floor=[a*.22+sign*.26*math.sin(arc*1.5+sign*a),.113+.13*step,.23+.34*math.cos(arc*1.5+sign*a)]
                elif move==17:
                    floor=[a*(.2+.33*step),.113+.33*step,.24+.25*step]
                elif move==18:
                    floor=[sign*.58*circle,.13,.5*math.cos(arc)] if a==sign else [-sign*.14,.113+.22*reach,.11]
                elif move==19:
                    floor=[a*(.21-.48*reach),.113+.18*reach,.18+.44*reach]
                elif move==21:
                    floor=[a*(.2+.35*abs(circle)),.113+.1*step,.22+.38*circle]
                elif move==22:
                    floor=[a*.25,.113+.19*step,.17+.39*a*rock]
                elif move==23:
                    floor=[a*.23,.47 if a==sign else .113,.42]
                foot=np.array(upright)*(1-low)+np.array(floor)*low
                high=[a*(.43+sweep*rock*a),1.02+.25*a*rock,.23-.13*a*accent]
                brace=[-sign*.37,.095,-.21] if a!=sign else [sign*.52,.89+.18*c,.24]
                if move==23 or (move in (16,22) and a==sign):
                    brace=[a*.38,.10,-.27]
                hand=np.array(high)*(1-low)+np.array(brace)*low
            if ready:
                foot=np.array(foot)*(1-ready)+np.array([a*.16,.113,0.])*ready
                hand=hand*(1-ready)+np.array([a*.43,1.02,.23])*ready
            g.leg(W,side,foot)
            g.arm(W,side,hand)
        if dance or role=='walk' or ready:
            displacement[1]=-breaking.ground(key,self.tier,W,turn)*(ready or 1)
        return self.skin(g,W,turn,displacement,dance)

    @staticmethod
    def skin(g,W,turn,displacement,dance):
        matrices=np.empty((len(h.BONES),3,4),'f')
        for j,b in enumerate(h.BONES):
            rot=turn@W[b][0]@g.rest[b].T
            matrices[j,:,:3]=rot
            matrices[j,:,3]=displacement+turn@W[b][1]-rot@g.J[b]
        tips=None
        if dance:
            tips=np.array([turn@W[bone+side][1]+displacement
                           for bone in ('hand','foot') for side in ('-1','1')])
        return matrices,turn@g.fist(W,'-1')+displacement,turn@np.array([.04,.082,-.087]),tips

    def streaks(self,i,x,z,yaw,tick,rate,stunt,steps):
        # Sample in dance time so the same arc survives focus, pauses and frame drops.
        stride=5 if self.slow_motion else 1
        history=[self.pose(i,x,z,yaw,'dance',j/rate,stunt,steps)[3]
                 for j in range(tick-round(rate*.36/stride)*stride,tick+1,stride) if j>=0]
        paths=np.array(history)
        distances=np.linalg.norm(np.diff(paths,axis=0),axis=2)
        for limb,path in enumerate(paths.transpose(1,0,2)):
            ink=(74,242,255) if limb<2 else (255,187,47)
            for k,(a,b) in enumerate(zip(path,path[1:])):
                speed=distances[k,limb]*rate/stride
                if speed<.68:
                    continue
                u=(k+1)/(len(path)-1)
                fade=min(1.,(speed-.68)*1.6)*u
                width=.022*fade
                r.draw_cylinder_ex(V(*a),V(*b),width*.77,width,6,(*ink,int(246*fade)))
                # A slim second stroke and a short glint near the leading edge.
                if not self.low and u>.28:
                    for dy in (.049,-.041):
                        if dy<0 and u<.56:
                            continue
                        lift=(0,dy*(1.6-u),0)
                        r.draw_cylinder_ex(V(*(a+lift)),V(*(b+lift)),.004*fade,.008*fade,5,
                                           (255,249,210,int(235*fade)))

    def person(self,i,x,z,yaw,role,beat,energy=0):
        rate=(12 if self.low else 30)*(5 if self.slow_motion else 1)
        if role=='fan':
            period=int(beat//4)
            if self.fans.get(i,(-1,))[0]!=period:
                # A shuffled bag avoids cycling and lets each neighbour react independently.
                if not self.bags.get(i):
                    self.bags[i]=random.sample(range(24),24)
                bag=self.bags[i]
                pick=next((k for k,g in enumerate(bag) if (g in (0,1,2,4,8,9,12,15,19,22))==bool(energy)),0)
                self.fans[i]=(period,bag.pop(pick))
            energy=self.fans[i][1]
            if self.response is not None:
                quality,start=self.response
                u=(beat-start-self.offset(i)-.065*(i%6))/.86
                if 0<=u<1:
                    energy=(energy,((5,13),(16,7),(8,22),(19,5))[quality][i%2],round(u,2))
        steps=(self.partner if i==6 else self.dance_set) if role=='dance' else None
        tick=round(beat*rate)
        if role=='dance':
            tick=min(round((beat%16)*rate),16*rate-1)
        frame=tick%((16 if role=='dance' or i==6 else 4)*rate)/rate
        matrices,fist,axis,_=self.pose(i,x,z,yaw,role,frame,energy,steps)
        if not self.city and (i<3 or i==8):
            bone=matrices[h.BONES.index('head')]
            head=bone@np.append(h.rig(self.keys[i]).J['head'],1)
            anchor=V(head[0],head[1]+.29,head[2])
            self.heads[i]=r.get_world_to_screen_ex(anchor,self.camera,1280,720)
            if role=='mic' or i==self.rival and self.spot>.05:
                self.performer=anchor
        r.set_shader_value_v(self.shader,self.loc['bones'],r.ffi.cast('void *',r.ffi.from_buffer(matrices)),
                             r.SHADER_UNIFORM_VEC4,3*len(h.BONES))
        sx,sz=x,z
        if role=='dance':
            hip=matrices[0]@np.append(h.rig(self.keys[i]).J['pelvis'],1)
            sx,sz=hip[0],hip[2]
        for radius in (.36,.29,.21):
            rod((sx,.001,sz),(sx,.003,sz),radius,(20,15,27,42))
        if not self.low:
            self.mode(1,1)
            r.draw_model(self.models[i],(0,0,0),1,r.WHITE)
        self.mode(1,0,.037*self.level if role=='mic' else .014*(1+math.sin(beat*math.tau*3)) if role=='box' else 0)
        r.draw_model(self.models[i],(0,0,0),1,r.WHITE)
        if role=='dance':
            self.streaks(i,x,z,yaw,tick,rate,energy,steps)
        if role=='mic':
            tip=fist+axis
            rod(fist-axis*1.35,tip,.024,BLACK)
            rod(fist-axis,fist-axis*.77,.026,GOLD)
            r.draw_sphere(V(*tip),.045,STEEL)
            rod(tip-.09*axis,tip+.09*axis,.046,BLACK)

        return fist

    def background(self,motion,clock):
        # A writer or a handler on quieter corners. Busier crews get both.
        hood=self.hood
        if not self.city and not self.extras:
            return
        if hood%5!=1:
            ground=self.city or hood%3==0
            x,z=(3.47,.37) if ground else (3.13,-4.12)
            beat=motion+hood*1.65
            fist=self.person(9,x,z,132 if ground else 180,'ground' if ground else 'writer',beat)
            sidelines.spray(fist,x+.37 if ground else x,z,ground,beat,hood)
        if self.dog:
            beat=motion+hood*.7
            fist=self.person(10,-3.65,.95,68,'trainer',beat)
            pitbull.draw(self,fist,beat,clock)

    def draw(self,hood,beat,player,rival,speaker,energy,bump=False,ambient=False,turn=0,handoff=4,level=0,motion=0,focus=0,preview=False):
        self.level=level
        self.rival=rival
        self.slow_motion=focus>.05
        self.load(hood)
        self.set_phrase(motion)
        x,z,stride,heading,brake=player
        follow=ease((z-2.45)/4.91)
        angle=self.angle
        if self.auto:
            angle+=.47*math.sin(motion*.118)
            angle=angle*(1-.74*abs(self.pan))-.48*self.pan
            if z>0:
                angle=.13+.33*angle*(1-.88*follow)
            elif ambient:
                angle*=.72
        aim=(x*.34*follow,self.focus+(.64-self.focus)*follow,.55+max(0.,z-2.45)*.82)
        self.spot+=min(1.,r.get_frame_time()*4.6)*(float(preview)-self.spot)
        if not self.auto:
            self.spot=0.
        aim=(aim[0]+self.spot*.94+(.54*self.pan if self.auto else 0),aim[1]+self.spot*.51,aim[2])
        pulse=(.5+.5*math.cos(beat*math.tau))**5 if self.auto else 0
        kick=pulse*(.5+.5*math.cos(beat*math.pi)**2)*(1.55 if energy else 1)
        radius=self.distance-(.32*self.sweep if self.auto else 0)-.36*self.distance*self.spot-.072*kick*(1-focus)-(.24*focus if self.auto else 0)
        radius+=(1-self.spot)*(.57+.36*follow)
        # Frame the full reach of both breakers. Keep manual framing untouched.
        double=0.
        if self.auto and self.partner:
            double=ease(min(motion%16,16-motion%16)/4)*(1-self.spot)*(1-follow)
            angle*=1-.56*double
            radius+=.48*double
        eye=(aim[0]+radius*math.sin(angle),2.24-.24*follow+.019*kick+.37*double,aim[2]+radius*math.cos(angle))
        r.clear_background((31,42,72,255) if self.night else (157,192,218,255))
        camera=r.Camera3D(eye,aim,UP,43,0)
        if self.auto and self.shot is not None:
            camera=replay_camera(*self.shot)
            camera.fovy*=1.-.145*self.cut_fx
        self.camera=camera
        r.begin_mode_3d(camera)
        r.set_shader_value(self.shader,self.loc['eye'],r.ffi.new('float[]',[camera.position.x,camera.position.y,camera.position.z]),r.SHADER_UNIFORM_VEC3)
        self.mode()
        r.draw_model(self.world,(0,0,0),1,r.WHITE)
        r.draw_model(self.wall,(0,0,0),1,(178,156,141,255) if self.night else r.WHITE)
        deck(motion,beat)
        self.crew(beat,rival,speaker,energy,bump,ambient,turn,handoff,motion,preview)
        self.person(8,-.49 if bump else x,z,90 if bump else heading,
                    'bump' if bump else 'walk' if stride is not None else 'mic' if speaker==8 else 'idle',
                    stride if stride is not None else motion,brake)
        r.end_mode_3d()
        if self.auto and self.sweep and self.shot is None:
            for i in range(9):
                u=(i*.107+self.sweep)%1
                edge=1280 if self.pan<0 else 0
                dx=(1 if edge==0 else -1)
                y=103+i*63
                r.draw_line_ex((edge,y),(edge+dx*(48+170*u),y+(360-y)*.12),1+i%3,
                               (130,237,254,int(75*self.sweep*u)))

    def crew(self,beat,rival,speaker,energy,bump,ambient,turn,handoff,motion,preview):
        self.background(motion,beat)
        seats=[(-2.87,-1.19,12),(2.80,-1.19,-15)]
        # Alternate benches. Only the outgoing and incoming MC move during a change.
        swap=turn%2
        u=min(1.,handoff/2) if ambient and turn else 1.
        u=u*u*(3-2*u)
        for i in range(3):
            if ambient:
                incoming=i==rival
                leaving=i==(rival-1)%3
                weight=u if incoming else 1-u if leaving else 0
                sx,sz,sy=seats[swap if incoming or leaving else 1-swap]
                px=sx+(.94-sx)*weight
                pz=sz*(1-weight)+(.44 if incoming else -.44)*math.sin(math.pi*weight)
                pose='sit' if weight<.06 else 'mic' if incoming else 'walk'
                self.person(i,px,pz,sy+(-65-sy)*weight,pose,motion)
            elif i==rival:
                if preview:
                    for radius in (.39,.45+.05*math.sin(beat*math.tau)):
                        r.draw_circle_3d((.94,.014,0),radius,(1,0,0),90,GOLD)
                self.person(i,.49 if bump else .94,0,-90 if bump else -65+52*self.spot,
                            'bump' if bump else 'mic' if speaker==i else 'idle',motion,energy)
            else:
                self.person(i,*seats.pop(),'sit',motion+i*.18)
        self.person(3,0,-3.04,0,'dj',motion)
        self.person(4,-1.89,-.82,35,'box',motion)
        if self.city:
            self.set_phrase(motion)
        self.person(5,2.13,.70,-35,'dance',motion,self.stunt)
        if self.partner:
            self.person(6,-2.13,.70,35,'dance',motion,self.stunt)
        else:
            self.person(6,-2.13,.70,35,'fan',motion+self.offset(6),energy)
        self.person(7,1.81,-.81,-40,'fan',motion+self.offset(7),energy)
        for i,(x,z,yaw) in enumerate(ONLOOKERS[:self.extras],11):
            self.person(i,x,z,yaw,'fan',motion+self.offset(i),energy)

    @staticmethod
    def offset(i):
        return ((i-6)*.713)%1.6
