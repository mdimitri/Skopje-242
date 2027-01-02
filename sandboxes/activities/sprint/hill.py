"""Closed forest climb. X is distance uphill, Z is across the lanes, Y is up."""
from collections import deque
from math import cos, sin, sqrt

# From bumper to front/rear axle and stacks, stack height, half track (metres).
GEOMETRY = {
    95: (1.62, 5.56, 2.98, 4.26, 1.09),
    96: (.92, 5.20, 2.48, 3.80, 1.02),
    51: (1.58, 6.34, 2.66, 3.68, 1.00),
    49: (1.61, 5.33, 2.75, 3.50, 1.06),
}
STACK_Z = 1.32


def rise(x):
    return .10*x+.75*(1-cos(x/24))


def grade(x):
    return .10+sin(x/24)/32


def rough(x, z):
    # Mirror the two wheel tracks. Frost heaves, a sunken repair, then a raised lip.
    lane = abs(z)-2
    joint = (x+4.5) % 17-8.5
    rut = (x+6.5) % 31-15.5
    return (.027*sin(x*1.52+lane)+.035*sin(.64*x-lane*.52)
            +.012*sin(3.2*x+.6*lane)
            -.105*max(0., 1-(rut/1.26)**2-((lane-1.03)/.80)**2)**2
            +.074*max(0., 1-((joint+.43*lane)/.86)**2)**2)


def road(x, z):
    return rise(x)+rough(x, z)


def resistance(x):
    slope = grade(x)
    return 9.81*slope/sqrt(1+slope*slope)


class Spring:
    def __init__(self):
        self.value = self.speed = 0.

    def step(self, dt, target, frequency):
        self.speed += dt*frequency*(frequency*(target-self.value)-1.04*self.speed)
        self.value += dt*self.speed


class Ride:
    """Sprung offsets relative to the hill, so a steady climb doesn't sink the cab."""
    def __init__(self, kind, lane):
        self.front, self.rear, self.stack, self.height, self.track = GEOMETRY[kind]
        self.lane = lane
        self.heave, self.pitch, self.roll, self.twist = (Spring() for _ in range(4))
        self.time = 0.
        self.smoke = deque()
        self.next_puff = 0.
        self.pose = self.frame(0.)

    def frame(self, x):
        # Base height at the bumper, gradient, rear roll, change of roll towards cab.
        return (rise(x)+self.heave.value, grade(x)+self.pitch.value,
                self.roll.value-.24*self.twist.value, self.twist.value)

    def outlet(self, x, side):
        # Same deformation as the body vertex shader, pivot one metre above ground.
        y, pitch, roll, twist = self.pose
        roll += twist*min(1., (self.rear-self.stack)/(self.rear-self.front))
        z = side*STACK_Z
        h = self.height-1
        return (x-self.stack-pitch*h, y+self.height-pitch*self.stack+roll*z,
                self.lane+z-roll*h)

    def step(self, dt, x, speed, thrust, fuel):
        left, right = self.lane-self.track, self.lane+self.track
        fl, fr = rough(x-self.front, left), rough(x-self.front, right)
        rl, rr = rough(x-self.rear, left), rough(x-self.rear, right)
        wheelbase = self.rear-self.front
        pitch = .5*(fl+fr-rl-rr)/wheelbase
        self.heave.step(dt, .5*(fl+fr)+pitch*self.front+.017*thrust, 12.)
        self.pitch.step(dt, pitch+.005*thrust, 14.)
        self.roll.step(dt, (fr+rr-fl-rl)/(4*self.track), 13.)
        self.twist.step(dt, .018*thrust, 16.)
        self.pose = self.frame(x)
        self.time += dt
        while self.smoke and self.time-self.smoke[0][0] > 2.35:
            self.smoke.popleft()
        if fuel and self.time >= self.next_puff:
            self.next_puff = self.time+1/65
            for side in (-1, 1):
                self.smoke.append((self.time, *self.outlet(x, side), side, speed, fuel))
