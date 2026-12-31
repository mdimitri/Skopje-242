"""Practice courtyard. Skin the street cast with the game's own IK and hand sockets."""
from functools import lru_cache
import math
import random

import numpy as np
import pyray as r
import font
import gl3d
import heromesh as h

from battle import HERE, CREWS

V = r.Vector3
UP = V(0,1,0)
BLACK = (24,23,31,255)
GOLD = (255,190,65,255)
RED = (226,61,44,255)
STEEL = (154,161,165,255)
MALE = ('Skejter','srednoskolec','navivac','Student','Hipster')
FEMALE = ('fitka','Muzicharka','Trenerka','Studentka','Navivachka')
# Three MCs, platter, percussion, floor, two regulars
CAST = ('fmfmffmf','mfmffmmf','fmfmfffm','mfmfmfmm','mfmfmffm','fmfmmfmf','mfmfmffm',
        'fmffmmmf','mfmmfmfm','fmfmfmff','mfmmmffm','fmfmmffm','mfmfmmff')
PAINT = [(199,67,46),(37,116,132),(222,155,48),(66,73,91),(136,68,107),(53,123,95)]


def actor(key, shader, atlas, tier, tint):
    m = h.model(key,tier)
    f = m.faces[True]
    order = np.argsort(m.weight,axis=1)[:,-2:]
    w = np.take_along_axis(m.weight,order,axis=1)
    skin = np.column_stack((order[:,1],order[:,0],w[:,0]/w.sum(axis=1),m.jaw))
    col = m.rgb.copy()
    col[np.isin(m.materials,['Top','Hood','Hat'])] = PAINT[tint%6]
    pos = m.pos.copy()
    pants = np.array(m.materials)=='Legs'
    pos[pants,0] *= 1.06
    pos[pants,2] *= 1.08
    mesh = r.Mesh()
    mesh.vertexCount, mesh.triangleCount = len(f),len(f)//3
    arrays = []
    for field,a in [('vertices',pos[f]),('normals',m.nrm[f]),('texcoords',m.uv[True]),
                    ('colors',np.column_stack((col[f],np.full(len(f),255)))),('tangents',skin[f])]:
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
    corners = np.array([(x,y,z) for x in (-1,1) for y in (-1,1) for z in (-1,1)])
    faces = np.array([[0,1,3,2],[4,6,7,5],[0,4,5,1],[2,3,7,6],[0,2,6,4],[1,5,7,3]])
    tri = corners[faces[:,[0,1,2,0,2,3]]].reshape(-1,3)*.5
    normals = np.repeat(np.vstack((-np.eye(3),np.eye(3)))[[0,3,1,4,2,5]],6,axis=0)
    parts,colors = [],[]

    def block(x,y,z,w,b,d,c,glass=False):
        parts.append(tri*(w,b,d)+(x,y,z))
        colors.append((*c,255 if glass else 180))

    block(0,-.08,0,48,.16,48,(154,142,127))
    for side in (-1,1):
        for axis in (0,1):
            def wall(x,y,depth,w,height,d,color,glass=False):
                z=side*(11+axis*4+depth)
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
    for x,z in [(-2.45,-1.38),(2.45,-1.38)]:
        for i in range(5):
            block(x,.415,z+i*.109-.22,2.12,.068,.098,(132+i*6,75+i*5,36))
        for dx in (-.81,.81):
            block(x+dx,.20,z,.14,.40,.48,(58,60,57))
            block(x+dx,.60,z-.29,.06,.87,.07,(45,50,53))
        for k in range(3):
            block(x,.68+k*.14,z-.29,2.1,.118,.055,(152,86,42))
    block(0,.37,-2.58,1.54,.74,.72,(135,126,116))
    for x in (-4.65,4.65):
        block(x,.22,-3.6,2.3,.44,1.6,(113,105,98))
        block(x,.446,-3.6,2.16,.025,1.45,(76,89,48))
        block(x,1.86,-3.6,.24,3.1,.27,(91,65,42))
        for i in range(6):
            dx=.24*(1 if i%2 else -1)
            for k in range(4):
                block(x+dx*k,1.93+i*.16+k*.26,-3.6+.2*(i%3-1)*k,.29,.34,.25,(84,62,49))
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
    model=gl3d.make_model(a,np.zeros((len(a),2)),rgb,n)
    model.materials[0].shader=shader
    return model


def rod(a,b,width,color):
    r.draw_cylinder_ex(V(*a),V(*b),width,width,16,color)


def deck(beat):
    r.draw_cube((0,.795,-2.58),1.25,.105,.62,BLACK)
    for x in (-.325,.325):
        rod((x,.84,-2.58),(x,.871,-2.58),.257,STEEL)
        rod((x,.871,-2.58),(x,.88,-2.58),.239,(13,12,18,255))
        rod((x,.88,-2.58),(x,.884,-2.58),.072,RED if x<0 else GOLD)
        angle=beat*2.2 if x>0 else 1.8*math.sin(beat*math.tau)
        rod((x,.885,-2.58),(x+.19*math.cos(angle),.885,-2.58+.19*math.sin(angle)),.005,r.WHITE)
        rod((x+.18,.92,-2.8),(x+.12,.9,-2.52),.013,STEEL)
        r.draw_cube((x*3,.32,-2.63),.42,.64,.42,BLACK)
        for y,radius in ((.22,.16),(.49,.08)):
            rod((x*3,y,-2.43),(x*3,y,-2.407),radius,STEEL)
            rod((x*3,y,-2.407),(x*3,y,-2.39),radius*.86,BLACK)
    for i in range(8):
        r.draw_cube((0,.862,-2.78+i*.055),.071,.024,.038,GOLD if i<4+3*math.sin(beat*6.28) else STEEL)


def mural(hood,target):
    # Paint the name onto the low retaining wall behind the DJ.
    rng=random.Random(hood)
    r.begin_texture_mode(target)
    r.clear_background((76,68,72,255))
    for i in range(7600):
        x,y=rng.randrange(1024),rng.randrange(256)
        r.draw_rectangle(x,y,rng.randrange(1,13),rng.randrange(1,5),(21,20,20,rng.randrange(12,65)))
    for i in range(9):
        r.draw_line_ex((rng.randrange(1024),233),(rng.randrange(1024),18),rng.randrange(5,27),
                       (*PAINT[(hood+i)%6],192))
    for i in range(36):
        r.draw_rectangle(rng.randrange(100,920),147,rng.randrange(1,6),rng.randrange(30,99),BLACK)
    name=CREWS[hood][0].upper()
    size=min(185,94000/max(1,font.measure_text(name,100,'cond')))
    x=(1024-font.measure_text(name,size,'cond'))/2
    for dx,dy,col in [(12,19,BLACK),(-6,-4,BLACK),(6,-4,BLACK),(0,8,RED),(0,0,GOLD)]:
        font.draw_text(name,x+dx,116-size*.55+dy,size,col,'cond')
    r.end_texture_mode()
    pos=np.array([[-3,0,-4.8],[3,0,-4.8],[3,1.5,-4.8],[-3,1.5,-4.8]])
    ids=[0,1,2,0,2,3]
    wall=gl3d.make_model(pos[ids],np.array([[0,0],[1,0],[1,1],[0,1]])[ids],np.full((6,4),255))
    gl3d.set_texture(wall,target.texture)
    return wall


class Stage:
    def __init__(self):
        self.shader=r.load_shader(str(HERE/'stage.vs'),str(HERE/'stage.fs'))
        self.loc={s:r.get_shader_location(self.shader,s) for s in ('mode','eye','bones')}
        self.atlas=gl3d.ped_atlas(3)
        self.paint=r.load_render_texture(1024,256)
        self.models=[]
        self.hood=-1
        self.night=False
        self.low=False
        self.angle=0
        self.distance=5.45
        self.auto=True
        self.focus=.66

    def load(self,hood):
        if self.hood==hood and self.tier==(1 if self.low else 2):
            return
        if self.models:
            for model in self.models+[self.world,self.wall]:
                r.unload_model(model)
        self.pose.cache_clear()
        self.hood=hood
        self.tier=1 if self.low else 2
        count={'m':hood,'f':hood}
        self.keys=[]
        for sex in CAST[hood]:
            self.keys.append((MALE if sex=='m' else FEMALE)[count[sex]%5])
            count[sex]+=1
        self.keys.append('Skejter')
        self.models=[actor(k,self.shader,self.atlas,self.tier,i+hood) for i,k in enumerate(self.keys)]
        self.world=courtyard(hood,self.shader)
        self.wall=mural(hood,self.paint)

    def mode(self,body=0,shadow=0,jaw=0):
        r.set_shader_value(self.shader,self.loc['mode'],r.ffi.new('float[]',[body,shadow,int(self.night),jaw]),r.SHADER_UNIFORM_VEC4)

    @lru_cache(maxsize=3200)
    def pose(self,i,x,z,yaw,role,beat,energy):
        key=self.keys[i]
        g=h.rig(key)
        phase=beat*math.tau
        s,c=math.sin(phase),math.cos(phase)
        sit=role=='sit'
        dance=role=='dance'
        rap=role in ('mic','box')
        bounce=(1-c)*(.009 if sit else .026)
        root=np.array([.025*math.sin(phase/2),(.48-g.J['pelvis'][1] if sit else -.025)-bounce,0])
        pose={b:np.eye(3) for b in h.BONES}
        pose['torso']=h._rot(7+4*s if rap else 4+2*s,8*s if rap else 0,3*c)
        pose['head']=h._rot(5*c,8*math.sin(phase*.25),0)
        W=g.fk(pose,root)
        turn=h._rot(0,yaw)
        displacement=np.array([x,0.,z])
        mouth=W['head'][1]+W['head'][0]@(h.model(key,self.tier).mouth-g.J['head'])
        for side in ('-1','1'):
            a=int(side)
            foot=[a*.155,.113,.28 if sit else .035*a]
            hand=[a*.31,.58,.21]
            if role=='step':
                foot=[a*(.17+.12*s),.115+.19*max(0,a*c),a*.22*s]
                hand=[a*(.34+.1*c),1.04+a*.29*s,.26-a*.13*c]
            if role=='walk':
                foot=[a*.13,.115+.12*max(0,a*c),a*.19*s]
                hand=[a*.27,.63,-a*.26*s]
            if rap:
                if a<0 or role=='box':
                    hand=mouth+[a*.067,-.083,.116]
                else:
                    hand=[.34+.08*c,1.04+.17*s,.33+.09*c]
            if role=='dj':
                hand=[a*.3,.94,.46+.09*math.sin(phase*2+a)]
            if sit:
                hand=[a*.22,.64+.08*s,.32]
            if role=='fan' or energy and role=='idle':
                hand=[a*(.36+.14*s),1.32+.22*c+.14*energy,.18]
            if role=='bump':
                hand=[a*.04,1.0,.51] if a<0 else hand
            if dance:
                # A rotating shoulder freeze. Scissor legs and brace the floor.
                foot=[a*(.34+.13*s),.27+.29*a*c,.38*a*s]
                hand=[a*.42,1.23,-.27]
            g.leg(W,side,foot)
            g.arm(W,side,hand)
        if dance:
            turn=h._rot(0,beat*135+27*s)@h._rot(-105+9*c,0,13*s)
            m=h.model(key,self.tier)
            # Lowest transformed vertex anchors the spin, including the head and cap.
            sample=m.faces[True]
            R=np.stack([turn@W[b][0]@g.rest[b].T for b in h.BONES])
            T=np.stack([turn@W[b][1]-R[j]@g.J[b] for j,b in enumerate(h.BONES)])
            mats=m.weight@np.column_stack((R[:,1],T[:,1])).astype('f')
            displacement[1]=-np.min((np.sum(mats[:,:3]*m.pos,axis=1)+mats[:,3])[sample])+.006
        matrices=np.empty((len(h.BONES),3,4),'f')
        for j,b in enumerate(h.BONES):
            rot=turn@W[b][0]@g.rest[b].T
            matrices[j,:,:3]=rot
            matrices[j,:,3]=displacement+turn@W[b][1]-rot@g.J[b]
        return matrices,turn@g.fist(W,'-1')+displacement,turn@np.array([.04,.082,-.087])

    def person(self,i,x,z,yaw,role,beat,energy=0):
        rate=12 if self.low else 30
        frame=round(beat*rate)/rate % (8 if role=='dance' else 4)
        matrices,fist,axis=self.pose(i,x,z,yaw,role,frame,energy)
        r.set_shader_value_v(self.shader,self.loc['bones'],r.ffi.cast('void *',r.ffi.from_buffer(matrices)),
                             r.SHADER_UNIFORM_VEC4,3*len(h.BONES))
        for radius in (.36,.29,.21):
            rod((x,.001,z),(x,.003,z),radius,(20,15,27,42))
        if not self.low:
            self.mode(1,1)
            r.draw_model(self.models[i],(0,0,0),1,r.WHITE)
        self.mode(1,0,.016*(1+math.sin(beat*math.tau*3.5)) if role in ('mic','box') else 0)
        r.draw_model(self.models[i],(0,0,0),1,r.WHITE)
        if role=='mic':
            tip=fist+axis
            rod(fist-axis*1.35,tip,.024,BLACK)
            rod(fist-axis,fist-axis*.77,.026,GOLD)
            r.draw_sphere(V(*tip),.045,STEEL)
            rod(tip-.09*axis,tip+.09*axis,.046,BLACK)

    def draw(self,hood,beat,player,rival,speaker,energy,bump=False,ambient=False):
        self.load(hood)
        x,z,moving=player
        approaching=z>2.6
        angle=self.angle+(.57*math.sin(beat*.118) if self.auto and not approaching else 0)
        aim=(x*.6,1.05,max(0,z-2.6)) if approaching else (0,self.focus,0)
        eye=(aim[0]+self.distance*math.sin(angle),2.02,aim[2]+self.distance*math.cos(angle))
        r.clear_background((31,42,72,255) if self.night else (157,192,218,255))
        r.begin_mode_3d(r.Camera3D(eye,aim,UP,43,0))
        r.set_shader_value(self.shader,self.loc['eye'],r.ffi.new('float[]',list(eye)),r.SHADER_UNIFORM_VEC3)
        self.mode()
        r.draw_model(self.world,(0,0,0),1,r.WHITE)
        r.draw_model(self.wall,(0,0,0),1,(178,156,141,255) if self.night else r.WHITE)
        deck(beat)
        seats=[(-2.87,-1.19,12),(2.80,-1.19,-15)]
        # Alternate benches. Only the outgoing and incoming MC move during a change.
        turn=int(beat//16)
        swap=turn%2
        u=min(1.,(beat%16)/2) if ambient and turn else 1.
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
                self.person(i,px,pz,sy+(-65-sy)*weight,pose,beat)
            elif i==rival:
                self.person(i,.49 if bump else .94,0,-90 if bump else -65,
                            'bump' if bump else 'mic' if speaker==i else 'idle',beat,energy)
            else:
                self.person(i,*seats.pop(),'sit',beat+i*.18)
        self.person(3,0,-3.04,0,'dj',beat)
        self.person(4,-1.89,-.82,35,'box',beat)
        self.person(5,2.21,.69,-35,'dance' if beat%32<16 or energy else 'step',beat)
        self.person(6,-2.61,.22,67,'fan' if energy else 'idle',beat+.14,energy)
        self.person(7,1.81,-.81,-40,'fan' if energy else 'idle',beat+.32,energy)
        self.person(8,-.49 if bump else x,z,90 if bump else 115 if z==0 else 180,
                    'bump' if bump else 'walk' if moving else 'mic' if speaker==8 else 'idle',beat)
        r.end_mode_3d()
