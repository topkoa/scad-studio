---
name: logic
description: Add or change the control software that drives a model (servos, motors, lights, buttons, sensors, behaviours) and simulate it in the viewer, so the same code later runs on the real hardware. Use when the model is an animatronic, robot, gadget or prop run by code, when the user asks how it should behave, or asks to simulate or test the logic.
---

# Control software and its simulation

The model's own code runs on a virtual rig inside the viewer server, and the viewer draws what the actuators
actually do (range- and speed-limited), not what the code asked for. The same `control/` package later runs
on the device with a hardware driver. Worked example: `examples/waver/` (read `model/studio.json`,
`control/main.py`, `control/behaviors/`). Runtime: `studio/sim/rig.py`. Recipes: `docs/patterns/`
(`behaviours.md`, `inputs.md`, `led-indicator.md`, `servo-linkage.md`, `safety-limits.md`,
`hardware-driver.md`, `porting-firmware.md`).

Not every model needs this. Static things and things moved by hand stop at the `motion` skill.

## 1. Find out what it has and what it should do

Ask only what you can't infer:

- Actuators: what kind (hobby servo, stepper, DC motor, solenoid), how many, what each moves, real range and
  speed if known (a typical hobby servo: 180 degrees, about 300-500 degrees a second).
- Inputs: buttons, switches, sensors (distance, light, sound...). What does each one mean to the behaviour?
- Indicators: LEDs, and which part of the model lights up.
- Behaviours: what it does when left alone, what each input triggers, how it returns.
- Target hardware: Raspberry Pi / other Linux board (the Python runs as it is), or a microcontroller
  (the Python is then the executable spec; see `docs/patterns/porting-firmware.md`).

## 2. Describe the hardware in the manifest

```json
"actuators": [{"id": "arm_servo", "label": "Arm servo", "type": "servo", "range": [0, 180], "rest": 90,
               "speed": 360, "drives": "arm_angle", "map": {"linear": [[0, -80], [180, 80]]},
               "hw": {"channel": 0, "pulse_us": [500, 2500]}}],
"inputs": [{"id": "wave", "type": "button", "label": "Wave!"},
           {"id": "distance", "type": "range", "label": "Distance (mm)", "min": 0, "max": 2000, "value": 2000},
           {"id": "armed", "type": "toggle", "label": "Armed"}],
"indicators": [{"id": "light", "part": "lens", "type": "rgb", "hw": {"pin": 18}}],
"control": {"module": "control.main", "hz": 50, "modes": ["idle", "wave"]}
```

- Each actuator `drives` a joint (which must exist: `motion` skill). `map.linear` is a table of
  [actuator value, joint value] pairs, straight lines between. No `map`: the joint equals the actuator value.
- `range` and `speed` (units per second) are the truth the simulator enforces. Use the real part's numbers.
- A linkage a straight-line table can't describe: copy `studio/templates/control/kinematics.py.example` to
  `control/kinematics.py` and write `joints(actuators, joints)`. Geometry numbers come from the model
  (`studio_values` -> `out/view/manifest.json` `values`), not typed in twice.
- `hw` is free-form wiring information for the hardware driver; the simulator ignores it.
- A "manual" mode is always added: the viewer then shows a slider per actuator and the code is paused.

## 3. Write the code

First time: copy `studio/templates/control/` to `control/` in the project root.

- `control/main.py` — `class Controller` with `setup(io)` and `tick(dt, io)`. Picks a behaviour per mode.
- `control/behaviors/<mode>.py` — one small class per mode: `enter(io)`, `tick(dt, io)`.
- `control/drivers_hw.py` — real hardware, same three methods as the virtual driver. Later.

The whole interface is `io`:

| | |
|---|---|
| `io.read("id")` | input value now (button / toggle: 0 or 1) |
| `io.pressed("id")` | True for one tick per button press |
| `io.write("id", value)` | ask an actuator to go there |
| `io.actuator("id")` | where it actually is (lags, clamps) |
| `io.led("id", "#rrggbb")` | set an indicator ((r, g, b) or None also fine) |
| `io.mode`, `io.set_mode("name")` | current mode; switch it |
| `io.time`, `dt` | seconds since start; seconds since last tick |
| `io.log("text")` | line in the viewer's log |

Rules for behaviour code: never sleep, block or loop waiting; keep state on `self` and advance it by `dt`
each tick. No hardware imports outside `drivers_hw.py`. Use ids from the manifest only (a wrong id raises
at once, and the viewer shows the traceback).

## 4. Run it

- Viewer: with `python -m studio.server` running, saving a `control/*.py` file reloads the code in place.
  The panel shows modes, inputs to poke, actuator bars (thin line = asked for, thick = actual, red = the code
  asked for something outside the range) and the log.
- Without a browser: `python -m studio.sim.run --seconds 5 --press wave` prints state once a second and
  exits non-zero with the traceback if the code raises. Or `curl -s http://127.0.0.1:8770/api/state`, and
  POST `/api/input {"id", "value"}`, `/api/mode {"mode"}`, `/api/actuator {"id": value}`
  (with `-H "Content-Type: application/json"`: the server refuses anything else).
- `python -m studio.check` now sweeps each actuator through its range (through your kinematics), so a
  servo that can drive the mechanism into itself is reported.

Verify each behaviour the user described by driving the inputs and reading the state, before saying it works.

## 5. On the real thing

Write `control/drivers_hw.py` for the actual board (`docs/patterns/hardware-driver.md`), copy the repository
to the device and run `python -m studio.sim.run --hw`. It needs only the standard library plus whatever the
driver imports. Calibration (which pulse width is which angle) belongs in the actuator's `hw` field.

First power-up, finding each actuator's real limits on the bench (`python -m studio.sim.calibrate`) and
starting at boot (`python -m studio.sim.service`): `bring-up` skill. Safe ranges from the geometry before
that: `python -m studio.limits` (`limits` skill).
