---
name: check
description: Run and interpret the design checks - collisions through every joint's travel (with where each overlap is, and a picture), basic printability, tool access to declared fasteners, and insertion paths (can a part actually be slid or dropped into place) - and review what the automatic checks can't see. Use after any CAD change, before saying a change is done, before making print files, or when the user asks whether parts fit or clash or whether something can be put in or taken out.
---

# Design checks

`python -m studio.check` (exports first; exit 0 = pass, 1 = problems, 2 = couldn't run). Report:
`out/check.json`.

The problems also go to the viewer (`out/view/findings/`), where a **Check** section lists them: a red pin on
the model where each one is, an overlap drawn in red, and a click that puts the model in the pose it happens in
and turns the camera there. A pass shows as a pass. When a failure is the user's call (narrow the joint's range,
or change the part?), point them at it. Edit the model again and the section says it is about the model as it
was: run the check again.

## What it does

- **Collisions.** Real boolean intersection of every pair of parts, at rest and with each joint (or each
  actuator, for software-driven models) at min, middle and max; with two or three of them, every
  combination of ends as well. More than 0.5 mm^3 shared fails, with the pose it was worst at.
- **Printability**, for parts not marked `"kind": "bought"`: mesh closed, one body, fits `bed`, and no wall
  thinner than `min_wall` (default 0.8 mm). See "Thin walls" below.
- **Tool access**, for every spot in the manifest's `access` list: a straight tool (`tool_d` wide, `tool_len`
  long, coming from `from`) must reach it without passing through a part. Declaring them: `fasteners` skill.
- **Insertion**, for every entry in the manifest's `insertion` list: the named parts are slid out of their
  place along a line (or a path of several legs) and must not pass through anything on the way. See below.

## Reading failures

- `a and b overlap by N mm^3 at <pose>: around [x, y, z], a region A x B x C mm (picture: out/check/overlap-a-b.png)`
  — read the picture first: both parts see-through, what they share in red. The coordinates are model
  coordinates at that pose (for a part that has moved, not its rest position). For another angle:
  `python -m studio.render --set <joint>=<value>`, or the viewer at that pose with one part see-through or
  the cut plane. Then fix the geometry (add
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
- `access 'lid screws', spot 2 at [...]: a 6 mm tool is blocked by <part> (N mm out)` — the driver's path
  runs through that part N mm from the fastener. Move the fastener, open a slot or hole for the tool, drive
  it from the other side, or, if that part really goes on later, name it in the entry's `without`. Don't
  shrink `tool_d` or `tool_len` below the real tool.
- `insertion 'hinge pin': pin passes through base between 4 and 22 mm out (up to N mm^3, around [...])` — on
  its way in, the part hits that one over that stretch of the path. Change the path (another direction, a
  dog-leg `path`), open the way in the blocking part, or, if the blocker goes on later, give the entry its
  `"step"`. A clash only in the first millimetre or two is a snap or press fit: `"start": 2`.
- `base: wall 0.6 mm thick (under 0.8; 0.49 at its thinnest) around [x, y, z], a patch A x B x C mm (picture:
  out/walls/base.png)` — plastic too thin to print between two faces. Read the picture (the part see-through,
  the thin places dotted red), then thicken the wall, move the hole or pocket that leaves it thin, or make
  the cut shallower. See "Thin walls".
- Don't raise `check.overlap_mm3` to make a failure go away.

## Thin walls

`python -m studio.walls [part ...] [--min MM]` is the same measurement on its own, with options. It covers
the surface of every printed object with sample points and measures straight through to the far side; where
two faces looking away from each other are closer than the limit, that is a thin wall. Typical finds: the
floor left under a pocket or an engraving, the web between a hole and an edge or between two holes, a shell
left thin by a cavity, a rib drawn at one line width.

- The limit: `"min_wall": 0.8` at the top of the manifest (two lines from a 0.4 mm nozzle; use twice the
  user's line width). One part can have its own: `{"name": "membrane", "min_wall": 0.4}`; `"min_wall": 0`
  means don't measure that part, for something thin on purpose. Say so when you set it, and why.
- Parts printed fused into another (`print_with`) are measured together with it: an inlay 0.6 mm deep is not
  a thin wall, the plastic left behind it may be.
- Corners, chamfers and countersink slopes are not walls and are left out. So are thin specks under 1 mm^2:
  the fins between engraved letters (the count is printed; `--min-area 0` shows them).
- It finds what cannot be printed, not what is too weak, and it does not know which way up the part prints:
  0.4 mm is two sound layers lying flat and no wall at all standing up. Strength is still yours to judge.
- Don't lower `min_wall` to make a failure go away unless the user's nozzle really is finer.

## Insertion paths: can it be put in?

The collision sweep proves the assembled model moves freely; it says nothing about how each part got there.
Declare a path for every part that is slid, dropped or pushed in past other parts: pins, boards in guides,
batteries, anything captive.

```json
"insertion": [
  {"name": "hinge pin", "parts": ["pin"], "dir": [1, 0, 0], "distance": "$pin_travel", "step": 2},
  {"name": "battery", "parts": ["battery"], "path": [[0, 0, 12], [0, -40, 12]], "pose": {"lid_open": 110}}
]
```

- `dir`: the direction the part comes **out** (insertion is the reverse); `distance`: how far until it is
  free, best as a `"$name"` value from the model. Or `path`: offsets from the home position, going outward,
  for a route with a corner (lift 12, then slide 40 toward the front).
- `parts`: several parts that go in together move as one.
- `step`: the assembly step this happens in; parts fitted in later steps are left out. `without`: parts to
  leave out by name. `pose`: joint values (insert with the lid open). `part`: a part the direction turns with.
- `every`: distance between tests, default 1 mm. `start`: millimetres from home to skip (a snap fit).
- Give `access` entries the same `"step"` so a screwdriver is not blocked by a part that is not there yet.

## What it does not prove (look yourself when a part's shape changes)

- Wall thickness, and holes or slots that stop short: cut views (`viewer`), or a render of the part.
- Access to fasteners nobody declared, and finger access: the tool check covers only the `access` list, with
  a straight cylinder. Can the part be put in at all, can fingers hold the nut?
- Insertion paths nobody declared: only the `insertion` list is tested, along straight legs, without
  tilting or wiggling the part. A path that needs a twist has to be judged by eye.
- How far a joint could go beyond its declared range: `python -m studio.limits` (`limits` skill).
- Room for components and cables: `fit-inside` and `wiring` skills.
- Joints marked `"driven"` by `model/kinematics.js` stay at rest in the sweep.
- Overhangs and supports: `python -m studio.print_prep` reports overhang area per part.

After a fix, run the check again, and when you add a new kind of check or constraint, make sure it would
have caught the fault it was added for.
