---
name: marks
description: Act on marks the user sent from the 3D viewer - pins, boxed areas and measurements on the model with notes, saved in out/feedback/. Use when the hook reports unhandled marks, or the user says they sent marks, pins, measurements or notes from the viewer.
---

# Marks from the viewer

## 1. Read them

`python -m studio.pending_marks` lists unhandled files. For each `out/feedback/marks-*.json`:

- Read the JSON, and read the picture next to it (`.png`): it shows the view the user had, with numbered pins.
- Per pin:
  - `kind: "point"` — `part`, `model_mm` [x, y, z], `normal` (which way the clicked face points), `note`.
  - `kind: "area"` — `parts[]` each with `model_min_mm` / `model_max_mm` (the box, per part), `note`.
  - `context` — what the viewer showed: joint values, pull-apart, assembly step, cut plane, hidden parts.
  - `posed_mm` is only where the spot was on screen (moved by pose and explode). Don't use it for geometry.
- `measurements[]` (yellow lines M1, M2... in the picture; a file may hold only these, with no pins):
  - `from` / `to` — each `part`, `model_mm`, `normal`, and `corner: true` when the click snapped to a corner
    of the mesh (exact) rather than landing somewhere on a face (approximate).
  - `distance_mm`, `delta_mm` [dx, dy, dz] — between the two spots **as posed** (the joint values in
    `context`), pull-apart ignored. With all joints at rest this equals the distance between the two
    `model_mm` points. `square_to_first_face_mm` is the gap measured straight out of the first face: use it
    for wall thickness and clearances, where the two clicks are rarely exactly opposite each other.
  - `note` — often a target: "make this 90", "should be 3". No note: the user is showing you a size, not
    asking for a change; use it to understand the pins.

## 2. Find the geometry

`model_mm` is in OpenSCAD model coordinates, at rest, whatever the pose was. So:

1. Open the module for `part` in `model/parts.scad`.
2. Work out which feature occupies that coordinate, using the variables in `spec.scad` (e.g. z = 30 with
   normal [0, 0, -1] on `lid` is the lid's underside). The normal tells you which face of a wall was meant.
3. If it's unclear which feature the user means, render that part from the side the normal points to
   (`python -m studio.render --part <part> --views ...`) and compare with their picture. If still unclear,
   ask, quoting the pin number.

## 3. Change it

- A measurement with a target: find the `spec.scad` variable that sets that distance (the two ends tell you
  which feature), work out the new value, and say which variable you changed. If the measured number does
  not match what the variables say it should be, the user clicked something other than you think: look
  at the picture before changing anything.
- Do what each note asks, nothing more. Several pins may be one request ("these two holes closer together").
- Notes are often terse ("too thin", "move up 5"). Directions are in model terms: up = +Z, front = -Y,
  right = +X, unless the picture shows they meant screen directions.
- Change the dimension in `spec.scad` when one exists; add a named one when it doesn't.
- A note that asks a question rather than for a change: answer it in chat.

## 4. Prove and report

1. `python -m studio.check`.
2. Render the changed area and look at it.
3. `python -m studio.pending_marks --done all` (or `--done <file>` for the ones handled).
4. Reply per pin, by number: what you changed, with the new value. Add a line to `docs/STATUS.md`.

The viewer reloads by itself; the user's old pins and measurements stay on screen until they press Clear
(a measurement keeps its two model coordinates, so after a change its number may no longer sit on the surface).
