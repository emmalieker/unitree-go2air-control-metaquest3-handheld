# Unitree Go2 Air Control (Meta Quest 3, handheld): steer the robot dog with the controller sticks

Steer a **Unitree Go2 Air robot dog** with the **Meta Quest 3 controller sticks** while you watch the dog's live front camera in the headset. The **left stick walks** (forward, backward, sideways) and the **right stick rotates** (v1.4.0; was the other way round). Nothing has to be held: let go and the sticks spring back, which stops the dog. This is the stick variant of [unitree-go2air-control-metaquest3-gyro](https://github.com/emmalieker/unitree-go2air-control-metaquest3-gyro). It uses the same video panel, inset window, views, buttons, safety modes and Mac keys.

![Handheld page driving the MuJoCo twin in third person: stick gauges bottom right, dog camera in the inset](docs/third_person.png)

> **Status:** v1.6.0 (2026-12-17): the trigger recentre works again: the page reads the trigger from the controller itself, and in the race it recentres between GO and the finish. v1.5.0 (2026-12-14): the stick maths moved into the importable module `steer_sticks.py` (same commands as v1.4.1 on 4,000 random inputs; tested end to end in the [MuJoCo digital twin](https://github.com/emmalieker/unitree-go2air-digital-twin)). v1.4.x: sticks swapped (left walks, right turns), trigger values logged, race fixes. v1.3.x: race hook, Windows support. v1.2.x: smaller screen by default, maze hint. v1.1.x: X-hold teleport, real-dog data-channel fix. Used by the author on a Quest 3 with the twin and in the two-player race (December 2026). Driving the real dog is not yet documented here.

## Steering

| stick | push | dog | at full deflection |
|---|---|---|---|
| left | up / down | walk forward / backward | 0.8 / 0.25 m/s (`MAX_FWD_MPS`, `MAX_BACK_MPS`) |
| left | left / right | walk sideways | 0.3 m/s (`MAX_SIDE_MPS`) |
| right | left / right | rotate | 1.2 rad/s (`MAX_YAW_RATE`) |
| right | up / down | nothing | – |

- **Dead zones.** Up to 15% stick deflection (`STICK_DEADZONE`) does nothing, which hides stick drift. Sideways needs more than 30% (`SIDE_DEADZONE`), so pushing "straight ahead" doesn't drift sideways.
- **Speed curve.** Speed = (deflection beyond the dead zone)^`STICK_EXPO` × maximum. With 2.0, half-way gives 25% of the maximum, which leaves fine control near the centre. Set it to 1.0 for linear.
- **Ramps.** Speeding up is limited to 0.5 m/s² (`ACCEL_LIMIT`), slowing down to 1.0 m/s² (`DECEL_LIMIT`), and turning to 2.0 rad/s². **All sticks back in the dead zone = StopMove at once.**
- **Sitting dog stands up first.** If the dog is sitting (mode 10) or prone (mode 6) and you push a stick, it first sends *Reset / Stand up* (L2+X), waits the measured 1.2 s, then moves. Damping (mode 7) is never auto-reset: press `1` on the Mac. The mode numbers come from recordings of this Go2 Air (2026-12-03).
- **Other way round?** `SWAP_STICKS = False` makes the right stick walk and the left stick turn. Only the thumbsticks steer; triggers and grips never do (trigger values are logged with the sticks).
- **Stick sign.** The Gamepad convention is "stick up = negative y", and that is what the script assumes (`STICK_UP_NEGATIVE = True`). The [WebXR Gamepads spec](https://www.w3.org/TR/webxr-gamepads-module-1/) places the thumbstick at `axes[2]` / `axes[3]` but does not state the sign. The gauge shows the raw values (`raw walk x … y …`), so **check on the first run** that pushing up gives a negative y. If forward walks backward, flip `STICK_UP_NEGATIVE`.

## Controller buttons

| button | action |
|---|---|
| trigger, either hand (press) | **recentre the screen** in front of you (`RECENTER_ON_TRIGGER`). It does not steer. In the race the trigger means READY before GO and recentres again between GO and the finish |
| right **A** | 1st person ↔ 3rd person, twin only (Mac key `c`) |
| right **B** quick press | standing → *Sit Down* (R1+B); sitting or prone → *Stand up* (L2+X). StopMove first; blocked in *freeze* and after Damping (Mac key `s`) |
| right **B** hold 0.5 s | StopMove + *Reset / Stand up* (L2+X). Blocked after Damping, so only Mac key `1` resets then |
| left **X** quick press | inset on → see-through → off (Mac key `v`) |
| left **X** hold 0.5 s | **twin only:** StopMove, then the dog teleports back to its start, standing (`rt/twin/cmd`, `TELEPORT_HOLD_S`, Mac key `t`). Blocked after Damping; does nothing on the real dog |
| left **Y** quick press | screen room-fixed ↔ head-centred (Mac key `h`) |
| left **Y** hold 0.5 s | **twin only:** maze way-out hint on/off (`rt/twin/cmd` `hint`, `HINT_HOLD_S`, Mac key `g`; twin v1.10.0+). Does nothing on the real dog |
| stick clicks, grips | unused, so a click while driving can't trigger anything |

Button numbers follow the xr-standard mapping: 0 = trigger, 3 = thumbstick click, 4 = A/X, 5 = B/Y ([W3C WebXR Gamepads](https://www.w3.org/TR/webxr-gamepads-module-1/), [WebXR input profiles](https://github.com/immersive-web/webxr-input-profiles)). The trigger recentre uses the WebXR [`selectstart`](https://developer.mozilla.org/docs/Web/API/XRSession/selectstart_event) event. These mappings are untested on the headset.

## Inset window and views

These work the same as in the gyro repo:
- **Inset** (top right, 30% wide): in the twin it shows the third-person chase camera (`CHASE_TOPIC`). On the real dog it is a transparent hole, so the Quest passthrough shows the real room. A web page can't read the Quest camera pixels: *"There is no way to get to the pixels of the passthrough content"* ([Meta, WebXR mixed reality](https://developers.meta.com/horizon/documentation/web/webxr-mixed-reality/)).
- **Third person (twin only):** right **A** swaps the chase camera into the main view and puts the dog camera in the inset (DOG VIEW). This needs twin v1.7.1+ for a sharp image.

![First-person view in the twin, walking forward: TWIN VIEW chase camera in the inset](docs/twin.png)

## Quest link: cable and Wi-Fi at the same time

WebXR only runs in a secure context, meaning https or `http://localhost` ([W3C WebXR](https://www.w3.org/TR/webxr/)). With `QUEST_LINK = "both"` (default) the script serves both links at once:

| link | address in the Quest browser | needs |
|---|---|---|
| USB cable | `http://localhost:8445` | developer mode, `brew install android-platform-tools`; the script runs `adb reverse tcp:8445 tcp:8445` |
| Wi-Fi (e.g. pocket Wi-Fi) | `https://<Mac IP>:8446` (printed at start) | Mac, Quest and dog on the **same** Wi-Fi. Accept the certificate warning once (*Advanced → Proceed*) |

- The Wi-Fi link uses a self-signed certificate that the script makes once in `certs/` with `openssl`. That folder is git-ignored because it holds the private key. NVIDIA's CloudXR uses the same accept-the-warning setup for Quest browsers ([NVIDIA CloudXR.js client setup](https://docs.nvidia.com/cloudxr-sdk/latest/usr_guide/cloudxr_js/client_setup.html)).
- **The router must not isolate clients.** On pocket Wi-Fi routers this setting is often called "privacy separator" or "AP isolation", and it has to be off. A network that isolates clients blocks Quest → Mac, as the office Wi-Fi did with wireless adb.
- If the macOS firewall asks, allow incoming connections for Python.
- The dog joins the same Wi-Fi in STA mode (`CONN_METHOD = "LocalSTA"`). The video crosses the Wi-Fi twice (dog → Mac → Quest), so a weak pocket router adds lag. Lower `VIDEO_MAX_FPS` or `JPEG_QUALITY` if the stream stutters (not measured).

## Mac preview

The script opens `http://localhost:8445/?mirror=1` (`OPEN_MIRROR`). This is the same page as the headset, watch-only. The Mac keys work in that tab: `0` Damping, `1` Reset, `m`+`y` mode, `v` inset, `h` screen, `s` sit/stand, `c` 1st/3rd person, `t` teleport (twin), `g` maze hint (twin), `q` quit. `Ctrl+C` in the terminal also stops the dog and quits.

**Desktop test** (no headset): open `http://localhost:8445` without `?mirror`. Arrow up/down walks, arrow left/right rotates, and Shift + left/right walks sideways. You can also hold the mouse and drag: up/down walks, left/right rotates, and Shift makes it sideways.

## Safety

- **Dead-man.** StopMove is sent when no stick message arrives for `INPUT_LOST_STOP_S` (0.3 s): controllers asleep, page closed, headset menu open, or Wi-Fi drop.
- **Mac keys** work even in `DRY_RUN`. `0` = Damping (soft e-stop); steering then stays blocked until `1` = Reset.
- **Modes:** only *move* lets the sticks walk or turn the dog. *stationary* and *freeze* block them. There is no *risky* mode here: flips, handstand and two-leg moves are only in the [keyboard menu](https://github.com/emmalieker/unitree-go2air-control-keyboard), locked by `ALLOW_RISKY`. The start mode (default stationary) is approved in the terminal.
- Use a clear area with nobody near the dog, and keep the physical remote in hand (L2+B = soft stop). Close the Unitree app, because only one WebRTC client can connect at a time.
- **Motion sickness.** Watching the video turn while you stand still can cause it ([Meta, Comfort](https://developers.meta.com/horizon/design/comfort/)). The panel is room-fixed by default, with passthrough around it and the ramps above. Stop at the first sign of discomfort.

## How it works

```
Go2 camera --WebRTC (unitree_webrtc_connect)--> Mac (this script) --JPEG over WebSocket--> Quest Browser (WebXR page)
Go2 <---- Move / StopMove / virtual remote ---- Mac <---- both sticks 30x/s + buttons ------ XRInputSource.gamepad
Go2 ----- sportmodestate (mode: sit, prone, damping) ---> Mac
```

All decisions are made on the Mac: dead zones, curve, ramps, modes, e-stop state and the dead-man. The page only draws the video and gauges, and reports the sticks and buttons.

## Steering module: `steer_sticks.py` (use it in your own app)

The stick maths lives in **`steer_sticks.py`**: both thumbsticks in, walking command out. It has no network code and needs only the Python standard library, so a race, a demo or your own script can import it. Its master values (`SWAP_STICKS`, dead zones, speed curve, maximum speeds, acceleration) are at the top of that file; `go2_metaquest3_handheld.py` keeps the safety side (modes, e-stop, dog state, dead-man) and decides when to send.

```python
import steer_sticks
steer = steer_sticks.StickSteer()                    # or StickSteer(MAX_FWD_MPS=0.5)
(tx, ty, tz), _ = steer.update({"right": (0.6, 0.0), "left": (0.0, -0.9)}, dt=0.05)  # raw WebXR axes
if steer.engaged:
    x, y, z = steer.ramp(0.05)                       # acceleration-limited Move (1008): m/s, m/s, rad/s
else:
    steer.stop()                                     # sticks centred: send StopMove
```

The sister repo [unitree-go2air-control-metaquest3-gyro](https://github.com/emmalieker/unitree-go2air-control-metaquest3-gyro) has `steer_tilt.py` with the same interface (`NAME`, `INPUT`, `MASTER`, `update`, `engaged`, `ramp`, `stop`, `hud`), so an app can swap one steering method for another.

## Setup

```bash
pip install -r requirements.txt
python3 go2_metaquest3_handheld.py
```

1. **First test, no dog and no headset:** leave the defaults (`CAMERA_SOURCE = 0`, `ROBOT_CONNECT = False`) and use the desktop test above.
2. **Headset:** open one of the two addresses above and press **Enter headset view**.
3. **With the dog:** set `CAMERA_SOURCE = "dog"` and `ROBOT_CONNECT = True`, setting `DRY_RUN = True` at first. Then set `DRY_RUN = False` and switch to *move* with `m` + `y`.

Ports 8445/8446 don't collide with the gaze (8443) or gyro (8444) scripts. All settings are master values at the top of the script; the stick values are at the top of `steer_sticks.py`.

## Test in the digital twin first

```bash
python run_with_twin.py      # macOS and Windows: starts the twin if none is running, then this script
```
Use your venv's Python, e.g. `~/.venvs/go2/bin/python run_with_twin.py` (macOS) or `..\.venv\Scripts\python run_with_twin.py` (Windows).

`run_with_twin.py` puts the twin's `twin_shim/` first on `PYTHONPATH` and sets `GO2_TWIN=1`. The script then applies `TWIN_PRESET`: twin camera, `ROBOT_CONNECT = True`, `DRY_RUN = False`. It refuses to start if the real `unitree_webrtc_connect` was loaded. Type `yes`, then press `m` + `y` in the Mac tab for move mode. If the twin lives somewhere else, set `TWIN_DIR=/path/to/unitree-go2air-digital-twin`.

## Use in the race

This script can be one of the steering methods of the [Go2 race](https://github.com/emmalieker/unitree-go2air-race-metaquest3) (race v2.0.0 or newer). You do not start it yourself: the race referee starts it when a player picks **HANDHELD** in the race menu, and stops it again afterwards.

- The race hook is only active when the referee sets `GO2_RACE=1`. It then loads `race_link.py` and `race_hud.js` from the race folder (`GO2_RACE_DIR`). Run on its own, the script behaves exactly as before.
- In the race, steering is locked until GO, the race display (ready text, clock, laps, checkpoints, results) is drawn on top of this page, and the referee sets the ports, the twin address and the mode.
- Ready = hold **both triggers (half pull is enough; both grips also work)** until the text has filled green. Click **both sticks** = back to the race menu.

## Requirements

Go2 Air (tested family: firmware < 1.1.12, Wi-Fi STA mode), macOS or Windows, Python 3 (3.13 recommended), and a Meta Quest 3 with Touch Plus controllers and Quest Browser. Connection and video use [unitree_webrtc_connect](https://github.com/legion1581/unitree_webrtc_connect). The controller message format comes from [legion1581/unitree_ui – remote-control.md](https://github.com/legion1581/unitree_ui/blob/main/docs/remote-control.md).

## License

MIT. See [LICENSE](LICENSE) and [CITATION.cff](CITATION.cff).
