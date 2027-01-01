"""Re-render the saved call/response log. One sample clock, no desktop capture."""
from datetime import datetime
from queue import SimpleQueue
from types import SimpleNamespace
import time
import numpy as np
import pyray as r
import font
from tools.promo.mp4 import Writer


W,H,FPS=1920,1080,30


class Export:
    def __init__(self,folder,audio):
        folder.mkdir(parents=True,exist_ok=True)
        self.path=folder/(datetime.now().strftime("Rap-%Y%m%d-%H%M%S-%f")+".mp4")
        self.tmp=self.path.with_suffix(".partial.mp4")
        self.writer=Writer(str(self.tmp),W,H,FPS,12_000_000)
        self.small=r.load_render_texture(W,H)
        # Captions are drawn at 4K, so swap in a larger glyph atlas for the clip.
        self.fonts,self.base=dict(font._fonts),font.BASE
        font._fonts.clear()
        font.BASE=96
        font.load()
        self.waiting=None
        self.voiced=False
        self.stream=audio.stream
        if self.stream:
            self.stream.stop()
        audio.stream=SimpleNamespace(active=True)
        self.master=audio.master
        audio.master=1.
        audio.pause=False
        audio.events.clear()
        audio.pending=SimpleQueue()
        audio.phrase=audio.take=None
        audio.position=audio.quiet_until=0

    def ready(self,audio):
        # Wait in wall time for speech preparation, never in the MP4 timeline.
        take=audio.take
        if take and any(line is None for line in take.lines):
            if self.waiting is None:
                self.waiting=time.monotonic()
            if time.monotonic()-self.waiting<8:
                return False
            for i,line in enumerate(take.lines):
                if line is None:
                    take.lines[i]=np.zeros(round(48000*120/audio.bpm),'f')
        self.waiting=None
        if take:
            take.grid=7500  # sixteenth-note handoffs in the edited performance
        self.voiced=bool(take)
        return True

    def frame(self,audio,texture):
        r.begin_texture_mode(self.small)
        r.draw_texture_pro(texture,(0,0,texture.width,-texture.height),(0,0,W,H),(0,0),0,r.WHITE)
        r.end_texture_mode()
        image=r.load_image_from_texture(self.small.texture)
        try:
            rgba=np.frombuffer(r.ffi.buffer(image.data,W*H*4),np.uint8).reshape(H,W,4)
            self.writer.video(rgba[::-1,:,:3])
        finally:
            r.unload_image(image)
        sound=np.zeros((48000//FPS,1),'f')
        audio.fill(sound,len(sound),None,None,demo=True)
        self.writer.audio(sound.repeat(2,axis=1))

    def finish(self,audio,save):
        try:
            self.writer.close()
            if save:
                self.tmp.replace(self.path)
        finally:
            r.unload_render_texture(self.small)
            for face in font._fonts.values():
                r.unload_font(face)
            font._fonts.clear()
            font._fonts.update(self.fonts)
            font.BASE=self.base
            audio.stream=self.stream
            audio.master=self.master
            audio.phrase=audio.take=None
            if self.stream:
                self.stream.start()
            self.tmp.unlink(missing_ok=True)
