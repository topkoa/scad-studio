---
name: gears
description: Add gears to the model - meshing spur gears, a rack and pinion, a worm and its wheel - from the gears library, with the right spacing, tooth phase and ratios, and prove with the collision check that the teeth mesh through the whole travel. Use when the user wants gears, a gear train, a reduction or gear ratio, a rack and pinion, a worm drive or worm gear, a geared mechanism, or something turned by a crank or motor through teeth.
---

# Gears

Library: `model/gears.scad` (read its header: every module and helper is listed there). Recipe and the reasons:
`docs/patterns/gears.md`. Worked example: `examples/gears` (pinion, gear and rack; worm and wheel).

## 1. Decide with the user

- **What drives what, and the ratio wanted.** Teeth numbers follow: `ratio = teeth_driver / teeth_driven`.
  A worm gives `starts / teeth` in one stage and does not turn backwards (the wheel cannot drive the worm).
- **How much room.** Pitch diameter = module x teeth. Propose module 1.5 for hand-sized prints, 1 for small,
  2 and up for loads. 12 teeth or more per gear.
- **What turns them**: a knob, a crank, a motor or servo (then the `logic` skill drives the first joint).

## 2. Dimensions in `spec.scad`

The module (one for every gear that meshes), teeth numbers, thickness, and the axle positions worked out from
the library, never typed in:

```openscad
gear_at = [pinion_at.x, pinion_at.y + gear_centres(mod, pinion_n, gear_n)];   // axle to axle
rack_y  = pinion_at.y - rack_offset(mod, pinion_n);                           // the rack's pitch line
worm_y  = wheel_at.y - worm_centres(mod, wheel_n, worm_d);                    // the worm's axis
```

## 3. Parts

One part per gear, each modelled where it sits at rest. Of two that mesh, one gets a tooth toward the other
and the other a gap toward the first:

```openscad
use <gears.scad>
module pinion() { translate(pinion_at) gear_spur(mod, pinion_n, gear_h, bore = axle_d + bore_fit, turn = gear_tooth_turn(pinion_n, -90)); }
module gear()   { translate(gear_at)   gear_spur(mod, gear_n,   gear_h, bore = axle_d + bore_fit, turn = gear_gap_turn(gear_n, -90)); }
```

The angle is the direction to the mate, in degrees from +X. A rack has a gap at its own X = 0: put that under
the pinion's axle and give the pinion a tooth toward the rack. A worm has a thread at its middle on its +Y
side: give the wheel a gap toward it.

Something has to hold each gear: an axle post through the bore with 0.5 to 0.6 mm to spare, a fence behind a
rack, bearings or cradles for a worm's plain ends. Those are yours to model.

## 4. Manifest

Each gear gets a joint; the followers are `coupled` to the driver with ratios the model prints:

```openscad
studio_values = [..., ["gear_ratio", gear_ratio(pinion_n, gear_n)], ["rack_ratio", rack_ratio(mod, pinion_n)],
                 ["worm_ratio", worm_ratio(wheel_n)]];
```
```json
"joints":  {"crank": {"min": -100, "max": 100, "rest": 0, "unit": "deg", "check_steps": 40}, ...},
"coupled": [{"joint": "gear_turn", "from": "crank", "ratio": "$gear_ratio"},
            {"joint": "rack_slide", "from": "crank", "ratio": "$rack_ratio"}]
```

**Give the driving joint `"check_steps"`**: without it `studio.check` only tries the ends and the middle,
and teeth that clash in between go unseen. Pick a number that does not divide the travel into whole teeth
(40 over 200 degrees, not 36 over 360 for a 12-tooth gear), so different parts of the tooth are tried.

The ratio helpers' signs suit axles along +Z, a rack along +X on the pinion's -Y side, a worm along +X on the
wheel's -Y side. For another arrangement the sign may be the other way: the check tells you, because gears
turning against each other collide.

## 5. Check, look, tell

`python -m studio.check`, then `python -m studio.limits` (a rack's real travel before it runs off the pinion
or into something). Render a top view. Fix what the check reports:

| Report | Usually |
|---|---|
| overlap between two gears at rest | tooth on tooth: swap `gear_tooth_turn` / `gear_gap_turn` on one |
| overlap part-way through the travel | wrong ratio or its sign; or under 12 teeth (tips dig into roots) |
| overlap all the time, small | axles too close: use `gear_centres`, raise `extra` or `slack` |
| the rack hits something | its travel: `rack_ratio x degrees`; shorten the joint's range or move the obstacle |

Tell the user what the library cannot promise: the tooth form is right but printed teeth are rough, so
expect to run them in; the worm wheel is a slanted spur gear, good for light duty, not a throated wheel; and
`slack` and `extra` are typical values, so print one pair before the whole train (`fit-test` skill).

## Printing

Gears flat on the bed. A worm standing on end (`"print": {"up": [1, 0, 0]}` for one modelled along X).
More walls rather than more infill for teeth that carry load (`print` skill, settings classes).
