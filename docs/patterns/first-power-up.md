# First power-up: from the simulator to the real thing

**Use for** the first time a software-driven model is powered, and whenever a servo, horn or linkage is
changed. Skill: `bring-up`. Low voltage only: batteries, USB, servo supplies.

## Before power

- [ ] The code runs clean in the simulator: `python -m studio.sim.run --seconds 5`
- [ ] Every joint's declared range is clear, with margin: `python -m studio.limits --beyond 20`
- [ ] Wiring checked against the table (`out/wiring/wiring.md`), by a second look if possible
- [ ] Servos on their own supply, grounds joined; no motor powered from a logic pin
- [ ] Supply voltage measured before anything is plugged into it
- [ ] Horns and linkages **off**: the first movement is always of a bare servo
- [ ] A way to cut power within reach

## First movement

```
python -m studio.sim.calibrate arm_servo --hw
```

One actuator, nothing else running. It goes to its rest value and then moves only when told: `+`, `-`,
`++`, `--`, a number, `step 0.5`.

- [ ] Each servo turns the way the viewer shows for the same command. If not: flip it in the driver.
- [ ] Nothing gets warm sitting still.

## Limits

With the servo at rest, fit the horn so the mechanism is in its rest pose. Then jog toward each end in small
steps:

- [ ] Stop where you want the travel to end, before anything binds. `min` / `max` records it.
- [ ] Back off 3 to 5 degrees from any hard stop: a servo held against one draws its stall current and cooks.
- [ ] `rest`, then `save`: it prints the `"range"` and `"rest"` for the manifest.
- [ ] Put them in `model/studio.json`, check the actuator's `map`, run `python -m studio.limits` and
      `python -m studio.check`. The viewer now shows the real travel, and the rig will never command past it.

## Full run

```
python -m studio.sim.run --hw
```

- [ ] One whole cycle of every behaviour, watched.
- [ ] Motion that lags the viewer: the actuator's `speed` in the manifest is too high for this servo.
- [ ] Ctrl+C leaves everything limp and dark (the driver's `close()`).
- [ ] Ten minutes of running, then feel the servos and the regulator.

## Start at boot

Last, when all of the above is right:

```
python -m studio.sim.service --user <user>
```

writes `out/<name>.service` and prints the commands to install it, watch it and turn it off. Run it on the
device. The service restarts the code if it stops, five seconds apart.

## When it goes wrong

Power off first. One change at a time. The usual causes, in order: a wire in the wrong place; the wrong
channel or pin in `hw`; a horn fitted a spline off; a range wider than the mechanism; a supply that sags when
the servos move (brown-outs look like random resets).
