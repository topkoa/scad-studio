---
name: check
description: Run and interpret the design checks - collisions through every joint's travel and basic printability - and review what the automatic checks can't see. Use after any CAD change, before saying a change is done, before making print files, or when the user asks whether parts fit or clash.
---

# Design checks

`python -m studio.check` (exports first; exit 0 = pass, 1 = problems, 2 = couldn't run). Report:
`out/check.json`.

## What it does

- **Collisions.** Real boolean intersection of every pair of parts, at rest and with each joint (or each
  actuator, for software-driven models) at min, middle and max; with two or three of them, every
  combination of ends as well. More than 0.5 mm^3 shared fails, with the pose it was worst at.
- **Printability**, for parts not marked `"kind": "bought"`: mesh closed, one body, fits `bed`.

## Reading failures

- `a and b overlap by N mm^3 at <pose>` — look at it: `python -m studio.render --set <joint>=<value>`, or in
  the viewer set that pose, make one part see-through or use the cut plane. Then fix the geometry (add
  clearance, move the pivot) or narrow the joint's range if the travel really is less. Small volumes at
  rest are usually two faces meant to touch but drawn overlapping: give them a gap.
- Intended press fits: `"allow_overlap": [["a", "b"]]` in the manifest. Only for parts designed to interfere.
- `N separate bodies` — a floating island, or two solids touching only along an edge or at a point. Overlap
  them properly (0.01 mm past the face) or connect them. Not reported for `print_with` inserts (lettering,
  pads), which may be many islands held by the part they are printed into.
- `mesh is not closed` — usually zero-thickness geometry or coincident faces in a `difference()`. Make cuts
  overshoot (`h + 1`, shifted by -0.5).
- `does not fit the bed` — split the part or change `bed` if the printer is bigger.
- `note: X is flexible: squeezed by N mm^3 against Y` — not a failure: a part in a flexible filament (TPU)
  is allowed to be compressed. Confirm the squeeze is intended (a seal, a pad) and about 10-25% of its
  thickness; if the part was not meant to touch, fix it like any overlap.
- Don't raise `check.overlap_mm3` to make a failure go away.

## What it does not prove (look yourself when a part's shape changes)

- Wall thickness, and holes or slots that stop short: cut views (`viewer`), or a render of the part.
- Tool and finger access: can a screwdriver reach each screw, can the part be put in at all.
- Insertion paths of captive parts: the sweep checks the assembled travel, not how a part gets there.
- Joints marked `"driven"` by `model/kinematics.js` stay at rest in the sweep.
- Overhangs and supports: `python -m studio.print_prep` reports overhang area per part.

After a fix, run the check again, and when you add a new kind of check or constraint, make sure it would
have caught the fault it was added for.
