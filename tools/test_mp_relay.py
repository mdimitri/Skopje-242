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
assert all(s.hud_link()[1] == mp.RELAY for s in (h, g))
assert h.link_info()[1][g.pid][2] == g.link_info()[1][0][2] == mp.RELAY
assert h.link_info()[1][g.pid][1] == g.link_info()[1][0][1] != ""
published = []
publish = g.mqtt.publish_raw
def capture(topic, data):
    published.append(data)
    publish(topic, data)

g.mqtt.publish_raw = capture
g.send_chat("private-chat-marker")
pump(3, lambda: h.chat and h.chat[-1][1] == "private-chat-marker")
assert published and all(b"private-chat-marker" not in data for data in published)
g.mqtt.publish_raw = publish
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

# A direct Internet game loses UDP first one way, then both ways, then recovers.
discovery.stun_addr = lambda sock, timeout: ("127.0.0.1", sock.getsockname()[1])
h, g = session("direct-host"), session("direct-guest")
pair = (h, g)
h.host()
h._adv = float("inf")
g.mqtt = discovery.Board([], g._on_game)
pump(3, lambda: not h._busy and g.mqtt.connected and h.mqtt.connected, players=pair)
game = h._info()
game.pop("laddr")
g.join(game)
pump(3, lambda: g.state == "lobby", players=pair)
h.set_ready(True)
g.set_ready(True)
pump(3, h.all_ready, players=pair)
h.start()
pump(3, lambda: g.state == "playing", players=pair)
addresses = (h.players[g.pid]["addr"], g._target)
assert all(a[0] != "mqtt" for a in addresses)
for s, addr in zip(pair, addresses):
    peer = s.net.peers[addr]
    assert s.hud_link()[1] == mp.DIRECT
    assert next(iter(s.link_info()[1].values()))[2] == mp.DIRECT
    saved = peer.last_rx
    peer.last_rx -= 4
    assert s.hud_link() == (None, mp.RECONNECTING)
    peer.last_rx = saved

class Gate:
    blocked = False

    def __init__(self, sock):
        self.sock = sock

    def sendto(self, data, addr):
        return len(data) if self.blocked else self.sock.sendto(data, addr)

    def recvfrom(self, size):
        return self.sock.recvfrom(size)

for s in pair:
    s.net.sock = Gate(s.net.sock)
last = {}
seen = set()
mirrored = set()
start = time.monotonic()
frame = 0
while time.monotonic() - start < 3:
    elapsed = time.monotonic() - start
    h.net.sock.blocked = .5 <= elapsed < 2
    g.net.sock.blocked = 1 <= elapsed < 2
    for i, s in enumerate(pair):
        s.voice.mic_frame(tone, time.monotonic())
        s.net.send_unrel(addresses[i], str(frame).encode())
        if s.hud_link()[1] == mp.RELAY:
            mirrored.add(i)
        for kind, addr, body in s.update():
            if kind in ("voice", "unrel"):
                assert addr == addresses[i] and (i, kind, body) not in seen
                seen.add((i, kind, body))
                last[i, kind] = elapsed
        if elapsed > .45:
            for kind in ("voice", "unrel"):
                assert elapsed - last[i, kind] < .45, (elapsed, i, kind, last)
    frame += 1
    time.sleep(.02)
assert mirrored == {0, 1}
for s in pair:
    assert s.state == "playing" and s.net.relay_msgs and not s._mirroring(time.monotonic())
    assert s.hud_link()[1] == mp.DIRECT
    s.net.sock = s.net.sock.sock
    s.voice.ins = None
g.leave()
h.leave()
print("OK one-way and two-way UDP outages, no duplicate gameplay or voice, direct path restored")
