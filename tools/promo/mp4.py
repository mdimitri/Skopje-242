"""H.264 + AAC .mp4 writer on Windows Media Foundation (built into Windows; no ffmpeg needed)."""
import ctypes as C
import uuid

import numpy as np

HR = C.c_long


class GUID(C.Structure):
    _fields_ = [("b", C.c_ubyte * 16)]

    def __init__(self, s):
        super().__init__()
        self.b[:] = uuid.UUID(s).bytes_le


def _fmt(code):
    return GUID("%08x-0000-0010-8000-00aa00389b71" % code)


MAJOR, SUBTYPE = GUID("48eba18e-f8c9-4687-bf11-0a74c9f96a8f"), GUID("f7e34c9a-42e8-4714-b74b-cb29d72c35e5")
VIDEO, AUDIO = _fmt(0x73646976), _fmt(0x73647561)
H264, NV12, AAC, PCM = _fmt(0x34363248), _fmt(0x3231564E), _fmt(0x1610), _fmt(1)
BITRATE = GUID("20332624-fb0d-4d9e-bd0d-cbf6786c102e")
INTERLACE = GUID("e2724bb8-e676-4806-b4b2-a8d6efb44ccd")
FRAME_SIZE = GUID("1652c33d-d6b2-4012-b834-72030849a37d")
FRAME_RATE = GUID("c459a2e8-3d2c-4e44-b132-fee5156c7bb0")
PAR = GUID("c6376a1e-8d0a-4027-be45-6d9a0ad39bb6")
PROFILE = GUID("ad76a80b-2d5c-4e0b-b375-64e520137036")
MATRIX = GUID("3e23d450-2c75-4d25-a00e-b91670d12327")
RANGE = GUID("c21b8ee5-b956-4071-8daf-325edf5cab11")
CHANNELS = GUID("37e48bf5-645e-4c5b-89de-ada9e29b696a")
RATE = GUID("5faeeae7-0290-4c31-9e8a-c534f68d9dba")
BITS = GUID("f2deb57f-40fa-4764-aa33-ed4f2d1ff669")
BYTES_PER_S = GUID("1aab75c8-cfef-451c-ab95-ac034b8e1731")
BLOCK = GUID("322de230-9eeb-43bd-ab7a-ff412251541d")


def _call(obj, index, *args, types=()):
    vtbl = C.cast(obj, C.POINTER(C.POINTER(C.c_void_p))).contents
    fn = C.WINFUNCTYPE(HR, C.c_void_p, *types)(vtbl[index])
    hr = fn(obj, *args)
    if hr < 0:
        raise OSError(f"Media Foundation call {index} failed: 0x{hr & 0xffffffff:08x}")


def _u32(o, key, v):
    _call(o, 21, C.byref(key), v, types=(C.c_void_p, C.c_uint32))


def _u64(o, key, hi, lo):
    _call(o, 22, C.byref(key), (hi << 32) | lo, types=(C.c_void_p, C.c_uint64))


def _guid(o, key, v):
    _call(o, 24, C.byref(key), C.byref(v), types=(C.c_void_p, C.c_void_p))


class Writer:
    def __init__(self, path, w, h, fps=30, bitrate=14_000_000, sr=48000):
        self.w, self.h, self.fps, self.sr = w, h, fps, sr
        self.vt = 0
        self.at = 0
        C.windll.ole32.CoInitializeEx(None, 0)
        self.plat = C.windll.mfplat
        self._ok(self.plat.MFStartup(0x00020070, 0))
        self.writer = C.c_void_p()
        self._ok(C.windll.mfreadwrite.MFCreateSinkWriterFromURL(C.c_wchar_p(path), None, None, C.byref(self.writer)))
        self.vs = self._stream(self._video_type(H264, bitrate), self._video_type(NV12))
        self.as_ = self._stream(self._audio_type(AAC), self._audio_type(PCM))
        _call(self.writer, 5)

    @staticmethod
    def _ok(hr):
        if hr < 0:
            raise OSError(f"Media Foundation failed: 0x{hr & 0xffffffff:08x}")

    def _type(self, major, sub):
        t = C.c_void_p()
        self._ok(self.plat.MFCreateMediaType(C.byref(t)))
        _guid(t, MAJOR, major)
        _guid(t, SUBTYPE, sub)
        return t

    def _video_type(self, sub, bitrate=0):
        t = self._type(VIDEO, sub)
        _u64(t, FRAME_SIZE, self.w, self.h)
        _u64(t, FRAME_RATE, self.fps, 1)
        _u64(t, PAR, 1, 1)
        _u32(t, INTERLACE, 2)
        _u32(t, MATRIX, 1)                    # BT.709, limited range
        _u32(t, RANGE, 2)
        if bitrate:
            _u32(t, BITRATE, bitrate)
            _u32(t, PROFILE, 100)             # High
        return t

    def _audio_type(self, sub):
        t = self._type(AUDIO, sub)
        _u32(t, CHANNELS, 2)
        _u32(t, RATE, self.sr)
        _u32(t, BITS, 16)
        if sub is AAC:
            _u32(t, BYTES_PER_S, 24000)
        else:
            _u32(t, BLOCK, 4)
            _u32(t, BYTES_PER_S, self.sr * 4)
        return t

    def _stream(self, out_type, in_type):
        i = C.c_uint32()
        _call(self.writer, 3, out_type, C.byref(i), types=(C.c_void_p, C.c_void_p))
        _call(self.writer, 4, i, in_type, None, types=(C.c_uint32, C.c_void_p, C.c_void_p))
        return i.value

    def _write(self, stream, data, t, dur):
        buf, sample = C.c_void_p(), C.c_void_p()
        n = len(data)
        self._ok(self.plat.MFCreateMemoryBuffer(n, C.byref(buf)))
        p = C.c_void_p()
        _call(buf, 3, C.byref(p), None, None, types=(C.c_void_p,) * 3)
        C.memmove(p, data, n)
        _call(buf, 4)
        _call(buf, 6, n, types=(C.c_uint32,))
        self._ok(self.plat.MFCreateSample(C.byref(sample)))
        _call(sample, 42, buf, types=(C.c_void_p,))
        _call(sample, 36, t, types=(C.c_int64,))
        _call(sample, 38, dur, types=(C.c_int64,))
        _call(self.writer, 6, stream, sample, types=(C.c_uint32, C.c_void_p))
        for o in (sample, buf):
            vtbl = C.cast(o, C.POINTER(C.POINTER(C.c_void_p))).contents
            C.WINFUNCTYPE(C.c_ulong, C.c_void_p)(vtbl[2])(o)

    def video(self, rgb):
        """rgb: (h, w, 3) uint8, top row first."""
        r, g, b = (rgb[..., i].astype(np.uint16) for i in range(3))     # sums stay below 65536
        y = ((47 * r + 157 * g + 16 * b + 128) >> 8) + 16
        r2, g2, b2 = (((a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) >> 2).astype(np.int16) for a in (r, g, b))
        uv = np.empty((self.h // 2, self.w), np.uint8)
        uv[:, 0::2] = ((-26 * r2 - 87 * g2 + 112 * b2 + 128) >> 8) + 128
        uv[:, 1::2] = ((112 * r2 - 102 * g2 - 10 * b2 + 128) >> 8) + 128
        t = self.vt * 10_000_000 // self.fps
        self.vt += 1
        self._write(self.vs, y.astype(np.uint8).tobytes() + uv.tobytes(), t, self.vt * 10_000_000 // self.fps - t)

    def audio(self, pcm):
        """pcm: (n, 2) float32 in -1..1."""
        data = (np.clip(pcm, -1.0, 1.0) * 32767.0).astype("<i2")
        for i in range(0, len(data), self.sr // 10):
            part = data[i:i + self.sr // 10]
            t = self.at * 10_000_000 // self.sr
            self.at += len(part)
            self._write(self.as_, part.tobytes(), t, self.at * 10_000_000 // self.sr - t)

    def close(self):
        _call(self.writer, 11)
        self.plat.MFShutdown()
