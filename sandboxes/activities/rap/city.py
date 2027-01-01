"""One active street circle at a time. No stage or audio device until approach."""
import math
import pyray as r
from .locations import SITES


class Circles:
    def __init__(self,w):
        self.offer=self.visible=self.stage=self.model=self.audio=None
        self.clock=0.
        self.heights={}
        w.ensure_points()
        for i,(x,z,yaw,_) in enumerate(SITES):
            if abs(x)>w.hx-6 or abs(z)>w.hy-6 or not w.walk_spawn:
                continue
            c,s=math.cos(yaw),math.sin(yaw)
            def point(u,v):
                return x+u*c-v*s,z+u*s+v*c
            y=max(w.ground_y(*point(u,v)) for u in range(-4,5) for v in range(-4,4))+.012
            self.heights[i]=y
            # Keep the front and centre clear for entry from either side.
            for v,us in ((-1.4,(-3.3,-2.75,-2.2,-1.65,1.65,2.2,2.75,3.3)),
                         (-2.58,(-.95,-.5,0,.5,.95)),(-2.,(-3.58,3.58))):
                for u in us:
                    a,b=point(u,v)
                    if (a,b) not in w.solid_posts:
                        w.pgrid.setdefault((int(a//w.cg),int(b//w.cg)),[]).append((a,b,.34,y-.4,y+1.))
                        w.solid_posts.add((a,b))

    def silence(self):
        if self.audio:
            self.audio.close()
            self.audio=None

    def close(self):
        self.silence()
        if self.stage:
            self.stage.close()
            r.unload_model(self.model)
            self.stage=self.model=None
        self.visible=self.offer=None

    def update(self,sim,dt,free,volume):
        self.offer=None
        player=sim.walker if sim.mode=='foot' else sim.car
        if not player:
            self.close()
            return
        for i in self.heights:
            x,z,yaw,_=SITES[i]
            distance=math.hypot(player.x-x,player.y-z)
            if distance<62:
                break
        else:
            if self.stage:
                self.close()
            return
        from . import street
        from .stage import Stage
        from .battle import CREWS,HOOKS,TRACKS,STYLE,local_tracks
        from .mix import Mix,speaker
        if self.visible!=i:
            self.close()
            self.stage=Stage(city=True)
            self.stage.low=True
            self.stage.load(i)
            self.model=street.build(i,self.stage)
            self.visible=i
            self.clock=self.bar_start=0.
            self.bar=i*4
        stage=self.stage
        stage.night=sim.clock.dark>.5
        if free and sim.mode=='foot' and distance<5.4 and player.z<.25:
            y=player.az if player.az is not None else sim.w.ground_y(player.x,player.y)
            if abs(y-self.heights[i])<.85:
                self.offer=i
        if not self.audio and free and volume and distance<26:
            self.audio=Mix(i*3%len(STYLE))
            self.audio.position=self.clock*30000
            self.audio.dog=bool(stage.dog)
        audio=self.audio
        if audio:
            audio.master=volume*min(.68,max(0,(26-distance)/30)) if free else 0
            if distance>34:
                self.silence()
                audio=None
        self.clock=audio.position/30000 if audio and audio.stream and audio.stream.active else self.clock+dt*1.6
        if self.clock-self.bar_start>=4 and not (audio and audio.busy):
            self.bar+=1
            self.bar_start=int(self.clock)
        stage.level=audio.level if audio else .25
        if audio:
            tracks=local_tracks(i)
            song=tracks[self.bar//4%len(tracks)]
            mc=self.bar//4%3
            line=(HOOKS[song]+TRACKS[song][1:3])[self.bar%4]
            audio.mic(line,speaker(stage.keys[mc],CREWS[i][mc+1].split(':')[0]))

    def draw(self):
        i=self.visible
        x,z,yaw,_=SITES[i]
        from . import street
        at=(x,self.heights[i],z)
        stage=self.stage
        r.set_shader_value(stage.shader,stage.loc['eye'],r.ffi.new('float[]',[0,1.65,5]),r.SHADER_UNIFORM_VEC3)
        stage.mode()
        street.draw(self.model,at,yaw,self.clock)
        r.rl_push_matrix()
        try:
            r.rl_translatef(*at)
            r.rl_rotatef(-math.degrees(yaw),0,1,0)
            turn=self.bar//4
            stage.crew(self.clock,turn%3,turn%3,self.bar%4==3,False,True,turn,
                       self.clock-self.bar_start if self.bar%4==0 else 4,self.clock,False)
        finally:
            r.rl_pop_matrix()
