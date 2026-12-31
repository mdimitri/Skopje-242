"""Re-render the saved call/response log. One sample clock, no desktop capture."""
from datetime import datetime
from queue import SimpleQueue
from types import SimpleNamespace
import numpy as np
import pyray as r
from tools.promo.mp4 import Writer


class Export:
    def __init__(self,folder,audio):
        folder.mkdir(parents=True,exist_ok=True)
        self.path=folder/(datetime.now().strftime("Rap-%Y%m%d-%H%M%S-%f")+".mp4")
        self.tmp=self.path.with_suffix(".partial.mp4")
        self.writer=Writer(str(self.tmp),1280,720,24,7_000_000)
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

    def frame(self,audio,texture):
        image=r.load_image_from_texture(texture)
        try:
            rgba=np.frombuffer(r.ffi.buffer(image.data,1280*720*4),np.uint8).reshape(720,1280,4)
            self.writer.video(rgba[::-1,:,:3])
        finally:
            r.unload_image(image)
        sound=np.zeros((2000,1),'f')
        audio.fill(sound,len(sound),None,None)
        self.writer.audio(sound.repeat(2,axis=1))

    def finish(self,audio,save):
        try:
            self.writer.close()
            if save:
                self.tmp.replace(self.path)
        finally:
            audio.stream=self.stream
            audio.master=self.master
            audio.phrase=audio.take=None
            if self.stream:
                self.stream.start()
            self.tmp.unlink(missing_ok=True)
