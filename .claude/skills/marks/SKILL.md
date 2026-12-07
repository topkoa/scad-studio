---
name: marks
description: Act on marks the user sent from the 3D viewer - pins, boxed areas and measurements on the model with notes, saved in out/feedback/ - and answer each one on the model, where the user can accept the answer or reply to it. Use when the hook reports unhandled marks or replies the user answered, or the user says they sent marks, pins, measurements or notes from the viewer.
---

# Marks from the viewer

## 1. Read them

`python -m studio.pending_marks` lists unhandled files. For each `out/feedback/marks-*.json`:

- Read the JSON, and read the picture next to it (`.png`): it shows the view the user had, with numbered pins.
- Per pin:
  - `kind: "point"` — `part`, `model_mm` [x, y, z], `normal` (which way the clicked face points), `note`.
  - `feature`, on a point pin when the viewer could tell — what the pin is on, recognised from the mesh and lit
    up for the user when they clicked, so it is what they mean. `kind` and `text` (the hook prints the text), and:
    `face`: `normal`, `side` (top, front, ... when square to the axes), `area_mm2`, `min` / `max`;
    `hole`, `cylinder` (a peg, a boss), `round` (a rounded edge, or with `inside: true` a fillet): `d_mm`, `axis`,
    `centre`, `length_mm`, `span_deg`;
    `edge` (the click was close to a sharp edge): `shape` straight / circle / path, `length_mm`, `from` / `to` or
    `d_mm` / `centre` / `axis`, `outside` (a corner that sticks out), `between` (the two faces' normals);
    `surface`: something curved that is none of these.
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
  - `from.feature` / `to.feature` — what each end is on, as for a pin. When the two are a pair that has a size
    of its own, `between_features` says which ("face to face", "centre to centre", "centre to face") and
    `between_features_mm` is that size, wherever on them the clicks fell: use it, not `distance_mm`.
  - `target` — the user typed the size they want: `want_mm`, for the size named in `what` (`of`: between,
    distance, dx, dy, dz, square), which is `now_mm`. The hook prints it as "SHOULD BE". Change the dimension that
    sets that size, then work out the new size from the variables (or measure the new mesh) and give it in
    your reply: `python -m studio.reply M1 "28 -> 25: box.z is 27 now"`. If it cannot be exactly that, say what it is.
    With `typed` ("1 in") the user's viewer shows inches and that is what they typed; `want_mm` is the same size
    in mm, and the model stays in mm. Give sizes in your reply in both: "now 25.4 mm (1 in)".
  - `note` — often a target: "make this 90", "should be 3". No note and no target: the user is showing you a size, not
    asking for a change; use it to understand the pins.

## 2. Find the geometry

`model_mm` is in OpenSCAD model coordinates, at rest, whatever the pose was. So:

1. Open the module for `part` in `model/parts.scad`. If the pin has a `feature`, look for that: "hole 3.4 across,
   6 long, axis Z, centre [x, y, z]" is one particular hole, and "make this 4" is about its diameter. Its sizes
   are measured on the mesh (a hole drawn with few facets measures across its corners, and a hole from
   `fasteners.scad` is drawn with its clearance): find the variable or the library call that makes it and change
   that. Never paste the measured number in.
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
- A note that asks a question rather than for a change: answer it on its pin (step 5).

## 4. Prove

1. `python -m studio.check`.
2. Render the changed area and look at it.
3. `python -m studio.changes --note "one line: what and why"`. Read its list: only the parts and places the
   marks asked about should be on it. The viewer shows it to the user in green and red.

## 5. Answer on the model

One reply per pin, pinned where the user put it. Short, with the new value and the variable:

```
python -m studio.reply 1 "Lid is 3 mm thick now (lid_t)"
python -m studio.reply 2 "Which face: the top or the rim?" --status question
python -m studio.reply M1 "Left at 0.4 mm: the lid needs it to turn" --status no
python -m studio.reply --at base 0 -25 13 "Moved the label up 2 mm so it clears the thicker floor"
```

- `done` (the default): changed as asked. `question`: you cannot tell what is meant; ask one thing. `no`: not
  changed, and why. `--at PART X Y Z`: something you changed that no mark asked for, at that model coordinate
  (take it from the `studio.changes` list).
- The number is the pin's in the newest set of marks; `--set marks-<stamp>` for an older set.
- Then `python -m studio.pending_marks --done all` (or `--done <file>`), a line in `docs/STATUS.md`, and a
  short summary in chat. The pins carry the detail; do not repeat it all.

The user's own pin gives way to your reply in the viewer. On each reply they press **OK** (it closes) or type
an answer and **Send**.

## 6. When the user answers a reply

The hook lists it: "The user answered N of your replies", with the thread's id, what you wrote and what they
wrote. It is the same spot as before (`python -m studio.reply --list` shows them; the coordinates are in
`out/feedback/threads.json`). Do what the answer asks, prove it (step 4, with `studio.changes`), and answer
the thread by its id:

```
python -m studio.reply 20260101-120000/2 "Front wall only: 3 mm (front_wall)"
```

A thread stays on the hook's list until you answer it. Never close one yourself: closing is the user's.

The viewer reloads by itself; the user's measurements stay on screen until they press Clear (a measurement
keeps its two model coordinates, so after a change its number may no longer sit on the surface).
