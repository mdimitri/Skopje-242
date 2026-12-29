"""Move the baked pigeons from the viewer into assets/pigeon.  serve WORKDIR | pack WORKDIR  (see tools/pigeon_bake.js)"""
import http.server
import io
import json
import os
import sys
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "pigeon")


def serve(work):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=os.path.join(ROOT, "sandboxes", "activities", "pigeon"), **k)

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def translate_path(self, path):
            if path.split("?")[0] == "/pigeon_bake.js":
                return os.path.join(ROOT, "tools", "pigeon_bake.js")
            return super().translate_path(path)

        def do_POST(self):
            data = self.rfile.read(int(self.headers["Content-Length"]))
            with open(os.path.join(work, os.path.basename(self.path)), "wb") as f:
                f.write(data)
            self.send_response(200)
            self.end_headers()

        def log_message(self, *a):
            pass
    print("http://127.0.0.1:8792/index.html", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", 8792), Handler).serve_forever()


def pack(work):
    from PIL import Image
    os.makedirs(os.path.join(OUT, "sounds"), exist_ok=True)
    birds = []
    for i in range(sum(f.endswith("_p.jpg") for f in os.listdir(work))):
        m = json.load(open(os.path.join(work, f"b{i}.json"), encoding="utf8"))
        check = m.pop("check", None)
        if check:
            json.dump({"bird": i, "poses": check}, open(os.path.join(work, f"check{i}.json"), "w"))
        n, raw = m["nv"], np.fromfile(os.path.join(work, f"b{i}.mesh"), np.float32)
        cut, at = {}, 0
        for key, w in (("pos", 3), ("nor", 3), ("uv", 2), ("bone", 4), ("weight", 4), ("puff", 3), ("crop", 3), ("thin", 3)):
            cut[key] = raw[at:at+n*w].reshape(n, w)
            at += n*w
        index = raw[at:].astype(np.uint32)
        assert len(index) == m["ni"]

        def image(name, size, mode):
            buf = io.BytesIO()
            Image.open(os.path.join(work, f"b{i}_{name}.jpg")).convert(mode).resize((size, size), Image.LANCZOS).save(buf, "JPEG", quality=86)
            return np.frombuffer(buf.getvalue(), np.uint8)
        np.savez_compressed(
            os.path.join(OUT, f"{i:02d}.npz"), meta=np.frombuffer(json.dumps(m, ensure_ascii=False).encode(), np.uint8),
            pos=np.round(cut["pos"]*500).astype(np.int16), nor=np.round(cut["nor"]*127).astype(np.int8), uv=np.round(cut["uv"]*65535).astype(np.uint16),
            bone=cut["bone"].astype(np.uint16), weight=np.round(cut["weight"]*255).astype(np.uint8),
            morph=np.round(np.stack([cut[k] for k in ("puff", "crop", "thin")], 1)*2000).astype(np.int16), index=index.astype(np.uint16 if n < 65536 else np.uint32),
            colour=image("c", 2048, "RGB"), alpha=image("a", 2048, "L"), normal=image("n", 1024, "RGB"), surface=image("o", 1024, "RGB"))
        Image.open(os.path.join(work, f"b{i}_p.jpg")).convert("RGB").save(os.path.join(OUT, f"{i:02d}.jpg"), quality=86)
        birds.append({"class": m["clsName"], "names": m["names"]})
    json.dump(birds, open(os.path.join(OUT, "birds.json"), "w", encoding="utf8"), ensure_ascii=False, indent=0)
    mv = json.load(open(os.path.join(work, "moves.json")))
    np.savez_compressed(os.path.join(OUT, "moves.npz"), **{k: np.asarray(v["frames"], np.float32) for k, v in mv["moves"].items()},
                        info=np.frombuffer(json.dumps({"keys": mv["keys"], "dur": {k: v["dur"] for k, v in mv["moves"].items()}, "acts": mv["acts"]}).encode(), np.uint8))
    for f in os.listdir(work):
        if f.startswith("snd_"):
            x = np.fromfile(os.path.join(work, f), np.float32)
            last = np.flatnonzero(np.abs(x) > .002)
            x = x[:last[-1]+400]
            with wave.open(os.path.join(OUT, "sounds", f[4:-4] + ".wav"), "wb") as w:
                w.setparams((1, 2, 32000, 0, "NONE", ""))
                w.writeframes((np.clip(x, -1, 1)*32767).astype("<i2").tobytes())


if __name__ == "__main__":
    (serve if sys.argv[1] == "serve" else pack)(sys.argv[2])
