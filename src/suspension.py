"""Per-vehicle spring-damper suspension for the player's currently entered vehicle.

Other vehicles on the road do not allocate or step a Suspension instance so
traffic simulation and rendering stay at full speed.
"""
from collections import namedtuple
import math

import vehicles

# (wn_z, zeta_z, wn_p, zeta_p, wn_r, zeta_r, squat, dive, roll_gain,
#  max_z_dn, max_z_up, max_p, max_r, bump_k, curb_k, land_k, lean_in)
Profile = namedtuple(
    "Profile",
    "wn_z zeta_z wn_p zeta_p wn_r zeta_r squat dive roll_gain "
    "max_z_dn max_z_up max_p max_r bump_k curb_k land_k lean_in",
)

# Style baselines: tuned for unmistakable, grounded weight transfer per class.
# Natural frequencies (wn_*) are in rad/s; zeta_* are damping ratios (< 1 gives a soft rebound).
_STYLE_BASE = {
    "mini":    (10.4, 0.36, 9.4, 0.38, 8.4, 0.36, 0.0082, 0.0046, 0.0115, 0.14, 0.11, 0.120, 0.165, 0.72, 0.95, 0.52, False),
    "hatch":   (9.8,  0.40, 9.0, 0.42, 8.4, 0.40, 0.0076, 0.0042, 0.0102, 0.14, 0.11, 0.115, 0.150, 0.70, 0.88, 0.48, False),
    "sedan":   (9.0,  0.38, 8.4, 0.40, 7.9, 0.38, 0.0078, 0.0043, 0.0105, 0.15, 0.12, 0.115, 0.155, 0.72, 0.85, 0.48, False),
    "taxi":    (8.8,  0.37, 8.2, 0.39, 7.7, 0.37, 0.0080, 0.0044, 0.0108, 0.15, 0.12, 0.115, 0.155, 0.72, 0.86, 0.48, False),
    "wagon":   (8.7,  0.40, 8.1, 0.42, 7.6, 0.39, 0.0078, 0.0044, 0.0108, 0.15, 0.12, 0.110, 0.155, 0.72, 0.85, 0.48, False),
    "limo":    (7.2,  0.35, 6.8, 0.37, 6.6, 0.36, 0.0085, 0.0048, 0.0112, 0.16, 0.12, 0.095, 0.150, 0.78, 0.75, 0.45, False),
    "suv":     (8.2,  0.37, 7.6, 0.39, 7.0, 0.35, 0.0092, 0.0052, 0.0130, 0.22, 0.17, 0.130, 0.185, 0.78, 0.92, 0.54, False),
    "van":     (8.0,  0.39, 7.6, 0.41, 6.6, 0.35, 0.0088, 0.0050, 0.0138, 0.18, 0.14, 0.115, 0.190, 0.76, 0.86, 0.50, False),
    "pickup":  (8.8,  0.43, 8.2, 0.44, 7.4, 0.39, 0.0084, 0.0048, 0.0118, 0.20, 0.16, 0.120, 0.170, 0.74, 0.90, 0.50, False),
    "bus":     (6.2,  0.37, 5.8, 0.39, 5.2, 0.34, 0.0075, 0.0044, 0.0145, 0.20, 0.15, 0.078, 0.175, 0.80, 0.72, 0.46, False),
    "truck":   (7.0,  0.45, 6.6, 0.47, 6.0, 0.42, 0.0068, 0.0042, 0.0115, 0.19, 0.14, 0.085, 0.150, 0.74, 0.78, 0.45, False),
    "tractor": (11.2, 0.50, 10.4, 0.52, 9.8, 0.54, 0.0045, 0.0030, 0.0060, 0.14, 0.11, 0.080, 0.095, 0.65, 1.05, 0.46, False),
    "apc":     (6.6,  0.50, 6.3, 0.52, 6.5, 0.54, 0.0055, 0.0038, 0.0068, 0.22, 0.16, 0.090, 0.105, 0.72, 0.72, 0.44, False),
    "bike":    (12.2, 0.46, 10.8, 0.48, 8.8, 0.56, 0.0072, 0.0048, 0.0280, 0.12, 0.09, 0.125, 0.420, 0.68, 1.00, 0.52, True),
}

_SPORTY_NAMES = frozenset((
    "BMW E36 Bavarka", "Tesla Elon", "Cayenne od Germanija",
    "Policiska Skoda", "BMW X5 Chorbadzija",
))
_PLUSH_NAMES = frozenset((
    "Pachuvka 2CV", "Renault 4 Katrca", "Zastava Yugo", "Zastava 101 Skala",
    "Zastava Koral", "Lada 1500", "Moskvich 412", "Wartburg 353",
    "Mercedes 124 Taksist", "Mercedes S Mafijash", "Svadbarska Limuzina",
))

_PROFILE_CACHE = {}


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def profile(kind, color=0):
    """Return a cached suspension Profile derived from vehicle class, dimensions, mass, and trim."""
    striped = vehicles.has_stripes(kind, color)
    key = (kind, striped)
    cached = _PROFILE_CACHE.get(key)
    if cached is not None:
        return cached

    style = vehicles.STYLE[kind]
    name = vehicles.IDS[kind]
    extra = vehicles.EXTRA[kind]
    L, W, y0, _belt, roof = vehicles.DIMS[kind]
    mass = vehicles.PERF[kind][4]
    ref_mass = vehicles._PERF_STYLE[style][4]

    (wn_z, zeta_z, wn_p, zeta_p, wn_r, zeta_r, squat, dive, roll_gain,
     max_z_dn, max_z_up, max_p, max_r, bump_k, curb_k, land_k, lean_in) = _STYLE_BASE.get(
        style, _STYLE_BASE["sedan"]
    )

    # Geometry: taller / narrower vehicles roll more; shorter / taller ones pitch more.
    cg_h = 0.42 * roof + 0.25 * (y0 if y0 > 0.05 else 0.35)
    roll_geom = _clamp((cg_h / max(0.5, W)) / 0.406, 0.72, 1.55)
    pitch_geom = _clamp((cg_h / max(1.2, L)) / 0.161, 0.55, 1.35)
    if not lean_in:
        roll_gain *= roll_geom
        squat *= pitch_geom
        dive *= pitch_geom

    # Mass relative to class baseline: heavier vehicles oscillate slower and feel weightier.
    mass_ratio = _clamp(mass / max(0.15, ref_mass), 0.72, 1.50)
    freq_mass = mass_ratio ** -0.18
    wn_z *= freq_mass
    wn_p *= freq_mass
    wn_r *= freq_mass

    # Top-heavy roof luggage (Gastarbajter / Shverc) increases body roll and softens roll frequency.
    if extra == "roofload":
        roll_gain *= 1.16
        wn_r *= 0.92
        zeta_r *= 0.94

    # Trim / character: sporty or lowered-striped cars are tauter; Balkan/French classics are extra plush.
    stiff = 1.0
    if kind in vehicles.SPORTY_KINDS or name in _SPORTY_NAMES:
        stiff *= 1.30
    if striped and style in vehicles.STRIPE_STYLES:
        stiff *= 1.18
    if stiff > 1.0:
        f = stiff ** 0.5
        wn_z *= f
        wn_p *= f
        wn_r *= f
        zeta_z = min(0.72, zeta_z * 1.12)
        zeta_p = min(0.72, zeta_p * 1.12)
        zeta_r = min(0.72, zeta_r * 1.14)
        squat /= stiff
        dive /= stiff
        roll_gain /= stiff
        max_z_dn *= 0.80
        max_z_up *= 0.85
    elif name in _PLUSH_NAMES:
        plush = 1.50 if name == "Pachuvka 2CV" else 1.24
        wn_z *= 0.86
        wn_p *= 0.86
        wn_r *= 0.84
        zeta_z *= 0.88
        zeta_p *= 0.88
        zeta_r *= 0.86
        squat *= plush
        dive *= plush
        roll_gain *= plush

    # Clearance guards: keep bumpers, sills, and floor from clipping into the road.
    clearance = 0.26 if lean_in else max(0.20, y0 - (vehicles.STRIPED_DROP if striped else 0.0))
    max_z_dn = min(max_z_dn, 0.48 * clearance)
    max_z_up = min(max_z_up, 0.38 * clearance)
    max_p = min(max_p, math.atan2(0.75 * clearance, max(0.8, L * 0.45)))
    if not lean_in:
        roll_gain *= 0.70
        max_r = min(max_r * 0.70, math.atan2(0.82 * clearance, max(0.4, W * 0.48)))

    prof = Profile(
        wn_z, zeta_z, wn_p, zeta_p, wn_r, zeta_r, squat, dive, roll_gain,
        max_z_dn, max_z_up, max_p, max_r, bump_k, curb_k, land_k, lean_in,
    )
    _PROFILE_CACHE[key] = prof
    return prof


class Suspension:
    """3-DOF sprung chassis state (heave z, pitch p, roll r) relative to the wheel/road plane."""

    __slots__ = ("kind", "color", "prof", "z", "vz", "p", "vp", "r", "vr", "prev_gz", "r_cmd", "steer_spd")

    def __init__(self, kind, color=0, gz=None):
        self.kind = kind
        self.color = color
        self.prof = profile(kind, color)
        self.z = 0.0
        self.vz = 0.0
        self.p = 0.0
        self.vp = 0.0
        self.r = 0.0
        self.vr = 0.0
        self.prev_gz = gz
        self.r_cmd = 0.0
        self.steer_spd = 0.0

    def step(self, dt, a_lon, a_lat, gz, road_pitch, vf, air=False, landing_imp=0.0, curb_hits=0, speed=0.0,
             steer_rate=None):
        """Advance heave, pitch, and roll springs by `dt` seconds."""
        if dt <= 0.0:
            return
        dt = min(dt, 0.05)
        pr = self.prof

        # Road height discontinuities (curbs, sharp crests/dips) relative to steady slope travel.
        if gz is not None:
            if self.prev_gz is not None and not air:
                d_gz = gz - self.prev_gz
                if abs(d_gz) < 1.5:
                    bump = d_gz - vf * math.sin(road_pitch) * dt
                    if abs(bump) > 0.002:
                        self.z = _clamp(self.z - pr.bump_k * bump, -pr.max_z_dn, pr.max_z_up)
                        self.vz -= pr.bump_k * 2.2 * bump
            self.prev_gz = gz

        # Per-corner curb climb impulses (bits: 0=FR, 1=FL, 2=RR, 3=RL).
        if curb_hits and not air:
            k = pr.curb_k * min(1.6, 0.35 + speed * 0.10)
            if curb_hits & 1:  # front-right
                self.vz -= k * 0.55
                self.vp += k * 0.90
                if not pr.lean_in:
                    self.vr -= k * 0.77
            if curb_hits & 2:  # front-left
                self.vz -= k * 0.55
                self.vp += k * 0.90
                if not pr.lean_in:
                    self.vr += k * 0.77
            if curb_hits & 4:  # rear-right
                self.vz -= k * 0.50
                self.vp -= k * 0.80
                if not pr.lean_in:
                    self.vr -= k * 0.70
            if curb_hits & 8:  # rear-left
                self.vz -= k * 0.50
                self.vp -= k * 0.80
                if not pr.lean_in:
                    self.vr += k * 0.70

        # Landing compression when returning to the ground from air.
        if landing_imp > 0.25:
            imp = min(3.2, landing_imp * pr.land_k)
            self.vz -= imp
            self.vp -= min(0.75, imp * 0.14)

        if air:
            z_tgt = pr.max_z_up * 0.45
            p_tgt = 0.0
            r_tgt = 0.0
            self.r_cmd *= math.exp(-6.0 * dt)
            self.steer_spd *= math.exp(-7.0 * dt)
        else:
            # Longitudinal squat (a_lon > 0 -> nose up) / dive (a_lon < 0 -> nose down).
            gain_p = pr.squat if a_lon >= 0.0 else pr.dive
            p_tgt = pr.max_p * math.tanh((gain_p * a_lon) / max(1e-4, pr.max_p))
            # Lateral body roll: 4-wheelers roll outward (-sign), bikes lean inward (+sign).
            sign_r = 1.0 if pr.lean_in else -1.0
            r_raw = sign_r * pr.max_r * math.tanh((pr.roll_gain * a_lat) / max(1e-4, pr.max_r))
            if pr.lean_in:
                r_tgt = r_raw
            elif steer_rate is not None:
                # Sway scales relative to steering wheel rotation speed and ramps smoothly
                # so initial turn-in does not snap or over-sway abruptly.
                self.steer_spd += (abs(steer_rate) - self.steer_spd) * (1.0 - math.exp(-7.0 * dt))
                sway_k = 0.35 + 0.65 * min(1.0, self.steer_spd / 2.2)
                self.r_cmd += (r_raw * sway_k - self.r_cmd) * (1.0 - math.exp(-4.2 * dt))
                r_tgt = self.r_cmd
            else:
                self.r_cmd += (r_raw - self.r_cmd) * (1.0 - math.exp(-6.0 * dt))
                r_tgt = self.r_cmd
            # Subtle weight-transfer compression under heavy braking / cornering.
            z_tgt = -min(pr.max_z_dn * 0.18, (abs(p_tgt) * 0.12 + abs(r_tgt) * 0.08))

        # Semi-implicit Euler on the three damped harmonic oscillators.
        az = pr.wn_z * pr.wn_z * (z_tgt - self.z) - 2.0 * pr.zeta_z * pr.wn_z * self.vz
        self.vz += az * dt
        self.z += self.vz * dt
        if self.z < -pr.max_z_dn:
            self.z = -pr.max_z_dn
            if self.vz < 0.0:
                self.vz *= -0.15
        elif self.z > pr.max_z_up:
            self.z = pr.max_z_up
            if self.vz > 0.0:
                self.vz *= -0.15

        ap = pr.wn_p * pr.wn_p * (p_tgt - self.p) - 2.0 * pr.zeta_p * pr.wn_p * self.vp
        self.vp += ap * dt
        self.p += self.vp * dt
        if self.p < -pr.max_p:
            self.p = -pr.max_p
            if self.vp < 0.0:
                self.vp *= -0.15
        elif self.p > pr.max_p:
            self.p = pr.max_p
            if self.vp > 0.0:
                self.vp *= -0.15

        ar = pr.wn_r * pr.wn_r * (r_tgt - self.r) - 2.0 * pr.zeta_r * pr.wn_r * self.vr
        self.vr += ar * dt
        self.r += self.vr * dt
        if self.r < -pr.max_r:
            self.r = -pr.max_r
            if self.vr < 0.0:
                self.vr *= -0.15
        elif self.r > pr.max_r:
            self.r = pr.max_r
            if self.vr > 0.0:
                self.vr *= -0.15
