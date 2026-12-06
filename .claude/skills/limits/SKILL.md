---
name: limits
description: Find how far each joint can really travel before parts collide, and set joint and actuator ranges from that instead of guessing. Use when the user asks how far something can open, turn or slide, what the safe range of a servo is, where the hard stops are, or after a change to a moving part's shape.
---

# Real travel limits

```
python -m studio.limits                 # is each declared range clear all the way?
python -m studio.limits --beyond 30     # ... and how much further could it go before something touches
python -m studio.limits --joint lid_open --steps 96
```

Each free joint is swept from rest toward both ends with the others at rest; the first contact is narrowed
down to a sixteenth of a step. Output per joint:

```
lid_open: declared 0 to 110 deg, clear 0 to 150; low stop at -0.14 (base meets lid, 0.14 past the declared end);
          nothing in the way up to 40 past the high end
arm_angle: ... high stop at 102.08 (arm meets lens, 22.08 past the declared end); actuator arm_servo: 0.0 to 180.0
```

Writes `out/limits.json`. Exit 1 when a declared range is not clear.

## Using the numbers

- **Stop inside the declared range** (`NOT CLEAR`): either the geometry is wrong (fix it; `check` skill shows
  where) or the range is: set the joint's `min` / `max` just inside the stop.
- **Stop past the declared end**: that distance is the margin. A servo should stop a few degrees before a
  hard stop, never on it: keep 3 to 5 degrees, 1 mm for slides. If the user wants more travel, there it is.
- **Nothing in the way**: the range is limited by choice, not by the parts. Say so; nothing to change.
- **Actuator range**: where a straight-line map drives the joint, the matching actuator values are printed.
  Put them in the actuator's `"range"`: the simulator and the real driver both clamp to it
  (`docs/patterns/safety-limits.md`). On the bench, confirm with `python -m studio.sim.calibrate` (`bring-up`
  skill).
- Nothing is edited for you: change `joints` (and `actuators`) in `model/studio.json`, then
  `python -m studio.check`.

## Limits of the check

One joint at a time, the rest at rest: two joints that only clash together are found by `studio.check`'s
combined poses, not here. Coupled joints follow their source. Joints marked `"driven"` are skipped.
Flexible parts count as rigid. Cables are not parts: see the `wiring` skill.
