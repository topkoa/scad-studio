# Wheels, shafts and universal joints

**Use for** anything that rolls or is turned by a shaft: a wheel with a grippy tyre, a wheel or gear fixed to a
motor shaft, two shafts that are not in line. Library: `model/drive.scad`. Working examples: `examples/wheel`,
`examples/ujoint`.

**Don't use for** real loads or speed. Printed shafts twist and shear along their layers: for anything that
carries weight use a steel rod or screw as the axle and print only the wheel.

## Shafts, and the holes that grip them

```openscad
use <drive.scad>
axle = [5, "d", 4.2];                                     // diameter, section, flat
shaft_rod(axle[0], 30, axle[1], axle[2]);                 // SOLID, about Z from Z = 0
shaft_hole(axle[0], 8, axle[1], axle[2], fit = 0.15);     // CUTTER, in difference()
motor = shaft_of("N20");                                  // a common motor's shaft: [3, "d", 2.5]
```

| Section | `flat` means | For |
|---|---|---|
| `"round"` | - | an axle something spins on. Hole 0.5 mm over |
| `"d"` | from the flat across to the far side | most small motors |
| `"dd"` | between the two flats | gearbox motors, steppers |
| `"hex"` | (d is across the flats) | a printed shaft that must carry torque |

A part that turns **with** its shaft needs a section that is not round (fit 0.1 to 0.2: a push fit) or a screw
through the hub. A part that spins **on** a fixed axle needs a round hole with room. The motor sizes in
`shaft_of` are typical values: measure the shaft.

## A wheel with a tyre

```openscad
module rim()  { wheel_rim(60, 16, tyre = 4, shaft = axle); }             // hard: hub, spokes, rim with a key
module tyre() { wheel_tyre(60, 16, tyre = 4, tread = "blocks"); }        // soft: its own part
```

The rim has a raised key round its middle and the tyre a groove for it, so the tyre cannot walk off sideways.
`tread`: `"blocks"`, `"bars"`, `"ribs"`, `"smooth"`. The diameter is over the tread.

```json
"filaments": {"rubber": {"label": "Black TPU 95A", "material": "TPU", "color": "#2b2b2e", "slot": 3}},
"parts": [{"name": "rim", "filament": "yellow", "parent": "axle"},
          {"name": "tyre", "filament": "rubber", "parent": "rim", "print_with": "rim"}]
```

| | Printed together | Printed apart |
|---|---|---|
| Printer | more than one filament | any |
| Manifest | tyre `"print_with": "rim"` | no `print_with`: two objects |
| `wheel_tyre(fit = ...)` | 0: fused to the rim | -0.3 or so: smaller than the rim, stretched on |
| The check says | nothing: they meet exactly | a note: "tyre is flexible: squeezed against rim" |
| Watch for | TPU holds to PETG well, to PLA less | a tyre too tight to get on: print one first |

Print a wheel lying flat. The key's sides slope at 45 degrees so nothing needs support.

## A universal joint

```openscad
module yoke_in()  { ujoint_yoke(20, bend, shaft, stub); }                       // ears on +-X, shaft down -Z
module cross()    { ujoint_cross(20); }
module yoke_out() { rotate([180, 0, 90]) ujoint_yoke(20, bend, shaft, stub); }  // the same part, turned over and a quarter round
```

Model the three in a straight line through the joint's centre. `bend` is the most the shafts will ever be out
of line (25 is comfortable, 35 about the limit): the yokes are made deep enough to clear at that angle.

The manifest is a chain, each part a child of the one before, each turning about the centre:

```json
{"name": "yoke_in",  "parent": "frame",   "joint": {"id": "spin", "type": "revolute", "origin": "$centre", "axis": [1, 0, 0]}},
{"name": "cross",    "parent": "yoke_in", "joint": {"id": "cross_tilt", "type": "revolute", "origin": "$centre", "axis": [0, 1, 0]}},
{"name": "yoke_out", "parent": "cross",   "joint": {"id": "out_tilt", "type": "revolute", "origin": "$centre", "axis": [0, 0, 1]}}
"coupled": [{"joint": "cross_tilt", "from": "spin", "table": "$cross_table", "period": 360},
            {"joint": "out_tilt",   "from": "spin", "table": "$out_table",   "period": 360}]
```

The axes are: the first shaft, the first yoke's pins, the cross's other pins, as they lie at rest. The two
followers are not a fixed ratio of `spin`; they are read off tables the model prints
(`ujoint_cross_table(bend)`, `ujoint_out_table(bend)`). Whatever is fixed to the second yoke (a wheel, another
shaft) is its child and comes along.

Give `spin` `"check_steps"` and model the bearing that holds the second shaft: `studio.check` then turns the
joint and the shaft has to stay in its hole. That is the proof the axes and tables are right.

It goes together by springing the ears over the cross's pins. `ujoint_snap_strain(d, bend)` is what that asks
of the ears; put `flex_check("yoke ears", ujoint_snap_strain(d, bend), material)` in the model
(`flexures.scad`). PLA ears snap.

**A drive shaft** with a joint at each end: the middle shaft is one part with a yoke at both ends, **the two
yokes in the same plane**, and the end shafts parallel. Then the second joint undoes the unevenness of the
first and the output turns evenly. One joint alone speeds up and slows down twice a turn, more the bigger
the bend.

## A follower by table (cams, linkages, anything not a fixed ratio)

`"coupled": [{"joint", "from", "table": [[x, y], ...] or "$name", "period"}]`: the joint is read off the table
at the driver's value, straight lines between the points, held flat past the ends; `period` wraps the driver
round. Work the table out in OpenSCAD and print it through `studio_values`. The viewer, the collision check
and `studio.limits` all read the same table.

## Pitfalls

- A round hole on a round shaft and nothing else: the wheel spins on the shaft.
- A D hole printed with the flat as a bridge: it sags and the shaft will not go in. Print the hole upright.
- Yokes of a drive shaft a quarter turn out of phase: the unevenness doubles instead of cancelling.
- A part of your own called `tyre` or `rim` is fine; the library's names all start `wheel_`, `shaft_`, `ujoint_`.
