# Gears: spur gears, rack and pinion, worm and wheel

**Use for** turning one thing with another at a fixed ratio through teeth: a reduction, a crank that moves a
slide, a worm that holds its place. Library: `model/gears.scad`. Working example: `examples/gears`.
(For followers without teeth, a belt, two doors that open together, a mirrored pair, see the end.)

**Don't use for** loads that matter, speed, or precision: printed teeth are rough and wear. Buy metal or
moulded gears and model them as bought parts.

## Shape

```openscad
use <gears.scad>
gear_spur(m = 1.5, teeth = 20, h = 6, bore = 5.6, turn = 0);       // axis Z, on Z = 0; a tooth along +X at turn 0
gear_rack(m = 1.5, teeth = 14, h = 6, back = 4);                   // along X, teeth toward +Y, a gap at X = 0
gear_worm(m = 1.5, d = 12, length = 24, ends = [9, 5]);            // along X, centred; plain ends for bearings
gear_worm_wheel(m = 1.5, teeth = 20, h = 6, worm_d = 12, bore = 5.6);   // axis Z, its middle on Z = 0
```

| | |
|---|---|
| Module `m` | pitch diameter / teeth. Gears mesh only with the same module. 1 to 2 for a 0.4 mm nozzle |
| Teeth | 12 or more. Fewer: real gears are undercut there and this drawing is not, so tips dig into roots. `pressure = 25` on both gets down to about 9 |
| Axle to axle | `gear_centres(m, teeth_a, teeth_b)`: half the sum of the pitch diameters, plus 0.15 |
| Pinion to rack | `rack_offset(m, teeth)` from the axle to the rack's pitch line (its Y = 0) |
| Wheel to worm | `worm_centres(m, teeth, worm_d)` |
| Phase | one gear `turn = gear_tooth_turn(teeth, toward)`, its mate `gear_gap_turn(teeth, toward)`; `toward` is the direction to the other, in degrees from +X |
| `slack` | each tooth is thinned by this (0.15; 0.3 on a worm wheel). Raise it if printed gears bind |
| Worm `d` | its pitch diameter. Bigger is stronger and slopes less. At least `2.5 m + 4` |
| Worm `starts` | 2 or more: faster, and the wheel may then be able to turn the worm |

## Manifest

A joint per gear, followers coupled to the driver, ratios printed by the model:

```json
"parts": [
  {"name": "pinion", "parent": "plate", "joint": {"id": "crank", "type": "revolute", "origin": "$pinion_axle", "axis": [0, 0, 1]}},
  {"name": "gear",   "parent": "plate", "joint": {"id": "gear_turn", "type": "revolute", "origin": "$gear_axle", "axis": [0, 0, 1]}},
  {"name": "rack",   "parent": "plate", "joint": {"id": "rack_slide", "type": "prismatic", "axis": [1, 0, 0]}}
],
"joints": {"crank": {"min": -100, "max": 100, "rest": 0, "unit": "deg", "check_steps": 40},
           "gear_turn": {"min": -100, "max": 100, "rest": 0}, "rack_slide": {"min": -40, "max": 40, "rest": 0, "unit": "mm"}},
"coupled": [{"joint": "gear_turn", "from": "crank", "ratio": "$gear_ratio"},
            {"joint": "rack_slide", "from": "crank", "ratio": "$rack_ratio"}]
```

| Pair | Ratio (follower per unit of driver) |
|---|---|
| Two gears | `gear_ratio(teeth_from, teeth_to)` = -from / to: they turn opposite ways |
| Rack on a pinion | `rack_ratio(m, teeth)` mm per degree |
| Wheel on a worm | `worm_ratio(teeth, starts)` = -starts / teeth |
| Belt or chain | +teeth_a / teeth_b, typed in |
| Mirrored pair, two doors | -1, or 1 with mirrored axes |

A coupled joint gets no slider; it is `driver x ratio + offset`.

## Proving the mesh

`"check_steps": 40` on the driving joint makes `studio.check` try 40 positions through its travel on top of
the ends and the middle. With real tooth shapes that is a proof: a tooth meeting a tooth, a ratio with the
wrong sign, axles too close or a rack a quarter tooth out all show up as an overlap, with where and at which
position. Without `check_steps`, a wheel turning the wrong way can pass.

In OpenSCAD's own preview, pose a follower with the same helper: `rotate([0, 0, crank * gear_ratio(pinion_n, gear_n)])`.

## Printing

- Flat on the bed, axis upright. A worm stands on end.
- Bores 0.5 to 0.6 mm over the axle for a gear that spins on a post.
- Teeth that carry load: more walls, not more infill.
- Print one meshing pair before a whole train. Too tight: raise `slack`, or `extra` in the centre distance.

## Pitfalls

- Two modules in one train. They do not mesh, however close the pitch looks.
- Phase forgotten: both gears with a tooth along the line between them. The check fails at rest.
- A worm wheel is drawn as a spur gear with slanted teeth: fine for light duty, point contact, wears. It is not
  a throated wheel.
- A part of your own named like a library module hides it (OpenSCAD takes the nearest). The library's names
  all start with `gear_` for that reason: do not name a part `gear_rack`.
- Expecting a single-start worm to be driven from the wheel. It locks; that is often the point.
