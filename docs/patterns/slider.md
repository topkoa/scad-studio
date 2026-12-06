# Slider (prismatic joint)

**Use for** straight-line motion: drawer, sliding lid, latch bolt, piston, telescoping tube, push button.

## OpenSCAD

```openscad
drawer_out = 0;                                   // mm, joint variable
module drawer() { ... }                           // drawn fully in
// assembly branch:  translate([0, -drawer_out, 0]) drawer();
```

## Manifest

```json
"parts": [{"name": "drawer", "parent": "case", "explode": [0, -90, 0],
           "joint": {"id": "drawer_out", "type": "prismatic", "axis": [0, -1, 0]}}],
"joints": {"drawer_out": {"label": "Drawer", "min": 0, "max": 60, "rest": 0, "unit": "mm"}}
```

No `origin`: the part moves `value` mm along `axis` (the axis is normalised for you).

## Getting it right

- **Clearance all round**: 0.3 mm a side for a printed slide, more for long ones. Zero-gap faces show up in
  `studio.check` as overlap, or pass and then bind in real life.
- **Travel limit**: set `max` to where a real stop is (a lip, a pin in a slot). If nothing stops it, add
  the stop to the CAD rather than only limiting the slider.
- **Explode along the same axis**, further than `max`, so the pull-apart view reads as "slides out".
- **Rails**: a dovetail or T-slot keeps a sliding lid captive; draw the rail with a 45 degree underside so
  it prints without support.
