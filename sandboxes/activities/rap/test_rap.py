"""Run with the game Python. Add --render for hidden-window replays and captures."""
import random
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter

from battle import Battle, TRACKS, HOOKS, CREWS, words


def answer(b,good=True):
    target=b.best if good else b.close
    if b.mode<2:
        return b.options.index(target)
    for part in words(target) if b.mode==2 else target.split('\n'):
        i=next(i for i,s in enumerate(b.options) if s==part and i not in b.used)
        b.toggle(i)
        b.toggle(i)
        b.toggle(i)
    return 0


def rules():
    assert len(HOOKS)==len(TRACKS)==5*len(CREWS)
    assert all(len(s)==2 for s in HOOKS)
    assert all(len(s)==9 for s in CREWS)
    for i,row in enumerate(TRACKS):
        assert len(row)==10 and len(set(row))==10
        for mode in range(4):
            for d in range(3):
                for seed in range(4):
                    b=Battle(i//5,d,mode,random.Random(seed),first=i)
                    assert len(set(b.deck))==12
                    if mode!=2:
                        assert len(set(b.options))==len(b.options)==(4 if mode<2 else 12 if not d else 16)
                    else:
                        assert 2<=len(b.options)/len(words(b.best))<=3, (b.best,b.close,len(b.options))
                        assert len(b.options)<=30
                        assert Counter(words(b.best))<=Counter(b.options)
                    assert b.choose(answer(b),0)['points']==120
                    assert b.choose(0,0) is None
                    b.next()
                    assert b.choose(answer(b,False),1)['quality']==1
                    b.next()
                    assert b.choose(answer(b),b.limit)['quality']==-1
                    b.next()
                    result=b.choose(answer(b),b.limit-.01)
                    assert result['comeback'] and result['points']==80
                    b.next()
                    if mode<2:
                        for s in b.options:
                            if s not in (b.best,b.close):
                                assert b.choose(b.options.index(s),0)['points']==0
                                break
                    else:
                        b.toggle(0)
                        assert b.choose(0,0)['points']==0 or mode==3
    print('Rules passed')


def render():
    from game import Game, r, font
    from stage import FEMALE, MALE
    from mix import speaker, speech
    for model in FEMALE+MALE:
        assert speech.profile(speaker(model,'mc'))['g']==('f' if model in FEMALE else 'm'), model
    import numpy as np
    r.set_config_flags(r.FLAG_WINDOW_HIDDEN|r.FLAG_MSAA_4X_HINT)
    r.init_window(1280,720,'Rap QC')
    font.load()
    random.seed(242)
    with TemporaryDirectory() as temp:
        path=Path(temp)/'shelf.json'
        game=Game(path)
        game.audio.mute=True

        def frame(name=None):
            r.begin_drawing()
            game.draw()
            r.rl_draw_render_batch_active()
            if name:
                r.take_screenshot('tmp/rap-'+name+'.png')
            r.end_drawing()

        frame('approach')
        game.z=1.8
        frame('walk')
        for state in ('watch','setup','songs'):
            game.act(('state',state))
            frame(state)
        for i in range(len(CREWS)):
            game.hood=i
            game.rival=i%3
            game.mode=i%4
            game.stage.night=i%2==1
            game.start()
            for j in range(6):
                game.tick(8)
                assert game.state=='answer'
                frame('play'+str(i) if j==0 else None)
                if j==0:
                    game.tick(100)
                else:
                    game.act(('commit',answer(game.b,j!=2)))
                assert game.state=='reply'
                if j==1:
                    assert game.last['comeback']
                    frame('recovery'+str(i) if i<4 else None)
                game.tick(11)
            assert game.state=='result'
            game.tick(.55)
            frame('end' if i==0 else None)
        game.audio.close()
        game=Game(path)
        game.audio.mute=True
        assert len(game.tapes)==13
        game.act(('replay',0))
        for _ in range(6):
            frame()
            game.tick(10)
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
    r.close_window()


if __name__=='__main__':
    rules()
    if '--render' in sys.argv:
        render()
