"""
go2_metaquest3_handheld.py - steer the Unitree Go2 Air with the Meta Quest 3 CONTROLLER STICKS,
while you watch the dog's live front camera in the headset.

How it works
  1. This script (on the Mac) receives the dog's front camera over Wi-Fi
     (unitree_webrtc_connect), or a local camera for testing (CAMERA_SOURCE).
  2. It serves a web page. In the Quest browser the page shows the video on a panel
     (passthrough around it) with two stick gauges. The page reads both controller sticks
     (WebXR Gamepads: thumbstick = axes[2] / axes[3], w3.org/TR/webxr-gamepads-module-1/)
     and sends them ~INPUT_SEND_HZ times per second over a WebSocket.
  3. This script decides everything (safety, modes, when to send) and sends Move commands.
     The stick maths (dead zones, speed curve, ramp) is in steer_sticks.py, an importable
     module with its own master values: other apps (e.g. a race) can use it.

Steering (no button to hold: the sticks spring back to the centre, which stops the dog)
  LEFT stick up / down      = walk forward / backward
  LEFT stick left / right   = walk sideways left / right
  RIGHT stick left / right  = rotate left / right        (SWAP_STICKS = False swaps the hands)
  Only the thumbsticks steer (WebXR axes 2 / 3); triggers and grips never do.
  - Inside STICK_DEADZONE nothing moves (hides stick drift). Sideways needs more than
    SIDE_DEADZONE, so pushing "straight ahead" doesn't drift sideways.
  - Speed = (stick beyond the dead zone) ** STICK_EXPO x the maximum (MAX_FWD_MPS ...):
    STICK_EXPO 2 gives fine control near the centre, 1 is linear.
  - Speeding up is limited to ACCEL_LIMIT, slowing down to DECEL_LIMIT.
  - All sticks back in the dead zone = StopMove at once. So does: no stick message for
    INPUT_LOST_STOP_S (controllers asleep, page closed, Wi-Fi drop), leaving move mode, or key 0.
  - Dog sitting or prone (read from the dog's sportmodestate) + stick pushed -> Reset /
    Stand up (L2+X) first, wait its measured finish time, then move.
    Damping (mode 7) is NOT auto-reset: press 1 on the Mac.

Trigger (either hand): a press recentres the screen in front of you (room-fixed screen).
Right A = 1st <-> 3rd person (twin only; the chase cam becomes the main view).
Right B quick press = Sit <-> Stand up; hold RESET_HOLD_S = StopMove + Reset / Stand up (L2+X).
  Blocked after Damping (key 0): Mac key 1 only.
Left X quick = inset on -> see-through -> off; hold TELEPORT_HOLD_S = twin only: StopMove + dog back
  to its start (Mac key t).
Left Y quick = screen room-fixed <-> head-centred; hold HINT_HOLD_S = twin only: maze way-out hint
  on/off (Mac key g; twin v1.10.0+).
Stick clicks and grips: unused (a click while driving can't trigger anything).

Modes (as in the action menu); the start mode is approved in the terminal with 'yes'
  stationary : nothing moves from the sticks (this script has no in-place actions).
  move       : the sticks WALK and TURN the dog.
  risky      : none in this script. Flips, handstand and two-leg moves are in
               go2_keyboard.py (locked by ALLOW_RISKY there).
  freeze     : NO body motion.

Inset window (top-right of the video; INSET_ON)
  twin    : third-person chase camera of the simulated dog (CHASE_TOPIC).
  real dog: a transparent hole in the panel: the Quest passthrough shows through it.
            (Web pages get no camera pixels on Quest; Meta: "There is no way to get to the
            pixels of the passthrough content", developers.meta.com/horizon/documentation/web/webxr-mixed-reality/)

Mac preview: the script opens http(s)://localhost:PORT/?mirror=1 in the Mac browser. It draws the
SAME page as the headset (video, stick gauges, inset, header), watch-only; Mac keys work there.

Keys on the Mac (mirror tab focused; keys send even in DRY_RUN)
  0 = DAMPING (L2+B, soft e-stop; stick steering stays blocked until 1)
  1 = Reset / Stand up from a fall (L2+X)
  v = inset on / see-through / off (left X)     h = screen room-fixed / head-centred (left Y)
  s = Sit / Stand up toggle (quick right B)     c = 1st / 3rd person, twin only (right A)
  t = teleport to start, twin only (hold left X)   g = maze hint on/off, twin only (hold left Y)
  m = pick next mode, then y to approve         q / Esc = quit
Desktop test (page opened without ?mirror on the Mac, no headset): arrow up/down = walk,
  arrow left/right = rotate, Shift + left/right = sideways; or hold the mouse and drag
  (up/down = walk, left/right = rotate, Shift = sideways).

Quest link (QUEST_LINK; "both" runs the two at the same time)
  USB cable : Quest in developer mode, Android platform tools on the Mac
              (brew install android-platform-tools). The script runs 'adb reverse';
              open http://localhost:SERVER_PORT in the Quest browser (localhost counts as secure).
  Wi-Fi     : https://<Mac IP>:WIFI_PORT with a self-signed certificate (made once with openssl).
              Accept the browser warning once (Advanced -> Proceed), then "Enter headset view".
              Mac, Quest and dog on the same Wi-Fi; the router (e.g. pocket Wi-Fi) must NOT
              isolate clients ("privacy separator" / "AP isolation" off). Allow incoming
              connections for Python if the macOS firewall asks.

Digital twin: ./run_with_twin.sh (sets GO2_TWIN=1 -> TWIN_PRESET below, twin shim on PYTHONPATH).

Safety: clear area, nobody near the dog, physical remote in hand (L2+B = soft stop),
keyboard 0 on the Mac. Unitree app closed (one WebRTC client at a time).
The video lags (a few hundred ms, not measured). Watching a turning video while your body
stands still can cause motion sickness: stop at the first sign of discomfort.

Requires: pip install unitree_webrtc_connect aiohttp opencv-python numpy
Run:      python3 go2_metaquest3_handheld.py

v1.3.0 (2026-12-08): race hook. Started by go2_race_metaquest3.py (env GO2_RACE), the script
  takes the race's ports / twin address / performance values, adds the race display to its
  page and locks steering during the countdown (race_link.py, race_hud.js in the race repo).
  Started by hand it works exactly as before. CAMERA_SOURCE None = no camera (twin 3rd person).
v1.3.3 (2026-12-11): Windows-ready: Ctrl+Break (sent by the race on Windows) stops cleanly like Ctrl+C;
  Wi-Fi certificate without openssl ('cryptography' package).
v1.4.0 (2026-12-11): sticks swapped (LEFT walks, RIGHT turns); trigger values logged with the sticks;
  race: X-hold teleport blocked between GO and the finish, the race turns trigger re-centre off.
v1.4.1 (2026-12-11): status line says "trigger = recentre" only when RECENTER_ON_TRIGGER is on.
v1.5.0 (2026-12-14): stick maths and its master values moved to steer_sticks.py (StickSteer);
  behaviour unchanged (same commands on 4000 random ticks). Edit stick values there.
v1.6.0 (2026-12-17): trigger recentre fixed: the page reads the trigger from the controller
  (Gamepad button 0, plus the 'selectstart' event), the Mac decides and bumps the recentre; in the
  race it works between GO and the finish (the race turns RECENTER_ON_TRIGGER off for READY).
Author: Emma L. D. Lieker, 2026-12-07 (1.4.0, 1.4.1: 2026-12-11, 1.5.0: 2026-12-14, 1.6.0: 2026-12-17), Version 1.6.0
"""

# =============================================================================
# MASTER VALUES  (edit only this block)
# =============================================================================
CONN_METHOD    = "LocalSTA"     # "LocalSTA" (dog on your Wi-Fi) or "LocalAP" (Mac on the dog's own Wi-Fi)
ROBOT_IP       = None           # None = auto-discover; or "192.168.x.y"
SERIAL_NUMBER  = None           # optional, if several robots are on the network
DISCOVERY_S    = 3
CAMERA_SOURCE  = 0              # "dog" = the dog's front camera; 0 = laptop camera; 1, 2... = other cameras
ROBOT_CONNECT  = False          # False = test with a local camera, no robot (nothing is sent)
DRY_RUN        = False          # True = sticks send nothing (keys 0/1 and StopMove still send)
DEFAULT_MODE   = "stationary"   # "stationary" | "move" | "freeze"
CONFIRM_WINDOW_S = 5.0          # time to press y after m (mode changes)

QUEST_LINK     = "both"         # "usb" (adb reverse, http) | "wifi" (self-signed https) | "both"
SERVER_PORT    = 8445           # USB: http://localhost:8445 (gaze 8443, gyro 8444 can run side by side)
WIFI_PORT      = 8446           # Wi-Fi: https://<Mac IP>:8446
VIDEO_WIDTH    = 1024           # px; frames are scaled to this width before JPEG
JPEG_QUALITY   = 70             # 0..100
VIDEO_MAX_FPS  = 20             # cap on frames sent to the headset (dog camera gives ~14)

VIDEO_ANCHOR   = "world"        # "world" = panel fixed in the room | "head" = panel follows your head
PANEL_DISTANCE_M = 1.5          # video panel distance in front of you
PANEL_HFOV_DEG = 60             # how wide the panel looks (user 2026-12-07: smaller again; was 100; camera sees ~78 deg)
RECENTER_ON_TRIGGER = True      # trigger press (either hand) = room-fixed screen jumps in front of you
INPUT_SEND_HZ  = 30             # stick messages per second from the headset
INSET_ON       = True           # inset window on at start
INSET_CORNER   = "top-right"    # "top-right" | "top-left"
INSET_WIDTH_FRAC = 0.30         # inset width as a fraction of the video width (16:9)
PEEK_ALPHA     = 0.15           # video opacity in "see-through" (room visible through it, passthrough only)
# Controller buttons (xr-standard indices: 0 = trigger, 3 = stick click, 4 = A / X, 5 = B / Y)
BTN_VIEW       = 4              # right A : 1st person <-> 3rd person (twin only; Mac key c)
BTN_B          = 5              # right B : quick press = Sit <-> Stand up (Mac key s); hold = Reset
RESET_HOLD_S   = 0.5            # hold B this long -> Reset / Stand up (L2+X)
TELEPORT_HOLD_S = 0.5           # hold left X this long -> twin only: dog back to its start (quick X = inset)
BTN_INSET      = 4              # left X  : quick = inset on / see-through / off (Mac key v); hold = teleport
BTN_ANCHOR     = 5              # left Y  : quick = screen room-fixed <-> head-centred (Mac key h); hold = maze hint
HINT_HOLD_S    = 0.5            # hold left Y this long -> twin only: maze way-out hint on/off (rt/twin/cmd "hint")
MAIN_VIEW      = "first"        # "first" = dog camera big, chase cam in inset | "third" = swapped (twin only)
VIEW_TOGGLE_KEY = "c"           # Mac key for 1st <-> 3rd person
ANCHOR_TOGGLE_KEY = "h"         # Mac key: screen room-fixed <-> head-centred
SIT_KEY        = "s"            # Mac key: Sit <-> Stand up
INSET_TOGGLE_KEY = "v"          # Mac key: inset on / see-through / off
TWIN_CMD_TOPIC = "rt/twin/cmd"  # twin only: X hold sends {"cmd": "reset"} = teleport to start, standing
TELEPORT_KEY   = "t"            # Mac key: teleport to start (twin only)
HINT_KEY       = "g"            # Mac key: maze hint on/off (twin only; needs twin v1.10.0+)
CHASE_TOPIC    = "rt/twin/chase_cam"   # twin only: third-person camera, JPEG base64 in data["jpg"]

# Sticks -> speed: SWAP_STICKS, dead zones, speed curve, max speeds and acceleration are the
# master values at the top of steer_sticks.py (next to this script). Edit them there.
MOVE_SEND_HZ   = 10             # Move commands per second
INPUT_LOST_STOP_S = 0.3         # no stick message this long -> StopMove (dead-man)

AUTO_RESET_WHEN_DOWN = True     # dog sitting / prone + stick pushed -> Reset (L2+X) first, then move
DOWN_MODES     = {10: "sitting", 6: "prone (locking posture)"}   # sportmodestate mode -> text (user's dog 2026-12-03)
DAMPING_MODES  = {7: "damping"} # never auto-reset from these: press 1
WAIT_MODES     = {8: "standing up"}   # dog busy recovering: steering waits until it leaves this mode
STATE_STALE_S  = 1.0            # robot connected but no sportmodestate this long -> steering blocked

# Seconds from the START of the press until the dog stopped moving
# (Go2 Air, 2026-12-03, 20 Hz sportmodestate; same values as go2_keyboard.py / go2_metaquest3_gyro.py).
MEASURED_FINISH_S = {"Soft emergency stop": 1.5, "Reset / Stand up from a fall": 1.2, "Sit Down": 1.2}
COOLDOWN_S     = 0.5            # safety margin after an action has finished
ESTOP_KEY      = "0"            # Mac key -> Damping (L2+B), every mode, even DRY_RUN
RESET_KEY      = "1"            # Mac key -> Reset / Stand up (L2+X)

PRESS_S        = 0.5            # button press duration
SEND_HZ        = 20             # virtual-remote frames per second (real remote ~20 Hz)
NEUTRAL_LEAD_S = 0.3            # neutral frames before an action
NEUTRAL_TAIL_S = 0.5            # neutral frames after an action
OPEN_MIRROR    = True           # open the Mac preview tab (exact headset page) at start
DESKTOP_STICK  = 0.6            # desktop test: arrow keys = this stick deflection
DESKTOP_RANGE_PX = 200          # desktop test: mouse drag this far = full stick
LOG_DIR        = "logs"         # relative = next to this script

TWIN_PRESET    = {              # applied only when started via run_with_twin.sh (GO2_TWIN=1)
    "ROBOT_CONNECT": True, "CAMERA_SOURCE": "dog", "DRY_RUN": False, "CONN_METHOD": "LocalSTA",
}
# =============================================================================

import os
import ssl
import sys
import csv
import json
import math
import time
import shutil
import socket
import base64
import asyncio
import logging
import threading
import signal
import subprocess
import webbrowser
from datetime import datetime

import cv2
from aiohttp import web, WSMsgType

if hasattr(signal, "SIGBREAK"):   # Windows: the race stops this script with Ctrl+Break = same clean stop as Ctrl+C
    signal.signal(signal.SIGBREAK, signal.default_int_handler)

# ---- Steering module: its master values become this script's globals --------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steer_sticks
globals().update({_k: getattr(steer_sticks, _k) for _k in steer_sticks.MASTER})

# ---- Twin preset (before anything is derived) --------------------------------
_TWIN = os.environ.get("GO2_TWIN") == "1"
if _TWIN:
    import unitree_webrtc_connect as _u
    if "twin_shim" not in (getattr(_u, "__file__", "") or ""):
        sys.exit("GO2_TWIN=1 but the REAL unitree_webrtc_connect was loaded. Use run_with_twin.sh.")
    globals().update(TWIN_PRESET)

# ---- Race hook: only when go2_race_metaquest3.py started this script (env GO2_RACE) ----
def _race_hook():
    """The race's settings (ports, twin address, performance) + its display; None = no race."""
    if not os.environ.get("GO2_RACE"):
        return None
    sys.path.insert(0, os.environ.get("GO2_RACE_DIR", ""))
    import race_link
    return race_link.load(globals())


_RACE = _race_hook()

# ---- Derived values ---------------------------------------------------------
logging.basicConfig(level=logging.FATAL)
_HERE      = os.path.dirname(os.path.abspath(__file__))
_LOG_DIR   = LOG_DIR if os.path.isabs(LOG_DIR) else os.path.join(_HERE, LOG_DIR)
_LOG_PATH  = os.path.join(_LOG_DIR, f"go2_metaquest3_handheld_{datetime.now():%Y%m%d_%H%M%S}.csv")
_CERT_DIR  = os.path.join(_HERE, "certs")
_TOPIC_WC  = "rt/wirelesscontroller"
_TOPIC_SPORT = "rt/api/sport/request"   # Sport API: Move 1008, StopMove 1003
_TOPIC_STATE = "rt/lf/sportmodestate"   # body state ~20 Hz (mode: 10 sit, 6 prone, 7 damping)
_MODES     = ["freeze", "stationary", "move"]          # increasing permission
_MODE_CYCLE = ["stationary", "move", "freeze"]         # order offered by key m
_MODE_TEXT = {
    "stationary": "Stick steering is OFF (this script has no in-place actions).",
    "move":       "The sticks WALK and TURN the dog. Large clear area only.",
    "freeze":     "NO body motion. Stick steering is blocked.",
}
_KEYS_BITMAP = ["R1", "L1", "Start", "Select", "R2", "L2", "F1", "F2",
                "A", "B", "X", "Y", "Up", "Right", "Down", "Left"]  # bits 0..15
_ESTOP = ("Soft emergency stop", ["L2", "B"])
_RESET = ("Reset / Stand up from a fall", ["L2", "X"])
_SIT   = ("Sit Down", ["R1", "B"])
_NEUTRAL   = {"lx": 0.0, "ly": 0.0, "rx": 0.0, "ry": 0.0, "keys": 0}
_DT        = 1.0 / SEND_HZ
_CONTROL_HZ = 2 * MOVE_SEND_HZ                          # control loop rate
_PANEL_W_M = 2 * PANEL_DISTANCE_M * math.tan(math.radians(PANEL_HFOV_DEG) / 2)
_INSET_CYCLE = ["on", "peek", "off"]
_USB  = QUEST_LINK in ("usb", "both")
_WIFI = QUEST_LINK in ("wifi", "both")
_LOCAL_URL = (f"http://localhost:{SERVER_PORT}" if _USB else f"https://localhost:{WIFI_PORT}")

if not 0 < MAX_YAW_RATE <= 1.5:
    sys.exit("MAX_YAW_RATE must be between 0 and 1.5 rad/s")
if not all(0 < v <= 1.0 for v in (MAX_FWD_MPS, MAX_BACK_MPS, MAX_SIDE_MPS)):
    sys.exit("MAX_FWD_MPS / MAX_BACK_MPS / MAX_SIDE_MPS must be between 0 and 1.0 m/s")
if not (0 <= STICK_DEADZONE < 1 and 0 <= SIDE_DEADZONE < 1 and STICK_EXPO >= 1):
    sys.exit("Need 0 <= STICK_DEADZONE, SIDE_DEADZONE < 1 and STICK_EXPO >= 1")
if not (ACCEL_LIMIT > 0 and DECEL_LIMIT > 0 and YAW_ACCEL_LIMIT > 0):
    sys.exit("ACCEL_LIMIT, DECEL_LIMIT and YAW_ACCEL_LIMIT must be > 0")
if INSET_CORNER not in ("top-right", "top-left") or not 0.1 <= INSET_WIDTH_FRAC <= 0.5:
    sys.exit('INSET_CORNER must be "top-right"/"top-left", INSET_WIDTH_FRAC 0.1..0.5')
if DEFAULT_MODE not in _MODES:
    sys.exit(f"DEFAULT_MODE must be one of {_MODE_CYCLE}")
if QUEST_LINK not in ("usb", "wifi", "both"):
    sys.exit('QUEST_LINK must be "usb", "wifi" or "both"')
if _USB and _WIFI and SERVER_PORT == WIFI_PORT:
    sys.exit("SERVER_PORT and WIFI_PORT must differ")
if VIDEO_ANCHOR not in ("world", "head"):
    sys.exit('VIDEO_ANCHOR must be "world" or "head"')
_DOG_CAM = CAMERA_SOURCE == "dog"
if not _DOG_CAM and CAMERA_SOURCE is not None and not isinstance(CAMERA_SOURCE, int):
    sys.exit('CAMERA_SOURCE must be "dog", a camera number (0, 1, ...) or None (twin: 3rd person only)')
if _DOG_CAM and not ROBOT_CONNECT:
    sys.exit('ROBOT_CONNECT = False needs a local camera (CAMERA_SOURCE = 0, 1, ...)')
_FINISH = {lab: MEASURED_FINISH_S.get(lab, 2.0) for lab, _ in (_ESTOP, _RESET, _SIT)}


def keys_mask(names):
    return sum(1 << _KEYS_BITMAP.index(n) for n in names)


def allowed_to_move(mode):
    return mode == "move"


# ---- Sending (runs in the asyncio thread) ------------------------------------
class Sender:
    def __init__(self, conn, log):
        self.conn, self.log = conn, log

    @property
    def ps(self):
        """Looked up when sending: the real library creates conn.datachannel only in connect()."""
        return self.conn.datachannel.pub_sub

    def _row(self, topic, data, note):
        self.log.writerow([datetime.now().isoformat(timespec="milliseconds"), topic, data, note])

    def sport(self, api_id, param, note):
        """Fire-and-forget Sport API request (Move 1008 / StopMove 1003)."""
        req = {"header": {"identity": {"id": int(time.time() * 1000) % 2147483648, "api_id": api_id}},
               "parameter": json.dumps(param)}
        self.ps.publish_without_callback(_TOPIC_SPORT, req, "req")
        self._row(_TOPIC_SPORT, json.dumps({"api_id": api_id, **param}), note)

    async def hold(self, keys, seconds, note):
        frame = {**_NEUTRAL, "keys": keys}
        for _ in range(max(1, round(seconds * SEND_HZ))):
            self.ps.publish_without_callback(_TOPIC_WC, frame)
            self._row(_TOPIC_WC, json.dumps(frame), note)
            await asyncio.sleep(_DT)

    async def press(self, label, buttons):
        await self.hold(0, NEUTRAL_LEAD_S, "neutral")
        await self.hold(keys_mask(buttons), PRESS_S, label)
        await self.hold(0, NEUTRAL_TAIL_S, "neutral")


# ---- Stick control (all state lives in the asyncio thread) -------------------
class Control:
    def __init__(self, mode, sender, log):
        self.mode, self.sender, self.log = mode, sender, log
        self.sticks = None                       # (right (x, y), left (x, y), t_received)
        self.steer = steer_sticks.StickSteer(**{k: globals()[k] for k in steer_sticks.MASTER})
        self.inset = "on" if INSET_ON else "off"
        self.sat = False                         # True after B sent Sit (until a stand-up is sent)
        self.view_mode = MAIN_VIEW if _TWIN else "first"   # real dog: no 3rd-person camera
        self.anchor = VIDEO_ANCHOR               # "world" | "head", flipped live by Y / key h
        self.recenter_n = 0                      # bumped -> headset moves the room-fixed screen in front
        self.moving, self.last_move, self.last_tick = False, 0.0, None
        self.task, self.busy_until = None, 0.0
        self.estopped = False
        self.dog_mode, self.dog_t = None, 0.0    # from sportmodestate
        self.pending = None                      # (mode, until) waiting for y
        self.msg, self.msg_until = "", 0.0
        self.quit = False
        self.view = {"mode": mode, "status": "starting", "alert": "", "walk": [0, 0], "turn": 0,
                     "x": 0.0, "y": 0.0, "z": 0.0, "recenter": 0, "active": False}

    # -- steering state (kept in self.steer) --
    x = property(lambda self: self.steer.x)
    y = property(lambda self: self.steer.y)
    z = property(lambda self: self.steer.z)

    # -- helpers --
    def note(self, text, now=None):
        now = time.monotonic() if now is None else now
        self.msg, self.msg_until = text, now + 3.0
        self.log.writerow([datetime.now().isoformat(timespec="milliseconds"), "-", "-", text])
        print(text)

    def busy(self, now):
        return now < self.busy_until

    def _cancel_task(self):
        if self.task is not None and not self.task.done():
            self.task.cancel()
        self.task = None

    def dispatch(self, action, now, force=False):
        label, buttons = action
        if action is _RESET or action is _ESTOP:
            self.sat = False
        self.busy_until = now + NEUTRAL_LEAD_S + _FINISH[label] + COOLDOWN_S
        if self.sender is None:
            return self.note(f"NO ROBOT: would send {label}", now)
        if DRY_RUN and not force:
            return self.note(f"DRY RUN: would send {label}", now)
        self._cancel_task()
        self.task = asyncio.ensure_future(self.sender.press(label, buttons))
        self.note(f"SENT: {label}", now)

    def send_move(self, x, y, z, note):
        if self.sender is None or DRY_RUN:
            self.log.writerow([datetime.now().isoformat(timespec="milliseconds"), "-", "-",
                               f"{'dry run' if self.sender else 'no robot'}: Move x={x:.3f} y={y:.3f} z={z:.3f} ({note})"])
            return
        self.sender.sport(1008, {"x": round(x, 3), "y": round(y, 3), "z": round(z, 3)}, note)

    def stop_move(self, note):
        """StopMove is always sent when a robot is connected (also in DRY_RUN: harmless)."""
        if self.sender is not None:
            self.sender.sport(1003, {}, note)
        else:
            self.log.writerow([datetime.now().isoformat(timespec="milliseconds"), "-", "-", f"no robot: StopMove ({note})"])
        self.moving = False
        self.steer.stop()

    def halt(self, now, why):
        self._cancel_task()
        self.stop_move(why)
        self.note(f"HALT ({why})", now)

    # -- inputs --
    def on_sticks(self, right, left, trg=(0.0, 0.0)):
        self.sticks = (right, left, time.monotonic())
        held = (trg[0] >= 0.5, trg[1] >= 0.5)            # log trigger presses with the sticks (bug check)
        if held != getattr(self, "_trg_held", (False, False)):
            self._trg_held = held
            self.note(f"triggers L {trg[0]:.2f} R {trg[1]:.2f} | sticks R {right[0]:+.2f},{right[1]:+.2f} "
                      f"L {left[0]:+.2f},{left[1]:+.2f}", time.monotonic())

    def headset_reset(self):
        """Right B held: StopMove, then Reset (L2+X). Not after Damping. (Teleport = left X hold.)"""
        now = time.monotonic()
        if self.estopped:
            return self.note(f"B blocked: E-STOPPED, press {RESET_KEY} on the Mac", now)
        self._cancel_task()
        self.stop_move("B reset")
        self.pending = None
        self.dispatch(_RESET, now)

    def teleport(self):
        """Left X held (twin only): StopMove + rt/twin/cmd reset = dog back to its start, standing."""
        now = time.monotonic()
        if not _TWIN:
            return self.note("X hold: teleport works only in the twin", now)
        if self.estopped:
            return self.note(f"X hold blocked: E-STOPPED, press {RESET_KEY} on the Mac", now)
        if _RACE is not None and _RACE.racing():
            return self.note("X hold blocked during the race (READY puts the dog on its start)", now)
        self._cancel_task()
        self.stop_move("X teleport")
        self.pending, self.sat = None, False
        if self.sender is not None:
            self.sender.ps.publish_without_callback(TWIN_CMD_TOPIC, {"cmd": "reset"})
            self.sender._row(TWIN_CMD_TOPIC, '{"cmd": "reset"}', "X hold: twin back to start")
        self.note("twin: back to start", now)

    def maze_hint(self):
        """Left Y held (twin only): rt/twin/cmd {"cmd": "hint"} toggles the maze way-out hint."""
        now = time.monotonic()
        if not _TWIN:
            return self.note("Y hold: maze hint works only in the twin", now)
        if self.sender is not None:
            self.sender.ps.publish_without_callback(TWIN_CMD_TOPIC, {"cmd": "hint"})
            self.sender._row(TWIN_CMD_TOPIC, '{"cmd": "hint"}', "Y hold: maze hint toggle")
        self.note("twin: maze hint on/off", now)

    def sit_toggle(self):
        """Quick right B / key s: standing -> Sit (R1+B); sitting or prone -> Stand up (L2+X)."""
        now = time.monotonic()
        if self.estopped:
            return self.note(f"B blocked: E-STOPPED, press {RESET_KEY} on the Mac", now)
        if self.mode == "freeze":
            return self.note("B blocked in freeze (no body motion)", now)
        if self.busy(now):
            return self.note("B ignored: action still running", now)
        down = self.dog_mode in DOWN_MODES or self.sat     # own memory: the dog's mode can lag
        self._cancel_task()
        self.stop_move("B sit/stand")
        self.dispatch(_RESET if down else _SIT, now)
        self.sat = not down                      # (dispatch of _RESET already cleared it)

    def toggle_view(self):
        if not _TWIN:
            return self.note("3rd person needs the twin (no chase camera on the real dog)")
        self.view_mode = "third" if self.view_mode == "first" else "first"
        self.note(f"view: {self.view_mode} person")

    def trigger_recentre(self):
        """Trigger pulled: the room-fixed screen jumps in front of you (RECENTER_ON_TRIGGER, or in a race
        between GO and the finish: before GO the trigger means READY)."""
        if RECENTER_ON_TRIGGER or (_RACE is not None and _RACE.racing()):
            self.recenter_n += 1
            self.note("screen recentred (trigger)")

    def toggle_anchor(self):
        self.anchor = "head" if self.anchor == "world" else "world"
        self.recenter_n += 1                     # room-fixed screen re-appears in front of you
        self.note(f"screen: {'head-centred' if self.anchor == 'head' else 'room-fixed'}")

    def toggle_inset(self):
        self.inset = _INSET_CYCLE[(_INSET_CYCLE.index(self.inset) + 1) % len(_INSET_CYCLE)]
        self.note(f"inset: {self.inset}")

    def on_state(self, msg):
        if _RACE is not None:
            _RACE.on_state(msg)                          # position for the race
        d = msg.get("data", {}) if isinstance(msg, dict) else {}
        if isinstance(d, dict) and d.get("mode") is not None:
            self.dog_mode, self.dog_t = int(d["mode"]), time.monotonic()

    def key(self, ch):
        now = time.monotonic()
        if ch == ESTOP_KEY:
            self._cancel_task()
            self.stop_move("e-stop key")
            self.pending, self.estopped = None, True
            self.dispatch(_ESTOP, now, force=True)
        elif ch == RESET_KEY:
            self.stop_move("reset key")
            self.pending, self.estopped = None, False
            self.dispatch(_RESET, now, force=True)
        elif ch == VIEW_TOGGLE_KEY:
            self.toggle_view()
        elif ch == TELEPORT_KEY:
            self.teleport()
        elif ch == HINT_KEY:
            self.maze_hint()
        elif ch == SIT_KEY:
            self.sit_toggle()
        elif ch == ANCHOR_TOGGLE_KEY:
            self.toggle_anchor()
        elif ch == INSET_TOGGLE_KEY:
            self.toggle_inset()
        elif ch == "m":
            nxt = _MODE_CYCLE[(_MODE_CYCLE.index(self.mode) + 1) % len(_MODE_CYCLE)]
            self.pending = (nxt, now + CONFIRM_WINDOW_S)
            print(f"\nMode {nxt.upper()}: {_MODE_TEXT[nxt]}\nPress y in the Mac preview tab to approve.")
        elif ch == "y" and self.pending and now <= self.pending[1]:
            self.mode, self.pending = self.pending[0], None
            if self.moving and not allowed_to_move(self.mode):
                self.stop_move("mode change")
            self.note(f"mode approved: {self.mode}", now)
        elif ch in ("q", "\x1b"):
            self.quit = True

    # -- one control step --
    def tick(self, now):
        dt = 0.0 if self.last_tick is None else min(0.2, now - self.last_tick)
        self.last_tick = now
        ok = self.sticks is not None and now - self.sticks[2] <= INPUT_LOST_STOP_S
        right, left = (self.sticks[0], self.sticks[1]) if ok else ((0.0, 0.0), (0.0, 0.0))
        (tx, ty, tz), _ = self.steer.update({"right": right, "left": left}, dt)
        walk, turn = self.steer.walk, self.steer.turn
        wants = tx != 0.0 or ty != 0.0 or tz != 0.0
        blocked = ""
        if not ok and self.moving:
            self.stop_move("controller input lost")

        # Gates (any gate -> stop now, no ramp).
        state_fresh = self.sender is None or now - self.dog_t <= STATE_STALE_S
        if wants:
            if _RACE is not None and _RACE.locked():
                blocked = _RACE.LOCK_TEXT                # race countdown / race menu
            elif self.estopped:
                blocked = f"E-STOPPED: press {RESET_KEY} on the Mac"
            elif not allowed_to_move(self.mode):
                blocked = f"steering blocked in {self.mode}"
            elif not state_fresh:
                blocked = "no dog state (sportmodestate)"
            elif self.busy(now):
                blocked = "waiting for the action to finish"
            elif self.sender is not None and self.dog_mode in WAIT_MODES:
                blocked = f"dog {WAIT_MODES[self.dog_mode]}: wait"
            elif self.sender is not None and self.dog_mode in DAMPING_MODES:
                blocked = f"dog in {DAMPING_MODES[self.dog_mode]}: press {RESET_KEY} on the Mac"
            elif self.sender is not None and self.dog_mode in DOWN_MODES:
                if AUTO_RESET_WHEN_DOWN:
                    self.dispatch(_RESET, now)
                    blocked = f"dog {DOWN_MODES[self.dog_mode]}: standing up first"
                else:
                    blocked = f"dog {DOWN_MODES[self.dog_mode]}: press {RESET_KEY} first"
        if blocked:
            if self.moving:
                self.stop_move(blocked)
        elif wants:
            self.steer.ramp(dt)
            if now - self.last_move >= 1.0 / MOVE_SEND_HZ - 1e-3:
                self.send_move(self.x, self.y, self.z,
                               f"walk {walk[0]:+.2f},{walk[1]:+.2f} turn {turn:+.2f}")
                self.moving, self.last_move = True, now
        elif self.moving:
            self.stop_move("sticks centred")

        if self.pending and now > self.pending[1]:
            self.pending = None
            self.note("mode confirmation timed out", now)
        dog = ("-" if self.sender is None else
               DOWN_MODES.get(self.dog_mode) or DAMPING_MODES.get(self.dog_mode) or
               WAIT_MODES.get(self.dog_mode) or f"mode {self.dog_mode}")
        status = ("E-STOPPED" if self.estopped else
                  f"moving fwd {self.x + 0.0:+.2f}  side {0.0 - self.y:+.2f} m/s  turn {0.0 - self.z:+.2f} rad/s" if self.moving else
                  f"busy {self.busy_until - now:.1f}s" if self.busy(now) else
                  ("right stick = walk, left stick = turn" if not SWAP_STICKS else "left stick = walk, right stick = turn")
                  + (", trigger = recentre" if RECENTER_ON_TRIGGER or (_RACE is not None and _RACE.racing()) else ""))
        if blocked:
            status += f" | {blocked}"
        if now < self.msg_until:
            status += f" | {self.msg}"
        if not ok:
            status += " | no controller input"
        if self.sender is not None:
            status += f" | dog: {dog}"
        if DRY_RUN:
            status += " | DRY RUN"
        self.view = {"mode": self.mode, "status": status, "walk": list(walk), "turn": turn,
                     "x": self.x, "y": self.y, "z": self.z, "active": self.moving, "recenter": self.recenter_n,
                     "inset": self.inset, "anchor": self.anchor, "view": self.view_mode,
                     "alert": (f"E-STOP - press {RESET_KEY} on the Mac" if self.estopped else
                               f"press y on the Mac to approve {self.pending[0].upper()}" if self.pending else "")}


# ---- Web page (served to the Quest browser) ----------------------------------
PAGE = r"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Go2 handheld control</title>
<style>body{margin:0;background:#111;color:#eee;font:16px system-ui,sans-serif}
#bar{padding:10px;display:flex;gap:14px;align-items:center;flex-wrap:wrap}
button{font-size:20px;padding:10px 18px;border-radius:8px}canvas{display:block;max-width:100%;cursor:grab;touch-action:none}</style>
</head><body><div id="bar"><button id="xr" disabled>Checking WebXR...</button><span id="info">connecting...</span>
<span id="hint">Desktop test: arrows (Shift = sideways) or hold the mouse and drag.</span></div>
<canvas id="c"></canvas>
<script>
const CFG = __CFG__;
const MIRROR = new URLSearchParams(location.search).has('mirror');   // Mac preview: watch only, keys -> Mac keys
const cv = document.getElementById('c'), ctx = cv.getContext('2d');
const info = document.getElementById('info'), btn = document.getElementById('xr');
cv.width = CFG.canvas_w; cv.height = Math.round(CFG.canvas_w * 9 / 16);
let img = null, chase = null, st = {}, ws = null, xrOn = false, seq = 0, shownSeq = 0;
let TRG = [0, 0];                                           // trigger values (left, right): logged only
let R = [0, 0], L = [0, 0], haveCtl = false;               // sticks (Gamepad signs: right +x, up -y)

function connect() {
  ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws' + (MIRROR ? '?mirror=1' : ''));
  ws.binaryType = 'arraybuffer';
  ws.onopen = () => { info.textContent = 'connected'; };
  ws.onclose = () => { info.textContent = 'disconnected - retrying'; setTimeout(connect, 1000); };
  ws.onmessage = async (e) => {
    if (typeof e.data === 'string') { st = JSON.parse(e.data); return; }
    const kind = new Uint8Array(e.data, 0, 1)[0];          // 0 = dog video, 1 = chase camera
    if (kind === 1) { const b = await createImageBitmap(new Blob([e.data.slice(1)], {type: 'image/jpeg'}));
                      if (chase) chase.close(); chase = b; return; }
    const my = ++seq;
    const bmp = await createImageBitmap(new Blob([e.data.slice(1)], {type: 'image/jpeg'}));
    if (my < shownSeq) { bmp.close(); return; }
    shownSeq = my;
    if (img) img.close();
    img = bmp;
    const h = Math.round(cv.width * bmp.height / bmp.width);
    if (cv.height !== h) cv.height = h;
  };
}
connect();

function send(o) { if (ws && ws.readyState === 1) ws.send(JSON.stringify(o)); }
function sendSticks(src, ok) { send(ok ? {r: R, l: L, src, ctl: haveCtl, trg: TRG} : {lost: true, src}); }

function label(text, x, y, size, maxW, color) {
  ctx.font = `bold ${size}px system-ui,sans-serif`;
  if (maxW) { const w = ctx.measureText(text).width; if (w > maxW) { size = Math.floor(size * maxW / w); ctx.font = `bold ${size}px system-ui,sans-serif`; } }
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
  ctx.lineWidth = Math.max(3, size / 6); ctx.strokeStyle = 'rgba(0,0,0,0.8)'; ctx.strokeText(text, x, y);
  ctx.fillStyle = color || '#fff'; ctx.fillText(text, x, y);
}

function pad(x0, y0, S, name, sx, sy, turnOnly) {   // one stick gauge: grey = dead zone, dot = stick
  const cx = x0 + S / 2, cy = y0 + S / 2, r = S / 2 - 8;
  ctx.fillStyle = 'rgba(0,0,0,0.55)'; ctx.fillRect(x0, y0, S, S);
  ctx.fillStyle = 'rgba(255,255,255,0.18)';
  if (turnOnly) ctx.fillRect(cx - CFG.dz * r, y0 + 4, 2 * CFG.dz * r, S - 8);
  else { ctx.beginPath(); ctx.arc(cx, cy, CFG.dz * r, 0, 2 * Math.PI); ctx.fill();
         ctx.fillStyle = 'rgba(255,255,255,0.08)'; ctx.fillRect(cx - CFG.side_dz * r, y0 + 4, 2 * CFG.side_dz * r, S - 8); }
  ctx.strokeStyle = 'rgba(255,255,255,0.7)'; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.arc(cx, cy, r, 0, 2 * Math.PI); ctx.stroke();
  const px = cx + Math.max(-1, Math.min(1, sx)) * r, py = turnOnly ? cy : cy + Math.max(-1, Math.min(1, sy)) * r * (CFG.up_neg ? 1 : -1);
  ctx.fillStyle = st.active ? 'rgba(60,220,60,0.95)' : '#fff';
  ctx.beginPath(); ctx.arc(px, py, 9, 0, 2 * Math.PI); ctx.fill();
  label(name, cx, y0 + 14, 14);
  if (!turnOnly) { label('FWD', cx, y0 + 32, 11, 0, '#ccc'); label('BACK', cx, y0 + S - 12, 11, 0, '#ccc'); }
}

function gauges(W, H) {
  const S = Math.round(H * 0.26), m = 16, y0 = H - S - m, xr = W - S - m, xl = xr - S - m;
  const w = st.walk || [0, 0], t = st.turn || 0;
  pad(xl, y0, S, CFG.swap ? 'WALK (L)' : 'TURN (L)', CFG.swap ? w[0] : t, CFG.swap ? w[1] : 0, !CFG.swap);
  pad(xr, y0, S, CFG.swap ? 'TURN (R)' : 'WALK (R)', CFG.swap ? t : w[0], CFG.swap ? 0 : w[1], CFG.swap);
  const fs = Math.round(H * 0.028);
  label(`fwd ${(st.x || 0).toFixed(2)}  side ${(0 - (st.y || 0)).toFixed(2)} m/s   turn ${(0 - (st.z || 0)).toFixed(2)} rad/s`,
        (xl + xr + S) / 2, y0 - fs, fs, 2 * S + m);
  label(`raw walk x ${(+w[0]).toFixed(2)} y ${(+w[1]).toFixed(2)}   turn x ${(+t).toFixed(2)}`,
        (xl + xr + S) / 2, y0 - 2.2 * fs, Math.round(fs * 0.75), 2 * S + m, '#bbb');
}

function inset(W, H, top) {  // top-right (or left) window: chase camera (twin) or passthrough hole
  const w = Math.round(W * CFG.inset_w), h = Math.round(w * 9 / 16), m = 12;
  const x = CFG.inset_corner === 'top-left' ? m : W - w - m, y = top + m;
  const third = CFG.chase && st.view === 'third';
  if (CFG.chase) {
    const pic = third ? img : chase;            // 3rd person: the dog camera goes small
    ctx.fillStyle = '#000'; ctx.fillRect(x, y, w, h);
    if (pic) ctx.drawImage(pic, x, y, w, h); else label(third ? 'dog camera: waiting' : 'chase camera: waiting', x + w / 2, y + h / 2, 16, w - 10);
  } else {
    ctx.clearRect(x, y, w, h);                 // alpha 0 -> headset passthrough shows through
    if (!xrOn) label('passthrough (in headset)', x + w / 2, y + h / 2, 16, w - 10, '#aaa');
  }
  ctx.lineWidth = 3; ctx.strokeStyle = '#fff'; ctx.strokeRect(x, y, w, h);
  label(!CFG.chase ? 'ROOM' : (third ? 'DOG VIEW' : 'TWIN VIEW'), x + 40, y + 14, 12);
}

function draw() {
  const W = cv.width, H = cv.height;
  const peek = st.inset === 'peek';
  ctx.clearRect(0, 0, W, H);                   // transparent: passthrough shows where nothing is drawn
  ctx.globalAlpha = peek ? CFG.peek_alpha : 1;
  if (!peek || !CFG.passthrough) { ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H); }
  const main = (CFG.chase && st.view === 'third') ? chase : img;
  if (main) ctx.drawImage(main, 0, 0, W, H); else label('waiting for video...', W / 2, H / 2, 36);
  ctx.globalAlpha = 1;
  if (peek) label('SEE THROUGH', W / 2, H * 0.15, Math.round(H * 0.04));
  const fs = Math.round(H * 0.04);
  if (st.inset === 'on') inset(W, H, fs * 1.8);
  const s = `${(st.mode || '-').toUpperCase()}  |  ${st.status || 'waiting for server'}`;
  ctx.fillStyle = 'rgba(0,0,0,0.6)'; ctx.fillRect(0, 0, W, fs * 1.8);
  label(s, W / 2, fs * 0.9, fs, W - 20);
  if (st.alert) { ctx.fillStyle = 'rgba(180,0,0,0.75)'; ctx.fillRect(0, H / 2 - fs, W, fs * 2);
                  label(st.alert, W / 2, H / 2, fs, W - 20); }
  ctx.lineWidth = 4; ctx.strokeStyle = st.active ? '#3f3' : 'rgba(255,255,255,0.35)';
  ctx.strokeRect(2, 2, W - 4, H - 4);
  gauges(W, H);
}

// ---- Desktop test: arrows (Shift = sideways) or mouse drag = sticks ----
const up = CFG.up_neg ? -1 : 1, keysDown = new Set();
let drag = null;
function deskSticks() {
  if (drag) return;
  const k = (n) => keysDown.has(n), d = CFG.desk_stick, sh = k('Shift');
  const wy = (k('ArrowUp') ? up * d : 0) + (k('ArrowDown') ? -up * d : 0);
  const lr = (k('ArrowRight') ? d : 0) - (k('ArrowLeft') ? d : 0);
  const walk = [sh ? lr : 0, wy], turn = sh ? 0 : lr;
  if (CFG.swap) { L = walk; R = [turn, 0]; } else { R = walk; L = [turn, 0]; }
}
cv.addEventListener('pointerdown', (e) => { if (xrOn || MIRROR) return; drag = {x: e.clientX, y: e.clientY}; });
cv.addEventListener('pointermove', (e) => { if (!drag || xrOn) return;
  const c = (v) => Math.max(-1, Math.min(1, v / CFG.desk_px));
  const dx = c(e.clientX - drag.x), dy = c(e.clientY - drag.y);       // screen down = +y = Gamepad "down"
  const walk = [e.shiftKey ? dx : 0, CFG.up_neg ? dy : -dy], turn = e.shiftKey ? 0 : dx;
  if (CFG.swap) { L = walk; R = [turn, 0]; } else { R = walk; L = [turn, 0]; } });
for (const ev of ['pointerup', 'pointerleave', 'pointercancel']) cv.addEventListener(ev, () => { drag = null; R = [0, 0]; L = [0, 0]; });
setInterval(() => { if (!xrOn && !MIRROR) { deskSticks(); sendSticks('desktop', document.visibilityState === 'visible'); } }, 1000 / CFG.send_hz);
window.addEventListener('blur', () => keysDown.clear());
document.addEventListener('keyup', (e) => keysDown.delete(e.key));
document.addEventListener('keydown', (e) => {
  if (MIRROR) { const k = e.key === 'Escape' ? '\x1b' : e.key;          // Mac keys
    if (k.length === 1 && !e.repeat) send({key: k}); return; }
  if (e.key.startsWith('Arrow')) e.preventDefault();
  keysDown.add(e.key);
  if (e.repeat) return;
  if (e.key === CFG.toggle_key) send({toggle: 'inset'});
  if (e.key === 'b') send({reset: true});                              // desktop test: b = hold B
  if (e.key === CFG.teleport_key) send({teleport: true});              // desktop test: = hold X
  if (e.key === CFG.hint_key) send({hint: true});                      // desktop test: = hold Y
  if (e.key === CFG.anchor_key) send({toggle: 'anchor'});
  if (e.key === CFG.sit_key) send({toggle: 'sit'});
  if (e.key === CFG.view_key) send({toggle: 'view'}); });
function loop2d() { if (xrOn) return; draw(); requestAnimationFrame(loop2d); }
requestAnimationFrame(loop2d);

// ---- Headset: WebXR ----
let xrMode = null;
async function initXR() {
  if (!window.isSecureContext) { btn.textContent = 'WebXR needs https or http://localhost'; return; }
  if (!navigator.xr) { btn.textContent = 'No WebXR here - use arrows / mouse to test'; return; }
  if (await navigator.xr.isSessionSupported('immersive-ar')) xrMode = 'immersive-ar';
  else if (await navigator.xr.isSessionSupported('immersive-vr')) xrMode = 'immersive-vr';
  if (!xrMode) { btn.textContent = 'No immersive WebXR - use arrows / mouse to test'; return; }
  btn.disabled = false;
  btn.textContent = 'Enter headset view (' + (xrMode === 'immersive-ar' ? 'passthrough' : 'VR') + ')';
  btn.onclick = startXR;
}
if (MIRROR) { btn.style.display = 'none'; document.getElementById('hint').textContent =
  `MAC MIRROR of the headset view.  Keys here: ${CFG.estop_key} = DAMPING  ${CFG.reset_key} = RESET  m = mode (y approves)  v = inset  h = screen  c = 1st/3rd person  s = sit/stand  ${CFG.teleport_key} = teleport (twin)  ${CFG.hint_key} = maze hint (twin)  q = quit`; }
else initXR();

function compile(gl, type, src) { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; }
function mul(a, b) {                     // 4x4 column-major a * b
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
    let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k]; o[c * 4 + r] = s; }
  return o;
}
function worldPanel(p, sx, sy) {         // translate(C) * rotY(th) * scale(sx, sy, 1)
  const c = Math.cos(p.th), s = Math.sin(p.th);
  return new Float32Array([c * sx, 0, -s * sx, 0, 0, sy, 0, 0, s, 0, c, 0, p.C[0], p.C[1], p.C[2], 1]);
}
function headPanel(m, sx, sy, D) {       // viewer transform * translate(0, 0, -D) * scale(sx, sy, 1)
  return mul(m, new Float32Array([sx, 0, 0, 0, 0, sy, 0, 0, 0, 0, 1, 0, 0, 0, -D, 1]));
}
function headYaw(m) { return Math.atan2(m[8], m[10]); }   // viewer forward = -Z; radians, + = left

async function startXR() {
  const session = await navigator.xr.requestSession(xrMode, {requiredFeatures: ['local']});
  const gl = document.createElement('canvas').getContext('webgl', {xrCompatible: true, alpha: true});
  session.updateRenderState({baseLayer: new XRWebGLLayer(session, gl)});
  const ref = await session.requestReferenceSpace('local');
  const prog = gl.createProgram();
  gl.attachShader(prog, compile(gl, gl.VERTEX_SHADER,
    'attribute vec2 a;uniform mat4 P,V,M;varying vec2 t;void main(){t=(a+1.0)*0.5;gl_Position=P*V*M*vec4(a,0.0,1.0);}'));
  gl.attachShader(prog, compile(gl, gl.FRAGMENT_SHADER,
    'precision mediump float;varying vec2 t;uniform sampler2D s;void main(){gl_FragColor=texture2D(s,t);}'));
  gl.linkProgram(prog); gl.useProgram(prog);
  const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const aLoc = gl.getAttribLocation(prog, 'a'); gl.enableVertexAttribArray(aLoc);
  gl.vertexAttribPointer(aLoc, 2, gl.FLOAT, false, 0, 0);
  const uP = gl.getUniformLocation(prog, 'P'), uV = gl.getUniformLocation(prog, 'V'), uM = gl.getUniformLocation(prog, 'M');
  const tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
                        [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]])
    gl.texParameteri(gl.TEXTURE_2D, k, v);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);   // transparent canvas pixels -> passthrough
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  let bSince = null, bFired = false, xSince = null, xFired = false, ySince = null, yFired = false; const prevBtn = {};
  let panel = null, lastSend = 0, seenRecenter = st.recenter || 0, recenter = true;
  let lastTrig = 0, trigWas = false;                                                  // trigger press (either hand) -> Mac decides
  const trig = (t) => { if (t - lastTrig > 300) { lastTrig = t; send({toggle: 'recenter'}); } };
  session.addEventListener('selectstart', () => trig(performance.now()));
  session.addEventListener('end', () => { xrOn = false; R = [0, 0]; L = [0, 0]; sendSticks('xr', false); requestAnimationFrame(loop2d); });
  xrOn = true;
  session.requestAnimationFrame(function onFrame(t, frame) {
    session.requestAnimationFrame(onFrame);
    const pose = frame.getViewerPose(ref);
    const ok = !!pose && session.visibilityState === 'visible';
    const pad_ = (hand) => { for (const src of session.inputSources)
      if (src.handedness === hand && src.gamepad) return src.gamepad; return null; };
    const gr = pad_('right'), gL = pad_('left');
    const axes = (g) => !g ? [0, 0] : g.axes.length >= 4 ? [g.axes[2], g.axes[3]] : g.axes.length >= 2 ? [g.axes[0], g.axes[1]] : [0, 0];
    R = axes(gr); L = axes(gL); haveCtl = !!(gr || gL);
    const tv = (g) => (g && g.buttons.length > 0) ? (g.buttons[0].value || 0) : 0; TRG = [tv(gL), tv(gr)];
    const tp = (g) => !!(g && g.buttons.length > 0 && g.buttons[0].pressed);  // trigger edge, read directly
    const tNow = tp(gL) || tp(gr); if (tNow && !trigWas) trig(performance.now()); trigWas = tNow;
    if (t - lastSend >= 1000 / CFG.send_hz) { sendSticks('xr', ok); lastSend = t; }
    if (!pose) return;
    const m = pose.transform.matrix;
    const pressed = (g, idx) => !!(g && g.buttons.length > idx && g.buttons[idx].pressed);
    const edge = (name, now) => { const was = prevBtn[name]; prevBtn[name] = now; return now && !was; };
    if (edge('A', pressed(gr, CFG.btn.view))) send({toggle: 'view'});       // right A: 1st <-> 3rd person
    const xDown = pressed(gL, CFG.btn.inset);                  // left X: quick = inset cycle, hold = teleport (twin)
    if (xDown) { if (xSince === null) xSince = t;
                 if (!xFired && t - xSince >= CFG.teleport_hold * 1000) { send({teleport: true}); xFired = true; } }
    else { if (xSince !== null && !xFired) send({toggle: 'inset'}); xSince = null; xFired = false; }
    const yDown = pressed(gL, CFG.btn.anchor);                 // left Y: quick = room-fixed <-> head-centred, hold = maze hint (twin)
    if (yDown) { if (ySince === null) ySince = t;
                 if (!yFired && t - ySince >= CFG.hint_hold * 1000) { send({hint: true}); yFired = true; } }
    else { if (ySince !== null && !yFired) send({toggle: 'anchor'}); ySince = null; yFired = false; }
    const bDown = pressed(gr, CFG.btn.b);                                   // right B: quick = sit/stand, hold = reset
    if (bDown) { if (bSince === null) bSince = t;
                 if (!bFired && t - bSince >= CFG.reset_hold * 1000) { send({reset: true}); bFired = true; } }
    else { if (bSince !== null && !bFired) send({toggle: 'sit'}); bSince = null; bFired = false; }
    if ((st.recenter || 0) !== seenRecenter) { seenRecenter = st.recenter; recenter = true; }
    if (recenter) { const th = headYaw(m), D = CFG.dist, P = [m[12], m[13], m[14]];
      panel = {th, C: [P[0] - Math.sin(th) * D, P[1], P[2] - Math.cos(th) * D]}; recenter = false; }
    draw();
    const Wm = CFG.panel_w, Hm = Wm * cv.height / cv.width;
    const layer = session.renderState.baseLayer;
    gl.bindFramebuffer(gl.FRAMEBUFFER, layer.framebuffer);
    gl.clearColor(0, 0, 0, xrMode === 'immersive-ar' ? 0 : 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, cv);
    gl.uniformMatrix4fv(uM, false, (st.anchor || CFG.anchor) === 'head' ? headPanel(m, Wm / 2, Hm / 2, CFG.dist)
                                                          : worldPanel(panel, Wm / 2, Hm / 2));
    for (const view of pose.views) {
      const vp = layer.getViewport(view); gl.viewport(vp.x, vp.y, vp.width, vp.height);
      gl.uniformMatrix4fv(uP, false, view.projectionMatrix);
      gl.uniformMatrix4fv(uV, false, view.transform.inverse.matrix);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
  });
}
</script></body></html>"""


def page_html():
    cfg = {"dist": PANEL_DISTANCE_M, "panel_w": round(_PANEL_W_M, 4), "send_hz": INPUT_SEND_HZ,
           "canvas_w": VIDEO_WIDTH, "anchor": VIDEO_ANCHOR, "recenter_on_trigger": RECENTER_ON_TRIGGER,
           "dz": STICK_DEADZONE, "side_dz": SIDE_DEADZONE, "up_neg": STICK_UP_NEGATIVE, "swap": SWAP_STICKS,
           "desk_stick": DESKTOP_STICK, "desk_px": DESKTOP_RANGE_PX,
           "inset_w": INSET_WIDTH_FRAC, "inset_corner": INSET_CORNER, "peek_alpha": PEEK_ALPHA,
           "chase": _TWIN, "passthrough": not _TWIN,
           "btn": {"view": BTN_VIEW, "b": BTN_B, "inset": BTN_INSET, "anchor": BTN_ANCHOR},
           "view_key": VIEW_TOGGLE_KEY, "estop_key": ESTOP_KEY, "reset_key": RESET_KEY, "sit_key": SIT_KEY,
           "anchor_key": ANCHOR_TOGGLE_KEY, "toggle_key": INSET_TOGGLE_KEY, "reset_hold": RESET_HOLD_S, "teleport_hold": TELEPORT_HOLD_S, "teleport_key": TELEPORT_KEY, "hint_hold": HINT_HOLD_S, "hint_key": HINT_KEY}
    html = PAGE.replace("__CFG__", json.dumps(cfg))
    return _RACE.inject(html) if _RACE is not None else html      # + race display


def encode_jpeg(img):
    h, w = img.shape[:2]
    if w != VIDEO_WIDTH:
        img = cv2.resize(img, (VIDEO_WIDTH, round(h * VIDEO_WIDTH / w)))
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
    return buf.tobytes() if ok else None


def _stick(v):
    x, y = float(v[0]), float(v[1])
    if not (math.isfinite(x) and math.isfinite(y)):
        raise ValueError("non-finite stick")
    return max(-1.0, min(1.0, x)), max(-1.0, min(1.0, y))


def parse_msg(text):
    """WebSocket text -> ("sticks", right, left) | ("toggle", name) | ("reset",) | ("teleport",) | ("hint",) | None."""
    d = json.loads(text)
    if d.get("toggle") in ("inset", "anchor", "sit", "view", "recenter"):
        return ("toggle", d["toggle"])
    if d.get("reset") is True:
        return ("reset",)
    if d.get("teleport") is True:
        return ("teleport",)
    if d.get("hint") is True:
        return ("hint",)
    if d.get("lost"):
        return None
    trg = d.get("trg") or (0, 0)
    return ("sticks", _stick(d["r"]), _stick(d["l"]), (float(trg[0]), float(trg[1])))


def make_app(ctl, latest):
    clients = {"ws": None}

    async def index(_request):
        return web.Response(text=page_html(), content_type="text/html")

    async def push(ws):
        last_n = last_c = -1
        while not ws.closed:
            img, n = latest["img"], latest["n"]
            if img is not None and n != last_n:
                last_n, jpg = n, encode_jpeg(img)
                if jpg:
                    await ws.send_bytes(b"\x00" + jpg)
            cj, cn = latest.get("chase"), latest.get("chase_n", 0)
            if cj is not None and cn != last_c and (ctl.inset == "on" or ctl.view_mode == "third"):
                last_c = cn
                await ws.send_bytes(b"\x01" + cj)
            await ws.send_str(json.dumps(_RACE.add_view(ctl.view) if _RACE is not None else ctl.view))
            await asyncio.sleep(1.0 / VIDEO_MAX_FPS)

    toggles = {"inset": ctl.toggle_inset, "anchor": ctl.toggle_anchor, "sit": ctl.sit_toggle,
               "view": ctl.toggle_view, "recenter": ctl.trigger_recentre}

    async def ws_handler(request):
        ws = web.WebSocketResponse(heartbeat=2.0)
        await ws.prepare(request)
        if request.query.get("mirror"):                   # Mac preview: video + state out, keys in
            ctl.note("Mac mirror connected")
            pusher = asyncio.ensure_future(push(ws))
            try:
                async for msg in ws:
                    if msg.type == WSMsgType.TEXT:
                        try:
                            k = json.loads(msg.data).get("key")
                        except (ValueError, AttributeError):
                            k = None
                        if isinstance(k, str) and len(k) == 1:
                            ctl.key(k)
            finally:
                pusher.cancel()
            return ws
        old, clients["ws"] = clients["ws"], ws            # one controller at a time
        if old is not None:
            await old.close()
        ctl.note(f"viewer connected from {request.remote}")
        pusher = asyncio.ensure_future(push(ws))
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    if _RACE is not None and _RACE.page_msg(msg.data):
                        continue                                 # ready / race menu
                    try:
                        p = parse_msg(msg.data)
                    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
                        p = None
                    if p is None:
                        ctl.sticks = None                  # lost -> dead-man stops next tick
                    elif p[0] == "sticks":
                        ctl.on_sticks(p[1], p[2], p[3])
                    elif p[0] == "toggle":
                        toggles[p[1]]()
                    elif p[0] == "reset":
                        ctl.headset_reset()
                    elif p[0] == "teleport":
                        ctl.teleport()
                    elif p[0] == "hint":
                        ctl.maze_hint()
        finally:
            pusher.cancel()
            if clients["ws"] is ws:
                clients["ws"] = None
                ctl.sticks = None
            ctl.note("viewer disconnected")
        return ws

    app = web.Application()
    app.add_routes([web.get("/", index), web.get("/ws", ws_handler)])
    return app


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))                   # no packet is sent
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def _make_cert(cert, key, cn):
    """Self-signed certificate: openssl if on PATH (macOS, Linux), else the 'cryptography' package (Windows)."""
    if shutil.which("openssl"):
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key,
                        "-out", cert, "-days", "825", "-subj", f"/CN={cn}"], check=True, capture_output=True)
        return
    try:
        import datetime as _dt
        from cryptography import x509
        from cryptography.x509.oid import NameOID
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
    except ImportError:
        sys.exit("No openssl and no 'cryptography' package for the Wi-Fi certificate: pip install cryptography")
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])
    now = _dt.datetime.now(_dt.timezone.utc)
    c = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(k.public_key())
         .serial_number(x509.random_serial_number()).not_valid_before(now)
         .not_valid_after(now + _dt.timedelta(days=825)).sign(k, hashes.SHA256()))
    with open(key, "wb") as fh:
        fh.write(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
                                 serialization.NoEncryption()))
    with open(cert, "wb") as fh:
        fh.write(c.public_bytes(serialization.Encoding.PEM))


def ssl_context():
    cert, key = os.path.join(_CERT_DIR, "cert.pem"), os.path.join(_CERT_DIR, "key.pem")
    if not (os.path.exists(cert) and os.path.exists(key)):
        os.makedirs(_CERT_DIR, exist_ok=True)
        print("Making a self-signed certificate (once)...")
        _make_cert(cert, key, "go2-metaquest3-handheld")
    ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    ctx.load_cert_chain(cert, key)
    return ctx


def resolve_ip():
    from unitree_webrtc_connect import discover_ip_sn
    if CONN_METHOD != "LocalSTA" or ROBOT_IP:
        return ROBOT_IP
    found = discover_ip_sn(timeout=DISCOVERY_S, device_type="Go2", sn=SERIAL_NUMBER) or {}
    if SERIAL_NUMBER in found:
        return found[SERIAL_NUMBER]
    if len(found) == 1 and not SERIAL_NUMBER:
        return next(iter(found.values()))
    sys.exit(f"Robot not found uniquely ({found}). Set ROBOT_IP or SERIAL_NUMBER.")


# ---- Main -------------------------------------------------------------------
def main():
    mode = DEFAULT_MODE
    if _TWIN:
        print("\n*** DIGITAL TWIN preset: commands go to go2_twin.py, not the dog ***")
    print(f"\n=== MODE: {mode.upper()} ===\n{_MODE_TEXT[mode]}")
    if not (_RACE is not None and _RACE.approved) and \
            input(f"Type 'yes' to approve mode '{mode}': ").strip().lower() != "yes":
        sys.exit("Mode not approved. Nothing was sent.")
    os.makedirs(_LOG_DIR, exist_ok=True)

    # WebRTC, the web server(s) and the control loop run in one background asyncio loop.
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, daemon=True).start()
    latest = {"img": None, "n": 0}

    async def on_track(track):
        while True:
            frame = await track.recv()
            latest["img"], latest["n"] = frame.to_ndarray(format="bgr24"), latest["n"] + 1

    fh = open(_LOG_PATH, "w", newline="")
    log = csv.writer(fh)
    log.writerow(["wall_time", "topic", "data_json", "note"])
    log.writerow([datetime.now().isoformat(timespec="milliseconds"), "-", "-",
                  f"mode approved: {mode}; camera: {CAMERA_SOURCE}; dry run: {DRY_RUN}; twin: {_TWIN}"])

    conn = cap = None
    if ROBOT_CONNECT:
        from unitree_webrtc_connect import UnitreeWebRTCConnection, WebRTCConnectionMethod
        ip = resolve_ip()
        print(f"Connecting via {CONN_METHOD} to {ip}...")
        conn = UnitreeWebRTCConnection(getattr(WebRTCConnectionMethod, CONN_METHOD), ip=ip)
    ctl = Control(mode, Sender(conn, log) if conn else None, log)
    if conn is not None:
        async def setup():
            await conn.connect()
            conn.datachannel.pub_sub.subscribe(_TOPIC_STATE, ctl.on_state)
            if _TWIN:
                def on_chase(msg):
                    d = msg.get("data", {}) if isinstance(msg, dict) else {}
                    if isinstance(d, dict) and d.get("jpg"):
                        latest["chase"] = base64.b64decode(d["jpg"])
                        latest["chase_n"] = latest.get("chase_n", 0) + 1
                conn.datachannel.pub_sub.subscribe(CHASE_TOPIC, on_chase)
            if _DOG_CAM:
                conn.video.add_track_callback(on_track)
                conn.video.switchVideoChannel(True)
        asyncio.run_coroutine_threadsafe(setup(), loop).result(timeout=30)
    if _RACE is not None:
        _RACE.start(loop, conn, ctl.key)                 # talk to the race referee
    if not _DOG_CAM and CAMERA_SOURCE is not None:
        cap = cv2.VideoCapture(CAMERA_SOURCE)
        if not cap.isOpened():
            sys.exit(f"Camera {CAMERA_SOURCE} could not be opened (macOS: allow camera access "
                     "for your terminal in System Settings > Privacy & Security > Camera).")
        print(f"Using local camera {CAMERA_SOURCE}.")

    async def control_loop():
        while not ctl.quit:
            try:
                ctl.tick(time.monotonic())
            except Exception as e:                       # never keep moving on a bug
                ctl.halt(time.monotonic(), f"control error: {e!r}")
            await asyncio.sleep(1.0 / _CONTROL_HZ)

    async def start_server():
        runner = web.AppRunner(make_app(ctl, latest))
        await runner.setup()
        if _USB:                                         # cable: adb reverse -> http://localhost
            await web.TCPSite(runner, "127.0.0.1", SERVER_PORT).start()
        if _WIFI:                                        # Wi-Fi: self-signed https on all interfaces
            await web.TCPSite(runner, "0.0.0.0", WIFI_PORT, ssl_context=ssl_context()).start()
        asyncio.ensure_future(control_loop())
        return runner
    runner = asyncio.run_coroutine_threadsafe(start_server(), loop).result(timeout=30)

    print("\nQuest browser:")
    if _USB:
        if shutil.which("adb"):
            r = subprocess.run(["adb", "reverse", f"tcp:{SERVER_PORT}", f"tcp:{SERVER_PORT}"],
                               capture_output=True, text=True)
            adb = "adb reverse OK" if r.returncode == 0 else "adb reverse failed: " + (r.stderr.strip() or "?")
        else:
            adb = f"adb not found ({'winget install Google.PlatformTools' if sys.platform == 'win32' else 'brew install android-platform-tools'})"
        print(f"  cable : http://localhost:{SERVER_PORT}   ({adb})")
    if _WIFI:
        print(f"  Wi-Fi : https://{lan_ip()}:{WIFI_PORT}   (accept the certificate warning once; "
              "router must not isolate clients)")
    print(f"Mode {mode}{'' if ROBOT_CONNECT else ', NO ROBOT'}{', DRY RUN' if DRY_RUN else ''}. "
          f"Mac preview tab keys: {ESTOP_KEY} = DAMPING, {RESET_KEY} = RESET, m = mode (y approves), q = quit. "
          f"Log: {_LOG_PATH}")
    murl = f"{_LOCAL_URL}/?mirror=1"
    print(f"Mac preview (exact headset view, keys work there): {murl}  |  Ctrl+C here also stops + quits")
    if OPEN_MIRROR:
        webbrowser.open(murl)
    try:
        while not ctl.quit:
            if cap is not None:
                ok, frame = cap.read()
                if ok:
                    latest["img"], latest["n"] = frame, latest["n"] + 1
            else:
                time.sleep(0.01)
    except KeyboardInterrupt:
        pass
    finally:
        ctl.quit = True
        try:
            def _final():
                ctl._cancel_task()
                ctl.stop_move("quit")
            loop.call_soon_threadsafe(_final)
            time.sleep(0.2)
            if conn is not None:
                asyncio.run_coroutine_threadsafe(ctl.sender.hold(0, NEUTRAL_TAIL_S, "neutral"), loop).result(5)
                asyncio.run_coroutine_threadsafe(conn.disconnect(), loop).result(5)
            asyncio.run_coroutine_threadsafe(runner.cleanup(), loop).result(5)
        except Exception:
            pass
        if cap is not None:
            cap.release()
        fh.close()
        print(f"Log saved: {_LOG_PATH}")


if __name__ == "__main__":
    main()
