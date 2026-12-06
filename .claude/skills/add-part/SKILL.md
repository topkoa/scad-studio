---
name: add-part
description: Add, rename, split or remove a part in the model so the OpenSCAD files and the manifest stay in step. Use when the user asks for a new piece, a bought component (screw, servo, bearing) to be shown, or a part to be divided or dropped.
---

# Add a part

A part exists in three places. Do all three, or the export fails (which is the point).

1. **Dimensions** — `model/spec.scad`: named variables for its sizes and where it sits.
2. **Geometry** — `model/parts.scad`:
   - `module <name>() { ... }`, drawn where it sits in the assembly, at rest;
   - a dispatch row: `else if (part == "<name>") <name>();`
   - a line in the `assembly` branch: `color("#rrggbb") <name>();` wrapped in its pose module if it moves;
   - update the selector comment at the top (`// assembly | base | ...`).
3. **Manifest** — `model/studio.json`, in `parts`:
   `{"name": "<name>", "label": "...", "color": "#rrggbb", "group": "...", "parent": "<part it rides on>",
     "explode": [dx, dy, dz]}`
   - `parent`: the part it is fixed to or hinged on. A child moves with its parent's joint.
   - `explode`: how far (mm) and which way it comes off in the pull-apart view, along the way it is assembled.
   - Moves on its own: add a `joint` (see the `motion` skill).
   - Add it to an assembly step in `steps` if the model has them.

Variations:

- **Bought part** (screw, servo, bearing, board): `"kind": "bought"` — shown in the viewer and collision
  checked, never sent to print. Model it as its real envelope from the datasheet. Put measured sizes in
  `spec.scad` with a comment saying where the numbers came from. `"metal": true` makes it look metallic.
- **Left / right pair**: design the right one; `mirror([1, 0, 0])` it in a second module (`<name>_l`), or one
  printed part with `"print": {"qty": 2}` if the two are identical, or `"print": {"mirror": true}` for a
  mirrored print file of a single modelled part.
- **Rename**: module, dispatch row, assembly line, manifest name, every `parent` and `steps` reference.
- **Remove**: all of the above, plus dimensions nothing else uses.
- **Big model**: split modules into more `.scad` files and `use <file.scad>` them from `parts.scad`, which
  stays the single dispatch. `include <spec.scad>` in each.

Then: `python -m studio.check`, render, look. New parts are where collisions come from.
