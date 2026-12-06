# Hinge (revolute joint)

**Use for** anything turning about a fixed axis: lid, door, flap, lever, wheel, knob.
Working example: `model/` as shipped.

## OpenSCAD

```openscad
// spec.scad
hinge_pos = [0, box.y / 2 + hinge_d / 2 + 0.5, box.z + lid_t / 2];   // a point on the axis

// parts.scad
lid_open = 0;                                             // joint variable = joint id
studio_values = [["hinge_pos", hinge_pos]];
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

module lid() { ... }                                       // drawn closed, where it sits
module lid_pose() { translate(hinge_pos) rotate([-lid_open, 0, 0]) translate(-hinge_pos) children(); }
// assembly branch:  color("#6ea8d8") lid_pose() lid();
```

## Manifest

```json
"parts": [{"name": "lid", "parent": "base",
           "joint": {"id": "lid_open", "type": "revolute", "origin": "$hinge_pos", "axis": [-1, 0, 0]}}],
"joints": {"lid_open": {"label": "Lid", "min": 0, "max": 110, "rest": 0, "unit": "deg"}}
```

## Getting it right

- **Direction.** Positive values turn by the right-hand rule about `axis`. Opens the wrong way: negate the
  axis (and the sign in the pose module).
- **Where the axis goes.** A lid that lies flat on a rim needs its axis outside the rim's back edge and at or
  above the lid's mid-height, or its back edge digs into the wall as it opens. `studio.check` shows this as
  an overlap at the middle or max pose.
- **Knuckles.** Alternate them between the two parts with 0.3-0.5 mm side gaps. Pin hole: +0.2 mm in the
  part that holds the pin, +0.5 mm in the part that turns.
- **Printing.** A knuckle hanging off a wall needs a 45 degree gusset under it (`hull()` down to the wall).
- **A pin or screw on the axis** is its own part, parented to whichever side holds it; no joint.
- **Continuous rotation** (wheel): `"min": 0, "max": 360` and an animation with `"loop": true`.
