"""Re-render the saved call/response log. One sample clock, no desktop capture."""
from datetime import datetime
from queue import SimpleQueue
from types import SimpleNamespace
import time
import numpy as np
import pyray as r
from tools.promo.mp4 import Writer


class Export:
    def __init__(self,folder,audio,log):
        folder.mkdir(parents=True,exist_ok=True)
        self.path=folder/(datetime.now().strftime("Rap-%Y%m%d-%H%M%S-%f")+".mp4")
        self.tmp=self.path.with_suffix(".partial.mp4")
        # Reserve space for 192 kb/s AAC and encoder variation.
        seconds=sum(max(2.5,len(line.split())*.48) for row in log
                    for part in ('call','reply') for line in row[part].splitlines())
        rate=int(205_000_000/max(seconds,1))-192_000
        self.writer=Writer(str(self.tmp),1280,720,24,max(400_000,min(rate,5_000_000)))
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
        image=r.load_image_from_texture(texture)
        try:
            rgba=np.frombuffer(r.ffi.buffer(image.data,1280*720*4),np.uint8).reshape(720,1280,4)
            self.writer.video(rgba[::-1,:,:3])
        finally:
            r.unload_image(image)
        sound=np.zeros((2000,1),'f')
        audio.fill(sound,len(sound),None,None,demo=True)
        self.writer.audio(sound.repeat(2,axis=1))

    def finish(self,audio,save):
        try:
            self.writer.close()
            if save:
                if self.tmp.stat().st_size>30_000_000:
                    import shutil, subprocess
                    if shutil.which('ffmpeg'):
                        small=self.tmp.with_suffix('.small.mp4')
                        try:
                            rate=int(212_000_000*24/self.writer.vt)-128_000
                            subprocess.run(['ffmpeg','-v','error','-y','-i',str(self.tmp),
                                            '-c:v','libx264','-preset','veryfast','-b:v',str(max(150000,rate)),
                                            '-c:a','aac','-b:a','128k',str(small)],
                                           creationflags=subprocess.CREATE_NO_WINDOW,check=True)
                            small.replace(self.tmp)
                        except subprocess.CalledProcessError as exc:
                            raise OSError('MP4 compression failed') from exc
                        finally:
                            small.unlink(missing_ok=True)
                self.tmp.replace(self.path)
        finally:
            audio.stream=self.stream
            audio.master=self.master
            audio.phrase=audio.take=None
            if self.stream:
                self.stream.start()
            self.tmp.unlink(missing_ok=True)
