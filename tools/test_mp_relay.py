"""No external services or devices: blocked STUN, MQTT-only start and two-way voice."""
import os, socket, sys, threading, time
import numpy as np
from natlab import servers
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import discovery, mp, mpprofile, voice

mp.net.ensure_firewall = lambda: None
ls = socket.socket()
ls.bind(("127.0.0.1", 0))
ls.listen()
threading.Thread(target=servers.serve, args=(ls,), daemon=True).start()
discovery.BROKERS = [ls.getsockname()]
blackhole = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
blackhole.bind(("127.0.0.1", 0))
discovery.STUN = [blackhole.getsockname()] * 3

def session(name):
    p = mpprofile.Profile("/nonexistent/p.json")
    p.uid = p.name = name
    s = mp.Session(p)
    s.voice = voice.Voice({"voice_on": True, "voice_mode": 2})
    s.voice.ins = object()
    return s

h, g = session("host"), session("guest")
tone = (.25 * np.sin(np.arange(voice.FRAME) * .24)).astype("f")

def pump(seconds, until, talk=False, players=(h, g)):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        for s in players:
            if talk:
                s.voice.mic_frame(tone, time.monotonic())
            s.update()
        if until():
            return
        time.sleep(.02)
    raise AssertionError((h.state, g.state, h._busy, g.error))

h.host()
other = session("other")
other.host(internet=False)
assert other.net.port != h.net.port
other.leave()
h._adv = float("inf")  # no LAN broadcast
g.mqtt = discovery.Board(["games/#"], g._on_game)
pump(8, lambda: h.gid in g.found)
game = g.found[h.gid]
assert not game["addr"] and game["rid"]
game.pop("laddr")
g.join(game)
pump(4, lambda: g.state == "lobby")
assert g.relayed
h.set_ready(True)
g.set_ready(True)
pump(3, h.all_ready)
h.start()
pump(3, lambda: g.state == "playing")
def heard():
    return all(pid in s.voice.jit and s.voice.jit[pid].recv > 35 for s, pid in [(h, g.pid), (g, 0)])

pump(4, heard, talk=True)
for s in (h, g):
    assert s.net.relay_msgs and max(np.abs(s.voice.mix(time.monotonic() + k * .02)).max() for k in range(12)) > .01
# Disconnect the broker mid-game. No new join or user input should be needed.
before = [h.voice.jit[g.pid].recv, g.voice.jit[0].recv]
with servers.lock:
    for c in list(servers.subs):
        c.shutdown(socket.SHUT_RDWR)
pump(8, lambda: h.voice.jit[g.pid].recv > before[0] + 25 and g.voice.jit[0].recv > before[1] + 25, talk=True)
assert g.state == h.state == "playing"
# A late guest sees a stale public address and has no LAN hint.
late = session("late")
late.mqtt = discovery.Board([], late._on_game)
discovery.stun_addr = lambda sock, timeout: blackhole.getsockname()
discovery.nat_kind = lambda sock, first: "cone"
late.join(dict(game, addr=list(blackhole.getsockname())))
pump(3, lambda: not late._busy and late.mqtt.connected)
notice = late._notice
late._notice -= 3
late.update()
assert late._notice > notice
late._t0 -= 7
pump(4, lambda: late.state == "playing", players=(h, g, late))
assert late.relayed
late.voice.ins = None
late.leave()
h.voice.ins = g.voice.ins = None
g.leave()
h.leave()
print("OK blocked UDP, relay discovery, join, ready, start and two-way audio before and after reconnect")
