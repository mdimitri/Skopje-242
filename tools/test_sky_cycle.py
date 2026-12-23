"""Solar limb, flare visibility, automatic lighting and lunar motion regressions."""
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
import cockpit
import foothills
import mpgame
import sunshadow as sky
from clock import GameClock


def visible(hour):
    direction, el = sky.sun_at(hour)
    az = math.atan2(direction[0], -direction[2])
    # Scan all panorama columns within the shader's .99985 disc cutoff.
    for i in range(-46, 47):
        a = az + i*math.tau/len(sky.RIDGE)
        edge = el - sky.ridge_clearance((math.sin(a), 0., -math.cos(a)), el, 0.)
        if edge < el or math.sin(edge)*math.sin(el)+math.cos(edge)*math.cos(el)*math.cos(a-az) > .99985:
            return True
    return False


def check():
    cars = [SimpleNamespace(uid=i) for i in range(100)]
    for hour, sign in ((sky.SUNRISE,-1), (sky.SUNSET,1)):
        assert visible(hour-sign/360) and not visible(hour+sign/360)
        for day in range(30):
            times = [hour+sign*m/60 for m in range(-1,22)]
            counts = [sum(sky.automatic_headlights(t,c,day) for c in cars) for t in times]
            assert counts == sorted(counts) and counts[2] == 0 and counts[-1] == len(cars)
            assert len(set(counts)) > 10
            lamps = [sky.street_lights(t,day) for t in times]
            offset = 10 if sign == 1 else 0
            assert lamps == sorted(lamps) and lamps[17-offset]
            start = hour + sign*(5 + 10*sky._delay(hour,day,0) - offset)/60
            assert not sky.street_lights(start-sign/3600,day)
            assert sky.street_lights(start+sign/3600,day)
        camera = SimpleNamespace(position=SimpleNamespace(y=0.))
        lens = cockpit.Cockpit.__new__(cockpit.Cockpit)
        lens._flare_vis = 1.
        assert lens.sun(camera,None,hour,None,640,360) is None
        assert lens._flare_vis == 0 and lens._flare_last is None

    axis = np.arange(-16000.,16001.,80.)
    h = np.zeros((len(axis),len(axis)))
    terrain = SimpleNamespace(sky_terrain=(axis,axis,h))
    eye = SimpleNamespace(x=0.,y=2.,z=0.)
    assert not foothills.blocks_sun(terrain,eye,1.,.1,0.,False)
    h[:,250] = 360.
    assert foothills.blocks_sun(terrain,eye,1.,.1,0.,False)
    assert not foothills.blocks_sun(terrain,eye,1.,.1,0.,True)

    clock = GameClock(23.5)
    clock.update(clock.SECONDS_PER_HOUR)
    assert (clock.day,clock.hour) == (1,.5)
    clock.shift(-49)
    assert (clock.day,clock.hour) == (-2,23.5)
    guest = SimpleNamespace(host=False, world_tick=0, sim=SimpleNamespace(clock=clock))
    packet = mpgame.HDR.pack(mpgame.K_WORLD, 1, 1, 0, mpgame.ALL) + mpgame.WORLD.pack(23.5, 28)
    mpgame.Game._rx(guest, None, packet)
    assert (clock.day,clock.hour) == (28,23.5)
    np.testing.assert_allclose(sky.moon_at(24,0)[0],sky.moon_at(0,1)[0])
    assert sky.moon_key(0,0)[1] == 2 and sky.moon_key(13,0)[1] == 0
    assert sky.moon_key(0,15)[1] == 0
    assert 0.9 < sky.moon_key(4,7)[1] < 1.1
    assert sky.moon_strength_at(1.,1.) < sky.moon_strength_at(1.,0.)
    for day in range(31):
        for hour in range(24):
            moon, fraction = sky.moon_at(hour,day)
            sun, el = sky.sun_at(hour)
            sun[[0,2]] *= math.cos(el)/math.hypot(sun[0],sun[2])
            sun[1] = math.sin(el)
            assert abs(np.linalg.norm(moon)-1.) < 1e-10
            assert abs(fraction-(1.-sun@moon)/2) < 1e-10
    for phase, expected in enumerate((1.,.5,0.,.5,1.)):
        assert abs(sky.moon_at(0,phase*29.53059/4)[1]-expected) < .003
    print("PASS skyline, flare, lighting schedules, clock rollover and lunar cycle")


if __name__ == "__main__":
    check()
