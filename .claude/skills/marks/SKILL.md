---
name: marks
description: Act on marks the user sent from the 3D viewer - pins and boxed areas on the model with notes, saved in out/feedback/. Use when the hook reports unhandled marks, or the user says they sent marks, pins or notes from the viewer.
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

## 2. Find the geometry

`model_mm` is in OpenSCAD model coordinates, at rest, whatever the pose was. So:

1. Open the module for `part` in `model/parts.scad`.
2. Work out which feature occupies that coordinate, using the variables in `spec.scad` (e.g. z = 30 with
   normal [0, 0, -1] on `lid` is the lid's underside). The normal tells you which face of a wall was meant.
3. If it's unclear which feature the user means, render that part from the side the normal points to
   (`python -m studio.render --part <part> --views ...`) and compare with their picture. If still unclear,
   ask, quoting the pin number.

## 3. Change it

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

The viewer reloads by itself; the user's old pins stay on screen until they press Clear.
