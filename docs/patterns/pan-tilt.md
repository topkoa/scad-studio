# Pan-tilt (a joint carried by another joint)

**Use for** stacked motion: a turret, a camera head, a robot arm's shoulder-elbow-wrist, a door with a
handle that turns.

## Manifest

```json
"parts": [
  {"name": "base"},
  {"name": "yoke",  "parent": "base", "joint": {"id": "pan",  "type": "revolute", "origin": "$pan_axis_pos",  "axis": [0, 0, 1]}},
  {"name": "head",  "parent": "yoke", "joint": {"id": "tilt", "type": "revolute", "origin": "$tilt_axis_pos", "axis": [1, 0, 0]}},
  {"name": "lens",  "parent": "head"}
],
"joints": {"pan":  {"min": -90, "max": 90, "rest": 0, "unit": "deg"},
           "tilt": {"min": -30, "max": 45, "rest": 0, "unit": "deg"}}
```

The chain is the `parent` links: `head` gets pan then tilt; `lens` rides on `head`.

**Every origin and axis is written for the rest pose** (all joints at `rest`). The viewer carries the tilt
axis round with the pan by itself. Don't try to pre-rotate anything.

## OpenSCAD preview

Nest the pose modules in the same order:

```openscad
module pan_pose()  { translate(pan_axis_pos)  rotate([0, 0, pan])  translate(-pan_axis_pos)  children(); }
module tilt_pose() { translate(tilt_axis_pos) rotate([tilt, 0, 0]) translate(-tilt_axis_pos) children(); }
// assembly:  base();  pan_pose() { yoke();  tilt_pose() { head(); lens(); } }
```

## Getting it right

- **Combined extremes collide when single ones don't.** With two or three joints `studio.check` also tries
  every combination of ends; with more, check the worrying combinations yourself with
  `studio.render --set pan=90 --set tilt=45`.
- **Cables** need slack through the whole range; route them through or near the axes.
- **Servos as parts**: the servo body belongs to the parent side, its horn to the moving side.
- Driving these with code: one actuator per joint (`logic` skill). If the actuators reach the head through
  rods rather than sitting on the axes, see [servo-linkage.md](servo-linkage.md).
