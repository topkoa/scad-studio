---
name: motion
description: Make parts of the model move in the viewer - hinges, living hinges (a thin strip that bends), slides, wheels, gears, linkages - with joint sliders and animations. Use when the user wants something to open, turn, slide, fold or be animated by hand, or asks for a print-in-one-piece or fold-flat hinge (no control software; for servo/motor/code-driven motion use the logic skill).
---

# Motion (joints moved by hand)

Parts are exported at rest; the viewer and the checker pose them from the manifest. Adding motion is manifest
work plus one pose module in the SCAD. Worked example: the hinged box in `model/` as shipped. Recipes:
`docs/patterns/hinge.md`, `slider.md`, `gears.md`, `servo-linkage.md`, `pan-tilt.md`.

## Add a joint

1. **Pivot in SCAD.** Define where the axis is as a variable in `spec.scad` and print it:
   `studio_values = [["hinge_pos", hinge_pos], ...];` in `parts.scad`.
2. **Range.** In `studio.json`:
   `"joints": {"lid_open": {"label": "Lid", "min": 0, "max": 110, "rest": 0, "unit": "deg"}}`
   Revolute and screw values are degrees, prismatic are mm. `rest` is the pose the part is modelled in.
3. **Attach it to the part:**
   `"joint": {"id": "lid_open", "type": "revolute", "origin": "$hinge_pos", "axis": [-1, 0, 0]}`
   - `axis` direction sets which way positive turns (right-hand rule). If it opens the wrong way, negate it.
   - `"type": "prismatic"` needs only `axis`; the part slides `value` mm along it.
   - `"type": "screw"` (a threaded cap, a leadscrew nut): `origin`, `axis` and `"lead"` (mm along the axis per
     turn: the thread's pitch times its starts). Values are degrees; the part turns and advances together.
     With a right-handed thread and the axis pointing the way the part comes off, positive unscrews.
   - Parts that ride along (a knob on the lid) get `"parent": "lid"` and no joint of their own.
   - A part carried by one joint and moved by another (tilt on top of pan): parent it to the pan part and
     give it the tilt joint. Origins and axes are always written for the rest pose.
4. **Pose the preview.** In `parts.scad`: a top-level variable with the joint's id (`lid_open = 0;`) and a
   pose module used in the `assembly` branch:
   `module lid_pose() { translate(hinge_pos) rotate(-lid_open * [1, 0, 0]) translate(-hinge_pos) children(); }`
   This is what `studio.render --set lid_open=70` and the OpenSCAD window show. It must agree with the
   manifest's axis; compare a render with the viewer once.
5. **Clearance.** Moving parts need a real gap. `python -m studio.check` sweeps every joint through
   min / middle / max and fails on overlap. Fix the geometry or the range, not the threshold.

## Joints that follow other joints

- **Fixed ratio** (gears, belts, a mirrored pair):
  `"coupled": [{"joint": "gear_b", "from": "gear_a", "ratio": -2, "offset": 0}]` — no slider for `gear_b`.
- **Linkage maths** (four-bar, crank and rod): mark the following joints `"driven": true`, set
  `"kinematics": true` in the manifest and write `model/kinematics.js`:
  `export function derive(j, manifest) { return { flap: Math.asin(...) * 180 / Math.PI }; }`
  It receives the joint values and returns the driven ones. Note `studio.check` can't run JavaScript: driven
  joints stay at rest in the collision sweep. If the model gets control software, put the same maths in
  `control/kinematics.py` instead and the checker uses it.

## Gears

Meshing gears, a rack and pinion, a worm drive: the `gears` skill (library `model/gears.scad`).

## A living hinge (parts printed in one piece, folded on a thin strip)

Recipe: `docs/patterns/living-hinge.md`; library `model/flexures.scad`; example `examples/clamshell`.

- Three parts, one printed object: the two stiff parts and the strip between them. The strip is
  `"print_with"` the first part and `"flexure": true`; the second part's `parent` is the strip. Two revolute
  joints (one at each end of the strip, from `living_hinge_pivots`), both `coupled` to one `fold` joint at
  ratio 0.5: the user gets one slider.
- Model it as printed: open and flat, strip on the bed. `rest` is 0.
- `living_hinge_gap(depth, t)` gives the gap that folds flat shut. Then prove it: `python -m studio.limits`
  must show the fold clear to its declared end; a gap too narrow is a collision between the two stiff parts.
- Ask what filament it is for. Say plainly that PLA cracks, and that the strip's print lines must run across
  the hinge line.

## A spring, or an arm that bends (a sprung button, a snap hook)

Recipe: `docs/patterns/springs.md`; library `model/flexures.scad`; example `examples/pushbutton`.

- The spring (`flat_spring`) is its own part: `"print_with"` its neighbour, `"flexure": true`, no joint. The
  part it pushes gets an ordinary joint whose `max` is `"$travel"`, printed by the model from
  `flat_spring_travel(...)`: how far the plastic lets it go.
- Any arm that must bend (a snap hook, a detent): work out `beam_strain(length, t, deflect)` and put
  `flex_check("what", strain, material)` in the model. It stops the build when the plastic is asked for more
  than it takes. Ask what filament it is for; the figures are typical ones, so say to print one and try it.
- A plastic spring left loaded takes a set: design it to rest unloaded.

## Animations

`"animations": [{"name": "Open and close", "loop": true,
  "keys": [{"t": 0, "lid_open": 0}, {"t": 1.5, "lid_open": 110}, {"t": 4, "lid_open": 0}]}]`

`t` in seconds; each key lists the joints it sets; values ease between keys. A button per animation appears
under the sliders.

## Check

`python -m studio.check`, then render two poses (`--set`) and read them, then tell the user which slider to
try.
