---
name: drivetrain
description: Add the parts that carry motion to the ground or between shafts - wheels with a separate soft tyre (TPU tread on a hard rim, printed fused or stretched on), shafts and the holes that grip them (round, D, double-D, hex, common motor shafts), universal joints and drive shafts between shafts that are not in line - from the drive library. Use when the user wants wheels, tyres, treads on a wheel, a rover or car chassis, an axle, a wheel or gear fixed to a motor shaft, a U-joint, universal joint, cardan or drive shaft, a rod end, heim joint, ball joint, tie rod, pushrod or bell crank, tank treads or tracks (hinged links round sprockets), a tracked or crawler base, or a joint that follows another by something other than a fixed ratio (a cam, a linkage).
---

# Wheels, shafts, universal joints, rod ends, tracks

Library: `model/drive.scad` (read its header: every module and helper). Recipes: `docs/patterns/wheels.md`,
`docs/patterns/rod-ends.md`, `docs/patterns/tracks.md`. Worked examples: `examples/wheel` (rim, TPU tyre, D axle), `examples/ujoint` (two
yokes and a cross in a frame), `examples/tierod` (a rod with a ball joint at each end, between a lever and a bell crank), `examples/track`
(26 links round two sprockets). Gears are the `gears` skill.

## 1. Ask what you cannot infer

- **What turns it.** A motor: which one, and measure its shaft (diameter, and across the flat). `shaft_of("N20")`
  and its neighbours are typical values, not the user's motor.
- **Does the wheel turn with the axle or on it?** With: a D, double-D or hex hole (`shaft_hole(..., fit = 0.15)`).
  On: a round hole 0.5 mm over, and something to stop it sliding off.
- **Tyre**: is there a flexible filament, and a printer with more than one filament? That decides fused
  (`"print_with"`) or stretched on (`fit = -0.3`). Offer a one-piece hard wheel if there is no TPU.
- **Shafts out of line**: by how many degrees at most. That is `bend`. Over 35, propose gears or a flexible shaft.

## 2. Model

Everything in the library is drawn about Z; a vehicle's axle runs along X, so lay parts over with one helper
(`module along_x() { rotate([0, 90, 0]) children(); }`) and keep the joint axis in the manifest the same.

- Wheel: two parts, `rim` (hard) and `tyre` (soft, its own filament). Same `d`, `w` and `tyre` in both calls.
- Axle: `shaft_rod`, or a `"kind": "bought"` steel rod when it carries weight (say so: printed axles shear).
- Universal joint: `yoke_in`, `cross`, `yoke_out` modelled in one straight line, plus the bearings that hold
  both shafts. The second yoke is `rotate([180, 0, 90])` of the first.

## 3. Manifest

- Wheel: one revolute joint on the axle; rim a child of the axle; tyre a child of the rim, with
  `"print_with": "rim"` when fused. The tyre's filament entry says TPU and what it bonds to.
- Universal joint: a chain of three revolute joints about the joint's centre (the first shaft, the first
  yoke's pins, the cross's other pins), the last two `coupled` to the first by `"table": "$cross_table"` and
  `"$out_table"` with `"period": 360`. The model prints the tables: `ujoint_cross_table(bend)`,
  `ujoint_out_table(bend)`. `"check_steps": 36` on the driving joint.
- Anything else that follows a joint by a curve (a cam follower, a linkage): the same `"table"` coupling, the
  table worked out in OpenSCAD.

## Tracks

Follow `docs/patterns/tracks.md`. In short: pick `pitch`, an even `teeth`, and `links` with `links - teeth`
even; put the axles `track_centres(...)` apart; give each sprocket its own `track_turn("a" / "b", ...)`. In the
manifest the loop is one reference part (`"flexure": true, "print": false`) and one `link` part is the print,
`"print": {"qty": "$links"}`, placed in a straight run. Add the pins as a hardware line. Say plainly that the
viewer turns the sprockets but draws the track still, and that the teeth-in-windows fit is proved by the
library's tests, not by this model's check. Road wheels and a way to tension the track are the model's to add.

## 4. Check, look, tell

`python -m studio.check`, then a render.

| Report | Means |
|---|---|
| axle and rim overlap | hole section or flat does not match the shaft |
| "tyre is flexible: squeezed against rim" (a note) | expected for a stretched-on tyre; not for a fused one |
| second yoke overlaps its bearing part-way round | table, axis or `bend` wrong: the three axes must be the ones at rest |
| build stops at `flex_check` | yoke ears too stiff to spring over the cross in that filament |
| a ball overlaps its pin or lever part-way through | a rod end's table or axis is wrong, or the ball's own two turns are missing |
| build stops at "the rod leans" | a pin leans further in its eye than `rod_end_tilt` allows: shorter travel, or a bigger ball on a thinner pin |

**Rod ends** (a link between things that do not move in one plane): follow `docs/patterns/rod-ends.md`. The rod
and its balls print in place; the rod gets a list of two joints about one ball, each ball a list of two about
its own centre, all `coupled` by tables the model prints; `"check_steps"` on the driving joint.

Tell the user: one universal joint alone turns unevenly (twice a turn); a drive shaft needs two, with the
middle shaft's yokes in the same plane and the end shafts parallel. Printed joints and shafts are for light
duty. Fits (`fit`, `shaft_fit`, a rod end's `gap`) are typical values: print one wheel hub, one yoke or one rod end
before the set.

## Printing

Wheels flat. A D or hex hole upright, never as a bridge. Yokes ears-up. TPU tyre: slow, no retraction
tricks; fused to PETG it holds, to PLA less well (`filaments` skill for the plan).
