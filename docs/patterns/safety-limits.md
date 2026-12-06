# Limits: keeping a mechanism from hurting itself

**Use for** every model with actuators. The rig enforces limits *between* the behaviour code and the
hardware, so no behaviour bug can drive a servo into the frame.

## What the rig does (studio/sim/rig.py)

Every tick, for each actuator:

1. takes the target the code wrote,
2. clamps it to `range`,
3. moves the commanded value toward it by at most `speed * dt`,
4. sends that value to the driver (virtual or real).

So `range` and `speed` in the manifest are not documentation; they are the limiter, in the simulator and on
the device alike. The viewer marks an actuator red while the code is asking for something outside its range.

## Setting the numbers

```json
{"id": "jaw_servo", "type": "servo", "range": [62, 118], "rest": 70, "speed": 300, ...}
```

- **`range`** is the *mechanism's* safe travel in actuator units, not the servo's full 0-180. Find it with
  `python -m studio.check`: it sweeps each actuator over its range through the kinematics and reports any
  collision with the pose. Narrow the range until it passes, with a degree or two to spare.
- **`speed`**: at most the real part's speed (datasheet: "0.16 s / 60 degrees" = 375 degrees a second, less
  under load). Lower it for heavy or delicate motion; the code doesn't have to ramp anything itself.
- **`rest`**: a pose that is safe to jump to at power-on, when nobody knows where the mechanism is.

## Limits that depend on other actuators

Two actuators that are each safe alone can clash together. Options, best first:

1. Change the geometry so no combination clashes (the checker tries all end combinations for up to three
   actuators).
2. Put the rule in one place the behaviours can't bypass: a function in `control/main.py` that every
   behaviour calls instead of `io.write`, e.g. `safe_write(io, pan, tilt)` that reduces tilt near the pan
   extremes.

## On the device

- **Power-on jump**: servos snap to the first command. Start at `rest`, and make `rest` close to where the
  thing is left when switched off.
- **Lost control**: `Driver.close()` should leave outputs safe (servos limp or parked, motors off). The rig
  calls it on exit.
- **Stall**: a hobby servo held against a stop overheats. If the checker passes but the real one buzzes at
  an end, the real travel is shorter than the CAD's: measure and narrow `range`.
- **Calibration** (which pulse is which angle) lives in the actuator's `hw` field, per unit, not in
  behaviour code.
