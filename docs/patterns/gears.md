# Gears and other fixed-ratio followers (coupled joints)

**Use for** a joint whose value is always another joint's times a constant: meshed gears, belt and pulleys,
a rack on a pinion, two doors that open together, a mirrored left/right pair.

## Manifest

```json
"parts": [
  {"name": "gear_a", "parent": "frame", "joint": {"id": "turn_a", "type": "revolute", "origin": "$axle_a", "axis": [0, 1, 0]}},
  {"name": "gear_b", "parent": "frame", "joint": {"id": "turn_b", "type": "revolute", "origin": "$axle_b", "axis": [0, 1, 0]}}
],
"joints": {"turn_a": {"min": 0, "max": 360, "rest": 0, "unit": "deg"},
           "turn_b": {"min": -720, "max": 720, "rest": 0, "unit": "deg"}},
"coupled": [{"joint": "turn_b", "from": "turn_a", "ratio": -2, "offset": 0}]
```

`turn_b` gets no slider; it is `turn_a * ratio + offset`.

- Meshed gears: `ratio = -teeth_a / teeth_b` (they turn opposite ways).
- Belt or chain: `ratio = +teeth_a / teeth_b`.
- Rack and pinion (rack is prismatic, mm): `ratio = pi * pitch_diameter / 360` mm per degree.
- Mirrored pair: `ratio = -1`, or `1` with mirrored axes.

In OpenSCAD's assembly preview, compute the follower the same way: `turn_b = turn_a * -2;` won't work as a
`-D` override target, so write the pose as `rotate([0, turn_a * ratio_ab, 0])` using a `ratio_ab` variable
from `spec.scad`.

## Getting it right

- **Tooth phase.** Teeth must sit in gaps at rest. Use `offset` (half a tooth = `180 / teeth_b` degrees) or
  rotate one gear's geometry.
- **Centre distance** = (pitch_d_a + pitch_d_b) / 2, plus about 0.1-0.2 mm for printed gears.
- **The checker and teeth.** `studio.check` samples min / middle / max only, so it won't prove meshing
  through a whole turn; tooth tips touching at one sample is normal. For gear pairs, list them in
  `allow_overlap` and judge the mesh by eye in the viewer's animation.
- There is no gear generator in the template. Simple spur gears: write an involute module, or use a library
  such as BOSL2 (`include <BOSL2/std.scad>` and `include <BOSL2/gears.scad>`) if it is installed.
