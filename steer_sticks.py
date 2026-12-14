"""
steer_sticks.py - controller-stick steering for the Unitree Go2: Meta Quest 3 thumbsticks in, walking command out.

What it does
  Turns the two Touch controller thumbsticks into a Sport API Move command (x m/s forward,
  y m/s left, z rad/s left). One stick walks (up/down = forward/backward, left/right =
  sideways), the other turns. There is no button to hold: the sticks spring back to the
  centre, which brings the command back to zero. A dead zone ignores stick drift, a
  speed curve (expo) gives fine control near the centre, and the command speeds up
  gently and slows down faster.
  This file only does the maths. It opens no network connection and sends nothing, so any
  app can import it: go2_metaquest3_handheld.py (this repo), a race, or your own script.

Steering-module contract (same in steer_tilt.py of the gyro repo)
  NAME, INPUT     text: what the module is and what it reads
  MASTER          names of the master values below; override any of them per instance:
                  StickSteer(MAX_FWD_MPS=0.5)
  update(inp, dt) inp = dict(right=(x, y), left=(x, y)), raw WebXR Gamepad axes -1..1
                  (right = +x; up = -y on the Quest). Returns (target (x, y, z), events);
                  events is always empty here (no clutch).
  engaged         True while a stick is pushed beyond its dead zone
  ramp(dt)        moves the sent command toward the target at the acceleration limits; returns (x, y, z)
  stop()          command back to zero at once (call after StopMove or when a safety gate blocks)
  hud()           values for a display: walk stick, turn stick, command
  The app stays in charge of safety: modes, e-stop, dog state, dead-man, and when to send.

Inputs   : both thumbsticks' axes from the app (WebXR gamepads).
Outputs  : (x, y, z) for Sport API Move (1008); nothing is sent from here.
Requires : Python 3 standard library only.

Author: Emma L. D. Lieker, 2026-12-14, Version 1.0.0
"""
import math

# =============================================================================
# MASTER VALUES - edit these; everything below is derived from them.
# (Moved unchanged from go2_metaquest3_handheld.py; SWAP_STICKS True = user's choice 2026-12-11.)
# =============================================================================
SWAP_STICKS       = True        # True = LEFT stick walks, RIGHT stick turns | False = the other way round
STICK_UP_NEGATIVE = True        # Gamepad convention: stick pushed up = negative y. Flip if forward walks backward
STICK_DEADZONE    = 0.15        # stick deflection (0..1) ignored around the centre (drift)
SIDE_DEADZONE     = 0.30        # sideways ignored below this, so "straight ahead" doesn't drift sideways
STICK_EXPO        = 2.0         # speed curve: 1 = linear, 2 = quadratic (fine near the centre)
MAX_FWD_MPS       = 0.8         # forward m/s at full stick (gyro zone-4 maximum)
MAX_BACK_MPS      = 0.25        # backward m/s at full stick (camera can't see behind)
MAX_SIDE_MPS      = 0.3         # sideways m/s at full stick
MAX_YAW_RATE      = 1.2         # turn rad/s at full stick (max 1.5)
ACCEL_LIMIT       = 0.5         # m/s^2 when speeding up
DECEL_LIMIT       = 1.0         # m/s^2 when slowing down
YAW_ACCEL_LIMIT   = 2.0         # rad/s^2, both ways
# =============================================================================

NAME = "controller sticks"
INPUT = "Quest Touch thumbsticks (right and left x/y, -1..1)"
MASTER = ("SWAP_STICKS", "STICK_UP_NEGATIVE", "STICK_DEADZONE", "SIDE_DEADZONE", "STICK_EXPO",
          "MAX_FWD_MPS", "MAX_BACK_MPS", "MAX_SIDE_MPS", "MAX_YAW_RATE",
          "ACCEL_LIMIT", "DECEL_LIMIT", "YAW_ACCEL_LIMIT")


def ramp(cur, target, up, down, dt):
    """Move cur toward target: rate `up` when speeding up, `down` when slowing or reversing."""
    rate = up if (cur * target >= 0 and abs(target) > abs(cur)) else down
    return cur + max(-rate * dt, min(rate * dt, target - cur))


class StickSteer:
    """Thumbsticks -> Move command. One instance per headset. See the module docstring."""

    def __init__(self, **overrides):
        bad = set(overrides) - set(MASTER)
        if bad:
            raise ValueError(f"unknown steer_sticks value(s): {', '.join(sorted(bad))}")
        g = globals()
        self.c = {k: overrides.get(k, g[k]) for k in MASTER}
        self.walk, self.turn = (0.0, 0.0), 0.0
        self.target = (0.0, 0.0, 0.0)
        self.x = self.y = self.z = 0.0

    def shape(self, v, dead):
        """Stick value -1..1 -> -1..1: 0 inside the dead zone, then ((|v| - dead) / (1 - dead)) ** STICK_EXPO."""
        a = abs(v)
        if a <= dead:
            return 0.0
        return math.copysign(min(1.0, (a - dead) / (1.0 - dead)) ** self.c["STICK_EXPO"], v)

    def sticks_to_cmd(self, walk, turn):
        """walk = (x, y) of the walking stick, turn = x of the turning stick (raw -1..1, right = +x).
        Returns (x m/s forward, y m/s left, z rad/s left) for Sport Move."""
        c = self.c
        wx, wy = walk
        fwd_raw = -wy if c["STICK_UP_NEGATIVE"] else wy
        if math.hypot(wx, wy) <= c["STICK_DEADZONE"]:
            fwd = side = 0.0
        else:
            fwd, side = self.shape(fwd_raw, c["STICK_DEADZONE"]), self.shape(wx, c["SIDE_DEADZONE"])
        rot = self.shape(turn, c["STICK_DEADZONE"])
        x = fwd * (c["MAX_FWD_MPS"] if fwd > 0 else c["MAX_BACK_MPS"])
        y = -side * c["MAX_SIDE_MPS"]            # stick right -> walk right (Move y + = left)
        z = -rot * c["MAX_YAW_RATE"]             # stick right -> turn right (Move z + = left)
        return x, y, z

    # -- contract --
    def update(self, inp, dt):
        right = tuple(inp.get("right") or (0.0, 0.0))
        left = tuple(inp.get("left") or (0.0, 0.0))
        self.walk, self.turn = (left, right[0]) if self.c["SWAP_STICKS"] else (right, left[0])
        self.target = self.sticks_to_cmd(self.walk, self.turn)
        return self.target, []

    @property
    def engaged(self):
        return any(v != 0.0 for v in self.target)

    def ramp(self, dt):
        c = self.c
        tx, ty, tz = self.target
        self.x = ramp(self.x, tx, c["ACCEL_LIMIT"], c["DECEL_LIMIT"], dt)
        self.y = ramp(self.y, ty, c["ACCEL_LIMIT"], c["DECEL_LIMIT"], dt)
        self.z = ramp(self.z, tz, c["YAW_ACCEL_LIMIT"], c["YAW_ACCEL_LIMIT"], dt)
        return self.x, self.y, self.z

    def stop(self):
        self.x = self.y = self.z = 0.0

    def hud(self):
        return {"walk": list(self.walk), "turn": self.turn, "x": self.x, "y": self.y, "z": self.z}
