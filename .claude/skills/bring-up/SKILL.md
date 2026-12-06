---
name: bring-up
description: Take a software-driven model from simulation to the real hardware safely - first power-up checklist, finding each actuator's real limits on the bench, and starting the control code at boot. Use when the user has wired the electronics and wants to run it for real, asks how to calibrate a servo or set its limits, says the real thing moves differently from the viewer, or wants it to start by itself when powered.
---

# First power-up, calibration, start at boot

Card: `docs/patterns/first-power-up.md`. Driver: `docs/patterns/hardware-driver.md`. The control code itself:
`logic` skill. Low voltage only (batteries, USB, servo supplies).

## 1. Before power

Walk the user through it; don't skip steps because the simulation looked fine.

- The control code runs clean in the simulator: `python -m studio.sim.run --seconds 5`.
- Every actuator's `range` in the manifest is inside what the mechanism allows:
  `python -m studio.limits --beyond 20`, and keep a few degrees of margin.
- Wiring matches the table (`python -m studio.wiring`, `out/wiring/wiring.md`); servo power is its own
  supply with grounds joined; nothing powered from a logic pin.
- Horns and linkages **not yet attached** to the servos.

## 2. First power, mechanism disconnected

On the device, in the project folder:

```
python -m studio.sim.calibrate arm_servo --hw
```

It drives only that one actuator, straight to its rest value, then by typed commands: `+` `-` `++` `--`, a
number, `step 0.5`. The control code is not running. With the horn off, check the servo turns the way the
viewer shows; if not, flip it in the driver, not in the manifest (`hardware-driver.md`).

## 3. Find the real limits

Put the servo at its `rest` value, then fit the horn so the mechanism is at its rest pose. Now jog slowly
toward each end with small steps, a hand on the power:

- Stop when the mechanism reaches the end you want, before anything binds or buzzes. Type `min` or `max`.
- `rest` records where it should idle. `save` writes `out/calibration.json` and prints the `"range"` and
  `"rest"` lines for that actuator in `model/studio.json`.
- `--beyond N` allows going N past the declared range, for when the declared range was too cautious. A servo
  held against a hard stop overheats: back off 3 to 5 degrees from where it touches.

Put the numbers in the manifest yourself (it stays the one place limits live), check the actuator's `map`
still covers the new range, then `python -m studio.limits` and `python -m studio.check`. The viewer now
shows the travel the real thing has.

Without `--hw` the tool is a dry run that prints what it would send: use it to show the user the commands.

## 4. Run it

```
python -m studio.sim.run --hw                 # Ctrl+C stops it; the driver's close() leaves things safe
```

Watch one full cycle of each behaviour. If the real motion lags or overshoots where the viewer does not, the
actuator's `speed` in the manifest is wrong for this servo: measure and correct it.

## 5. Start at boot (Linux boards)

```
python -m studio.sim.service --user <user> [--mode idle]
```

Writes `out/<name>.service` with this folder and this Python filled in, and prints the three `sudo` commands
that install it, plus how to watch its output and how to turn it off. It installs nothing itself: the user
runs those commands. Run it on the device, not the PC. Do this last, once everything else is right: a fault
that starts itself at every boot is harder to fix.

## If something is wrong

Power off first. Then: the wiring table, the driver's `hw` settings (channel, pin, pulse widths), the
actuator's range. Change one thing at a time and go back to step 2.
