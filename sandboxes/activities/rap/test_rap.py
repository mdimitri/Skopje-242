"""Run with the game Python. Add --render for hidden-window replays and captures."""
import random
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
from sandboxes.activities.rap.battle import Battle, TRACKS, HOOKS, CREWS, words, pickups, GRAMMAR, STORIES, STYLE, local_tracks, owner, VOLUMES, PLOTS


def answer(b,good=True):
    target=b.best if good else b.close
    if b.mode<2:
        return b.options.index(target)
    chunks=words(target)[len(b.prefix):] if b.mode==2 else target.split('\n')
    if b.prefix and not good:
        chunks=words(b.best)[-3:-1]
    for part in chunks:
        i=next(i for i,s in enumerate(b.options) if s==part and i not in b.used)
        b.toggle(i)
        b.toggle(i)
        b.toggle(i)
    return 0


def rules():
    from sandboxes.activities.rap.battle import VERDICTS, TOPICS, distractors, read
    from sandboxes.activities.rap.locations import SITES
    from sandboxes.activities.rap.stage import MOVES,STEPS,breaking
    assert len(SITES)==len(CREWS)==18
    assert all(name.startswith(crew[0]) for (*_,name),crew in zip(SITES,CREWS))
    assert len(set(MOVES))==len(STEPS)+len(breaking.POWER)>=33
    assert len(VERDICTS)==6 and all(len(set(v))>=10 for v in VERDICTS.values())
    assert len(HOOKS)==len(TRACKS)==15*len(CREWS)
    assert all(len(s)==2 for s in HOOKS)
    assert all(len(s)==9 for s in CREWS)
    warmups={tuple(words(' '.join(pair))) for h in range(len(CREWS))
             for mc in range(3) for pair in pickups(h,mc)}
    assert len(warmups)==3*(20+len(CREWS)*(8+3*4))
    assert warmups.isdisjoint(tuple(words(' '.join(hook))) for hook in HOOKS)
    assert [name for name,tags in read('topics.txt')]==[r[0] for r in TRACKS]+PLOTS
    assert len(PLOTS)==len(CREWS)*VOLUMES==54
    assert len(set(row[0] for row in TRACKS))==len(TRACKS)
    for i in range(len(TRACKS)):
        h=owner(i)
        assert i in local_tracks(h)
        for start in range(0,16,4):
            for plot in range(h*VOLUMES,(h+1)*VOLUMES):
                title=i if 4<=start<12 else len(TRACKS)+plot
                pool=distractors(h,i,start,plot)
                assert len(pool)>=8 and TOPICS[title]
                assert all(owner(j)!=h and TOPICS[title].isdisjoint(TOPICS[j]) for j in pool)
    written=set()
    for h in range(len(CREWS)):
        local=STORIES[h*24:h*24+24]+[TRACKS[i][k:k+3] for i in local_tracks(h) for k in range(1,13,3)]
        assert len(local)==84
        for v in range(VOLUMES):
            b=Battle(h,0,3,random.Random(42),seen=local_tracks(h)[:2*v])
            assert b.plot==VOLUMES*h+v and b.script[:4]==local[8*v:8*v+4]
            assert b.script[-4:]==local[8*v+4:8*v+8]
        for call,best,near in local:
            assert tuple(words(call+' '+best)) not in warmups
            assert len({words(s)[-1] for s in (call,best,near)})==3, (call,best,near)
            for line in (call,best,near):
                key=tuple(words(line))
                assert key not in written,line
                written.add(key)
            assert set(words(near))-set(words(best)), (best,near)
            assert len(words(best))>=4
            assert not (set(words(best)+words(near))-GRAMMAR.keys()), (best,near)
        for d in range(3):
            assert len(pickups(h,d))==96
            for mode in range(4):
                b=Battle(h,d,mode,random.Random(42))
                for j in range(b.rounds):
                    result=b.choose(answer(b),0)
                    assert result['quality']==2 and result['reply']==b.best
                    if j+1<b.rounds:
                        b.next()
                assert sum(len(row['call'].splitlines()) for row in b.log)==16
                assert b.score>=b.target
    for i,row in enumerate(TRACKS):
        assert len(row)==13 and len(set(row))==13
        for mode in range(4):
            for d in range(3):
                for seed in range(4):
                    b=Battle(owner(i),d,mode,random.Random(seed),first=i)
                    assert len(set(b.deck))==2 and len(b.script)==16
                    if mode==3:
                        assert len(b.racks)==4
                        for rack,(_,best,near) in zip(b.racks,b.script):
                            assert len(set(rack))==2+2*d
                            assert {best,near} <= {b.options[j] for j in rack}
                    if mode!=2:
                        assert len(set(b.options))==len(b.options)==(4 if mode<2 else (8,14,16)[d])
                    elif d==0:
                        assert len(b.options)==4 and b.limit==60
                        assert words(b.best)[:-3]==b.prefix
                    else:
                        assert len(b.options)>=(1+d)*len(words(b.best)), (b.best,b.close,len(b.options))
                        assert len(b.options)<=42
                        assert Counter(words(b.best))<=Counter(b.options)
                    assert b.choose(answer(b),0)['points']==120
                    assert b.choose(0,0) is None
                    b.next()
                    partial=b.choose(answer(b,False),1)
                    assert partial['quality']==1
                    if not b.prefix:
                        assert partial['reply']==b.close
                    b.next()
                    assert b.choose(answer(b),b.limit)['quality']==-1
                    b.next()
                    result=b.choose(answer(b),b.limit-.01)
                    assert result['comeback'] and result['points']==80
                    if b.rounds==4:
                        continue
                    b.next()
                    if mode<2:
                        for s in b.options:
                            if s not in (b.best,b.close):
                                assert b.choose(b.options.index(s),0)['points']==0
                                break
                    else:
                        b.toggle(0)
                        assert b.choose(0,0)['points']==0 or mode==3
    for h in range(len(CREWS)):
        b=Battle(h,0,2,random.Random(h))
        for j in range(b.rounds):
            assert b.prefix and not b.assist(19.99)
            assert b.assist(20) and len(b.used)==1
            assert b.assist(40) and len(b.used)==2
            assert not b.assist(59.99) and not b.locked
            assert [b.options[i] for i in b.used]==words(b.best)[-3:-1]
            b.toggle(b.used[-1])
            assert not b.assist(51) and len(b.used)==1
            b.assisted=0
            b.assist(51)
            b.toggle(next(i for i,w in enumerate(b.options) if w==words(b.best)[-1] and i not in b.used))
            assert b.choose(0,52)['quality']==2
            if j+1<b.rounds:
                b.next()
    for d in (1,2):
        b=Battle(0,d,2,random.Random(42))
        assert not b.assist(.3*b.limit)
        assert b.assist(.34*b.limit)==(d==1)
        assert not b.assist(.98*b.limit)
        assert [b.options[i] for i in b.used]==words(b.best)[:2-d]
    print('Rules passed')


def clocks():
    import numpy as np
    from sandboxes.activities.rap.mix import Take
    from sandboxes.activities.rap.cadence import prepare,trim,accents
    from sandboxes.activities.rap.game import Game
    from sandboxes.activities.rap.battle import TEMPO
    for bpm in TEMPO:
        step=bpm/96
        voice=Take(2,117)
        voice.lines=[np.ones(32003),np.ones(500)]
        position=117
        starts=[]
        for _ in range(240):
            t=position+np.arange(512)*step
            out=np.zeros(512)
            before=voice.offset
            voice.render(t,out,step)
            if not before and out.any():
                starts.append(t[np.flatnonzero(out)[0]])
            position+=512*step
            if voice.done:
                break
        assert len(starts)==2 and all(x%30000<step+.00001 for x in starts), starts
        # The previous line can end just before the beat in the same live/export block.
        for block in (512,2000):
            t=30000+(np.arange(block)-block//2+.25)*step
            voice=Take(2,0)
            voice.lines=[np.ones(101),np.ones(80)*.5]
            voice.offset=1
            out=np.zeros(block)
            voice.render(t,out,step)
            assert voice.done and np.flatnonzero(out==.48)[0]==block//2
            # A late result must wait for the next boundary, never play catch-up.
            voice=Take(1,0)
            out.fill(0)
            voice.render(t,out,step)
            voice.lines[0]=np.ones(80)
            voice.render(t+block*step,out,step)
            assert not out.any()
            voice.render(t+30000,out,step)
            assert voice.done and np.flatnonzero(out)[0]==block//2

        sr=22050
        pulse=np.sin(np.arange(sr//5)*2*np.pi*160/sr)*.3
        pcm=(32767*np.concatenate([np.zeros(sr//4),pulse,np.zeros(sr//2),
                                   np.tile(pulse,7),np.zeros(sr//4)])).astype('int16')
        x=trim(pcm.astype('f')/32768,sr)
        assert len(x)<sr*1.9
        for hero in (None,'fitka','bilder'):
            source,target=accents(x,sr,bpm,hero)
            assert len(source)>2 and np.all(np.diff(target)>0)
            tick=target[-2]*bpm/(60*sr)*8
            assert abs(tick-round(tick))<1e-6
            sound=prepare(pcm,sr,bpm,hero)
            assert np.isfinite(sound).all() and abs(len(sound)-target[-1]*48000/sr)<3
            # Neither a pitch change nor a clipped consonant is an acceptable shortcut.
            hz=np.argmax(np.abs(np.fft.rfft(sound)))*48000/len(sound)
            assert abs(hz-160)<3
            assert np.flatnonzero(abs(sound)>.01)[0]<480
    g=Game.__new__(Game)
    g.motion=g.focus_mix=g.beat=0.
    g.state='answer'
    for mode in range(4):
        g.mode=mode
        g.motion=g.beat=0.
        for i in range(100):
            g.beat+=.05
            g.advance_scene(.05)
        assert abs(g.motion-5/10)<1e-6
    g.state='reply'
    for i in range(60):
        g.beat+=.05
        g.advance_scene(.05)
    assert abs(g.beat-g.motion-round(g.beat-g.motion))<1e-6
    print('Clocks passed')


def render():
    from sandboxes.activities.rap.game import Game, r, font
    from sandboxes.activities.rap.stage import FEMALE, MALE, MOVES
    from sandboxes.activities.rap.mix import speaker, speech
    for model in FEMALE+MALE:
        assert speech.profile(speaker(model,'mc'))['g']==('f' if model in FEMALE else 'm'), model
    import numpy as np
    r.set_config_flags(r.FLAG_WINDOW_HIDDEN|r.FLAG_WINDOW_RESIZABLE|r.FLAG_MSAA_4X_HINT)
    r.init_window(1280,720,'Rap QC')
    font.load()
    from sandboxes.activities.rap import street
    prop=street.build(0)
    r.begin_drawing()
    r.clear_background(r.DARKGRAY)
    r.begin_mode_3d(r.Camera3D((2,2,4),(0,.55,-1.6),(0,1,0),53,0))
    street.draw(prop,(0,0,0),-.18,8.15)
    r.end_mode_3d()
    r.rl_draw_render_batch_active()
    r.take_screenshot('tmp/rap-street.png')
    r.end_drawing()
    r.unload_model(prop)
    random.seed(242)
    with TemporaryDirectory() as temp:
        path=Path(temp)/'shelf.json'
        game=Game(path)
        game.debug=False
        game.audio.mute=True

        def frame(name=None):
            r.begin_drawing()
            game.draw()
            r.rl_draw_render_batch_active()
            if name:
                r.take_screenshot('tmp/rap-'+name+'.png')
            r.end_drawing()

        assert len(STYLE)==40
        assert all(len(game.audio.data[f'beat{i}'])==480000 for i in range(36))
        assert all(len(game.audio.data[f'box{i}'])==240000 for i in range(10))
        assert all(game.audio.data[f'cut{i}'].any() for i in range(11))
        frame('approach')
        for move in range(len(MOVES)):
            game.stage.dance_set=(move,)*4
            for t in (0.,.75,1.5,2.,3.25,3.99999):
                bones,*_=game.stage.pose(5,2.21,.69,-35,'dance',t,0,game.stage.dance_set)
                assert np.isfinite(bones).all()
                if not t:
                    planted=bones
            assert np.max(np.abs(planted-bones))<.003,move
        stage=game.stage
        stage.routines.clear()
        patterns=set()
        for i in range(6):
            stage.routine(i)
            patterns.add(stage.stunt)
            if stage.stunt=='trade':
                assert stage.partner[1:3]==stage.dance_set[2:0:-1]
            elif stage.stunt in ('mirror','linked'):
                assert stage.partner==stage.dance_set
            else:
                assert stage.partner is None
        assert patterns=={'centre','solo','trade','linked','mirror'}
        game.state='call'
        game.advance_scene(1.8)
        assert game.stage.pan==1.
        game.state='answer'
        game.advance_scene(.9)
        assert abs(game.stage.pan)<1e-6 and game.stage.sweep>.99
        game.advance_scene(.9)
        assert game.stage.pan==-1.
        game.state='walk'
        game.advance_scene(1.8)
        for seed in range(3):
            game.opening(random.Random(seed))
            assert game.z>7 and game.bar%4 and game.motion and game.approach
            frame('opening'+str(seed))
            game.update_clock(2)
            assert 4<game.z<5 and game.moving
            frame('approach'+str(seed))
            if seed==0:
                from unittest.mock import patch
                with patch.object(r,'is_key_down',side_effect=lambda k:k==r.KEY_D):
                    game.update_clock(.1)
                stopped=game.z
                game.update_clock(3)
                assert not game.approach and game.z==stopped and game.x>-1.5
            elif seed==1:
                game.act(('state','watch'))
                assert game.z<=2.6 and not game.approach
                game.state='walk'
            else:
                game.update_clock(2.3)
                assert game.z<=2.6 and not game.approach and not game.moving
                assert min(game.stride,1-game.stride)<.001
        game.hood=game.bar=game.stage.angle=0
        game.stage.night=False
        game.rival=0
        game.mode=2
        game.start()
        game.tick(20)
        frame('assist0')
        for j in (1,2):
            game.tick(15.65)
            assert len(game.b.used)==j
            frame()
            time.sleep(.21)
            frame('assist'+str(j))
        game.state='walk'
        game.state='watch'
        for tick in (8,21,34,47,274,310,356):
            game.motion=game.beat=tick/30
            game.stage.angle=.36
            game.stage.distance=4.4
            frame('trail'+str(tick))
        game.stage.phrase=0
        game.stage.stunt='linked'
        game.stage.partner=game.stage.dance_set=(0,24,32,18)
        for tick in (5,6,9,10):
            game.motion=game.beat=tick
            frame('spin'+str(tick))
        game.stage.angle=game.motion=game.beat=0.
        game.stage.distance=5.45
        game.state='walk'
        game.z=1.8
        frame('walk')
        for state in ('watch','setup','songs'):
            game.act(('state',state))
            frame(state)
        from types import SimpleNamespace
        game.state='setup'
        for i in range(22):
            r.begin_drawing()
            with patch.object(r,'get_frame_time',return_value=1/30):
                game.draw(SimpleNamespace(x=200,y=489,click=False))
            if i==21:
                r.rl_draw_render_batch_active()
                r.take_screenshot('tmp/rap-hover.png')
            r.end_drawing()
        assert game.rival==0 and game.stage.spot>.95
        crowds=set()
        for i in range(len(CREWS)):
            game.hood=i
            game.rival=i%3
            game.mode=i%4
            game.stage.night=i%2==1
            game.start()
            for j in range(game.b.rounds):
                game.tick(20)
                assert game.state=='answer'
                frame('play'+str(i) if j==0 else None)
                if j==0:
                    crowds.add(game.stage.extras)
                    for index,sign in ((5,1),(6,-1)):
                        bones,_,_,tips=stage.pose(index,sign*2.13,.7,-35*sign,'dance',10.,'linked',(1,24,32,16))
                        shoe=tips[3 if sign>0 else 2]
                        assert abs(shoe[1]-1.16)<.005 and .09<sign*shoe[0]<.14,(i,shoe)
                    game.tick(game.b.limit*60/game.b.bpm+1.6)
                else:
                    game.act(('commit',answer(game.b,j!=2)))
                assert game.state=='reply'
                if j==1:
                    assert game.last['comeback']
                    game.age=1.55
                    frame('recovery'+str(i) if i<4 else None)
                game.tick(20)
                assert game.state=='reply' and game.break_end is not None
                game.tick(2)
            assert game.state=='result'
            game.tick(.55)
            frame('end' if i==0 else None)
        game.audio.close()
        assert crowds=={0,2,4,6}
        game.stage.close()
        game=Game(path)
        game.debug=False
        game.audio.mute=True
        assert len(game.tapes)==len(CREWS)
        game.act(('replay',0))
        for _ in game.tapes[game.pick]['log']:
            frame()
            game.tick(20)
            game.tick(20)
            game.tick(2)
        assert game.state=='shelf'
        old=dict(game.tapes[0],log=game.tapes[0]['log'][:6])
        game.tapes.append(old)
        game.act(('replay',len(game.tapes)-1))
        for _ in range(6):
            game.tick(20)
            game.tick(20)
            game.tick(2)
        assert game.state=='shelf'
        game.act(('state','watch'))
        for low in (False,True):
            game.stage.low=low
            frame()
            samples=[]
            for j in range(165):
                game.stage.angle=6.28*j/90
                game.stage.distance=3 if j<45 else 5.45
                game.tick(.04)
                before=time.perf_counter()
                frame()
                if j>=75:
                    samples.append(1000*(time.perf_counter()-before))
                if j%15==0:
                    frame(f'angle{low}{j}')
            print('low',low,'ms p50 p95',np.percentile(samples,[50,95]))
        game.audio.close()
        game.stage.close()
    # Exercise the picker and reversible tile clicks through the host adapter.
    from sandboxes.runtime.manager import Canvas, GAMES, panel, game_rect
    from sandboxes.activities.rap.game import Scene
    ui=Canvas()
    ui.click=True
    x,y,w,h=game_rect(list(GAMES).index('rap'))
    assert y+h<600
    ui.x,ui.y=x+20,y+20
    r.begin_drawing()
    assert panel(ui,'',list(GAMES),list(GAMES).index('rap'))=='rap'
    r.rl_draw_render_batch_active()
    r.take_screenshot('tmp/rap-picker.png')
    r.end_drawing()
    from unittest.mock import patch
    with patch.dict('os.environ',SK242_INSPECT='1'):
        scene=Scene(None,None,'',1)
    assert scene.lens.ready and scene.dof
    scene.prepare(.6)
    scene.audio.mute=True
    def host(x=-1,y=-1):
        ui.x,ui.y=x,y
        r.begin_drawing()
        r.begin_mode_2d(ui.camera)
        assert scene.frame(ui,.01)
        r.end_mode_2d()
        r.end_drawing()
    ui.click=False
    scene.state='watch'
    scene.stage.low=False
    scene.bar=0
    scene.bar_start=scene.beat
    for scene.dof in (False,True):
        times=[]
        for j in range(55):
            start=time.perf_counter()
            host()
            if j>=10:
                times.append(1000*(time.perf_counter()-start))
        print('Host focus',scene.dof,'ms p50 p95',np.percentile(times,[50,95]))
    with patch.object(r,'is_key_pressed',side_effect=lambda k:k==r.KEY_SPACE):
        scene.tick(.01)
    frozen=scene.age,scene.motion
    scene.tick(12)
    assert scene.read_hold and scene.audio.pause and frozen==(scene.age,scene.motion)
    with patch.object(r,'is_key_pressed',side_effect=lambda k:k==r.KEY_SPACE):
        scene.tick(.01)
    assert not scene.read_hold and not scene.audio.pause
    scene.debug=False
    scene.mode=2
    scene.rival=0
    scene.start()
    scene.tick(20)
    scene.tick(1.35)
    assert scene.state=='answer' and scene.elapsed==0
    for slow,untimed,beats in ((True,False,1),(False,True,0),(False,False,2)):
        scene.act(('pace',0))
        assert (scene.slow,scene.untimed)==(slow,untimed)
        before=scene.elapsed
        scene.tick(120/scene.b.bpm)
        assert abs(scene.elapsed-before-beats)<1e-6
    scene.debug=True
    ui.click=True
    for scene.mode in range(4):
        scene.rival=2
        scene.start()
        scene.tick(20)
        scene.tick(120)
        assert scene.state=='answer' and scene.elapsed==0
        host()
        if scene.mode<2:
            scene.commit(0)
            assert scene.state=='reply'
            continue
        if scene.mode==3:
            j=scene.b.racks[0][0]
            (x,y,w),_,_=scene.positions[j]
            host(x+w/2,y+10)
            host()
            assert scene.b.used==[j]
            (x,y,w),_,_=scene.positions[j]
            host(x+w/2,y+10)
            assert not scene.b.used
            scene.act(('rack',0))
            host()
        for i in (0,1,2):
            (x,y,w),_,_=scene.positions[i]
            host(x+w/2,y+10)
        host()
        assert scene.b.used==[0,1,2]
        (x,y,w),_,_=scene.positions[1]
        host(x+w/2,y+10)
        assert scene.b.used==[0,2] and scene.elapsed==0
    for w,h in ((1000,800),(1440,720)):
        r.set_window_size(w,h)
        r.poll_input_events()
        scene.state='setup'
        scene.pause=''
        scale=min(w/1280,h/720)
        for expected,x in ((0,100),(2,902)):
            scene.format_step=False
            point=r.Vector2(w/2+(x-640)*scale,h/2+120*scale)
            with patch.object(r,'get_mouse_position',return_value=point):
                ui=Canvas()
            ui.click=True
            assert abs(ui.scale-scale)<.001
            host(ui.x,ui.y)
            assert scene.rival==expected
    scene.close()
    r.close_window()


if __name__=='__main__':
    rules()
    clocks()
    if '--render' in sys.argv:
        render()
