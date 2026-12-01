"""Control for the hand-5f tendon hand. Channels from plans/hand-5f/cable-map.md."""
import math
ARM_MM = 8.0          # cable moment arm per joint (plan req; finger CAD has 7.3)
FINGER_LIMITS = (85.0, 104.0, 69.0)   # knuckle, middle, tip (deg, from CAD sweeps)
THUMB_LIMITS = (59.0, 79.0)           # thumb knuckle, tip
SPREAD_MAX = 20.0; SWING_MAX = 45.0; ROT_MAX = 60.0
FINGERS = ("index", "middle", "ring", "little")
CH = {"index":0, "middle":1, "ring":2, "little":3, "thumb":4,
      "spread":5, "swing":6, "rotate":7}
DS_RANGE, MG_RANGE, DS_SPOOL = 270.0, 180.0, 7.6
SPREAD_RATIO = {"index":-1.0, "middle":0.0, "ring":0.595, "little":1.0}  # sign per CAD

def clamp(v, lo, hi): return max(lo, min(hi, v))

def travel_mm(total_joint_deg, arm=ARM_MM):
    return arm * math.radians(total_joint_deg)

def servo_deg_from_travel(mm, radius=DS_SPOOL):
    return math.degrees(mm / radius)

def curl_angles(frac, limits=FINGER_LIMITS):
    """One cable drives all joints; each joint moves in proportion to its limit
    (tip/middle = 69/104 ~ 0.66, matching the 2/3 human coupling)."""
    f = clamp(frac, 0.0, 1.0)
    return tuple(f * l for l in limits)

class SimPCA9685:
    """Stand-in for the board: stores the last 12-bit pulse per channel."""
    def __init__(self, freq=50): self.freq = freq; self.ticks = {}
    def set_pwm(self, ch, on, off):
        assert 0 <= ch < 16 and 0 <= off < 4096; self.ticks[ch] = off

class Hand:
    MIN_US, MAX_US = 500.0, 2500.0
    def __init__(self, pwm=None):
        self.pwm = pwm or SimPCA9685(); self.servo = {}
    def _write(self, name, deg, rng):
        deg = clamp(deg, 0.0, rng)
        us = self.MIN_US + (self.MAX_US - self.MIN_US) * deg / rng
        tick = int(round(us / (1e6 / self.pwm.freq) * 4096))
        self.pwm.set_pwm(CH[name], 0, tick); self.servo[name] = deg
        return deg
    def finger(self, name, frac):
        if name not in FINGERS: raise ValueError(name)
        total = sum(curl_angles(frac))
        return self._write(name, servo_deg_from_travel(travel_mm(total)), DS_RANGE)
    def thumb(self, curl=0.0, swing=0.0, rotate=0.0):
        total = sum(curl_angles(curl, THUMB_LIMITS))
        self._write("thumb", servo_deg_from_travel(travel_mm(total)), DS_RANGE)
        # swing/rotate: one pull cable + return spring; mapped linearly onto MG90S travel
        self._write("swing", clamp(swing,0,SWING_MAX)/SWING_MAX*MG_RANGE, MG_RANGE)
        self._write("rotate", clamp(rotate,0,ROT_MAX)/ROT_MAX*MG_RANGE, MG_RANGE)
    def spread(self, deg):
        d = clamp(deg, 0.0, SPREAD_MAX)
        bar = 1.71 * d / SPREAD_MAX          # mm bar pull (palm v9)
        line = 5.0 * bar                     # 5:1 lever
        return self._write("spread", servo_deg_from_travel(line, 3.0), MG_RANGE)
    def finger_spread_angles(self, deg):
        d = clamp(deg, 0.0, SPREAD_MAX)
        return {f: SPREAD_RATIO[f]*d for f in FINGERS}
    def open(self):
        for f in FINGERS: self.finger(f, 0.0)
        self.thumb(0, 0, 0); self.spread(0)
    def close(self):
        self.spread(0)                       # fingers together before fist
        for f in FINGERS: self.finger(f, 1.0)
        self.thumb(1.0, 45.0, 60.0)
    def pinch(self):
        self.open(); self.finger("index", 0.6); self.thumb(0.5, 40.0, 55.0)
