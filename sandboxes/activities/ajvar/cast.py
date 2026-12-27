"""Game character meshes and the cockpit's finger rig, posed directly in table space."""
import numpy as np
import pyray as rl
import cockpit_arms as rig
import gl3d
import characters


ffi=rl.ffi
ROLES={"Баба":"Baba","Тетка":"Devojka"}


class Hands:
    def __init__(self,hero,atlas):
        self.data=d=rig.build_hero_arm_mesh(int(hero))
        # Extend only the hidden end of each upper arm beyond the close camera crop.
        pos=d["pos"].copy()
        for side in ("R_upper","L_upper"):
            basis,shoulder=d["rest"][side]
            ids=d["ba"]==rig.BONE_ID[side]
            depth=np.minimum(0.,(pos[ids]-shoulder)@basis[:,1])
            pos[ids]+=depth[:,None]*basis[:,1]*3.
        self.shader,self.bones,self.light=rig.CockpitArms._ensure_shader()
        m=rl.Mesh()
        m.vertexCount=len(d["pos"])
        m.triangleCount=m.vertexCount//3
        buffers=[]
        for attr,a,kind in [
                ("vertices",pos,"float"),("normals",d["nrm"],"float"),
                ("texcoords",d["uv"],"float"),
                ("colors",np.column_stack((d["col"],np.full(m.vertexCount,255))),"unsigned char"),
                ("tangents",np.column_stack((d["ba"],d["bb"],d["wb"],d["is_nail"])),"float")]:
            buf=np.ascontiguousarray(a,np.float32 if kind=="float" else np.uint8)
            buffers.append(buf)
            setattr(m,attr,ffi.cast(kind+" *",ffi.from_buffer(buf)))
        rl.upload_mesh(ffi.addressof(m),False)
        m.vertices=m.normals=m.texcoords=m.colors=m.tangents=ffi.NULL
        self.model=rl.load_model_from_mesh(m)
        self.model.materials[0].shader=self.shader
        gl3d.set_texture(self.model,atlas)
        self.rows=np.zeros((len(rig.BONES),3,4),'f')
        self.rows[:,:,3]=-10
        self.posed={}
        self.stain=0

    def stain_fingers(self,level):
        if self.stain==level:
            return
        self.stain=level
        d=self.data
        col=d["col"].copy()
        for bone,amount in (("index2",1.),("index1",.45),("thumb1",.65)):
            ids=d["ba"]==rig.BONE_ID["R_"+bone]
            strength=amount*min(.86,level*.038)
            col[ids]=col[ids]*(1-strength)+np.array([184,50,14])*strength
        rgba=np.ascontiguousarray(np.column_stack((col,np.full(len(col),255))),dtype=np.uint8)
        rl.update_mesh_buffer(self.model.meshes[0],3,ffi.cast("void *",rgba.ctypes.data),rgba.nbytes,0)

    def hold(self,side,target,point=False,curl=0.,size=880,twist=0.,axis=None,raised=False,jar=False):
        # The palm faces down. Use the actual index pad for contact when picking a skin.
        f=rig._basis_from_dir(np.array([-.62*side,-.36,-.73]),np.array([0.,1.,-.3]))
        if axis is None:
            f=f@rig._rot_z(twist)
        else:
            # The knuckles run along the shaft, with the thumb towards its top.
            across=-side*rig._unit(np.asarray(axis))
            forward=rig._unit(np.cross([side,.16,.28],across))
            f=np.column_stack((across,forward,np.cross(across,forward)))
        sc=self.data["sc"]
        target=np.array(target,dtype="f")/size
        wrist=target-f[:,1]*.069*sc+f[:,2]*.034*sc
        prefix="R_" if side>0 else "L_"
        grip={"grip_tight":.28+curl*.52, "reach_open":.15}
        if axis is not None:
            grip.update(heli_stick=True,reach_open=0.)
        if point:
            grip.update(reach_open=1.-.53*curl,drum=(32-12*curl,0,0,0))
        reach=(side*.34,.078,.464) if raised else (side*.24,-.24,.465)
        shoulder=wrist+np.array(reach)*sc
        pose={}
        rig._pose_arm_bones(pose,side,prefix,sc,shoulder,wrist,f,finger_fx=grip)
        if jar:
            for index,(finger,lengths) in enumerate((("index",(.036,.025)),("middle",(.040,.028)),("ring",(.037,.025)),("pinky",(.031,.020)))):
                name=prefix+finger
                pt=pose[name+"0"][1]
                joint=f
                flex=max(.02,min(1.,curl*1.24-.07*index))
                for j,angle in enumerate((55.,60.,34.)):
                    joint=joint@rig._rot_x(6+flex*angle)
                    pose[name+str(j)]=joint,pt
                    if j<2:
                        pt=pt+joint[:,1]*lengths[j]*sc
        elif axis is not None and side<0:
            # The driving pose leaves these two fingers open. Wrap them round the handle too.
            for finger,lengths in (("index",(.036,.025)),("middle",(.040,.028))):
                name=prefix+finger
                pt=pose[name+"0"][1]
                joint=f
                for j,angle in enumerate((76.,82.,56.)):
                    joint=joint@rig._rot_x(angle)
                    pose[name+str(j)]=joint,pt
                    if j<2:
                        pt=pt+joint[:,1]*lengths[j]*sc
        if point:
            frame,base=pose[prefix+"index2"]
            shift=target-base-frame[:,1]*(.018*sc)
        else:
            shift=0.
        for name,(rot,pt) in pose.items():
            rr,rest=self.data["rest"][name]
            M=rot@rr.T
            row=self.rows[rig.BONE_ID[name]]
            row[:,:3]=M*size
            row[:,3]=(pt+shift-M@rest)*size
        self.posed[side]=True

    def draw(self):
        if not self.posed:
            return
        rl.set_shader_value_v(self.shader,self.bones,ffi.cast("void *",ffi.from_buffer(self.rows)),
                              rl.SHADER_UNIFORM_VEC4,len(rig.BONES)*3)
        rl.set_shader_value(self.shader,self.light,ffi.new("float[]",[1,0,1,0]),rl.SHADER_UNIFORM_VEC4)
        rl.draw_model(self.model,(0,0,0),1.,rl.WHITE)
        self.rows.fill(0)
        self.posed.clear()


def visitor(who,atlas,frame):
    hero={"Баба":"baba","Тетка":"tetkica"}[who]
    arch=100+next(i for i,row in enumerate(characters.LIKOVI) if row[0]==hero)
    (pos,uv,col,norm),_=gl3d.ped_visual(arch,0,frame,0,2,True)
    h=float(np.max(pos[:,1]))
    col=col.copy()
    col[:,3]=8
    model=gl3d.make_model(pos,uv,col,norm)
    gl3d.set_texture(model,atlas)
    return model,h
