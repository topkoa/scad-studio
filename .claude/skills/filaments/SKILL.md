---
name: filaments
description: Give each part its own filament - colour and material (PLA, PETG, flexible TPU, anything) - including parts printed fused together as one multi-filament object (inlays, lettering, soft pads, seals), and produce a filament plan for slicing. Use when the user mentions colours, materials, TPU or flexible parts, multi-colour or multi-material printing, an AMS / MMU / toolchanger / multi-filament printer, or asks which part prints in what.
---

Conductive filament (printed wiring, touch pads): the `circuits` skill.

# Filaments: a colour and a material per part

Nothing here is tied to a printer or slicer. The model says which part is which filament; the tools turn
that into aligned STL files and a plan to follow in any slicer. Worked example: the hinged box in `model/`
as shipped (four filaments, an inlay in the lid, flexible pads in the base). Design rules for mixing
materials: `docs/patterns/multi-material.md`.

## 1. Name the filaments

In `model/studio.json`:

```json
"filaments": {
  "body":  {"label": "Sand PLA",      "material": "PLA",  "color": "#d8b26e", "slot": 1},
  "trim":  {"label": "White PLA",     "material": "PLA",  "color": "#f2f2ee", "slot": 2},
  "soft":  {"label": "Black TPU 95A", "material": "TPU",  "color": "#2b2b2e", "slot": 3, "shore": "95A"},
  "tough": {"label": "PETG-CF",       "material": "PETG-CF", "color": "#333333", "notes": "hardened nozzle"}
}
```

- The id (`body`, `soft`) is what parts refer to: name it for its job, so swapping the spool later is a
  one-line change.
- `material` is free text. Its first letters decide the little the tools compute: weight, whether the part
  is flexible (TPU, TPE), and bonding advice. Anything unknown still works. Override with `"density": 1.3`
  or `"flexible": true`.
- `slot` is optional: the user's feeder slot or toolhead number, if they want the plan to say it.
- Any other field (`shore`, `notes`, `brand`, `nozzle`, `temp`) is kept and printed in the plan.
- Ask the user what they have loaded rather than inventing spools. Don't assume how many filaments their
  printer takes; if the model needs more than they have, say so and offer to merge colours.

## 2. Give each part a filament

```json
{"name": "base", "filament": "body", ...}
```

A part with a `filament` and no `color` is drawn in the filament's colour in the viewer, and the parts list
shows the filament's name. So leave `color` off unless the part should look different on screen. Update the
`color()` calls in the `.scad` assembly branch to match, for renders.

Bought parts (`"kind": "bought"`) need no filament.

## 3. Several filaments in one printed object

When two filaments must be one piece (lettering in a lid, a logo, a soft grip on a hard handle, a seal
printed in place, pads in a base), each filament's volume is **its own part**:

```json
{"name": "lid",      "filament": "body", ...},
{"name": "lid_text", "filament": "trim", "parent": "lid", "print_with": "lid", "explode": [0, 0, 50]}
```

- `print_with` names the main part of the object. The pieces are turned and placed on the bed together and
  written as separate files that line up, which is what every slicer needs to assign a filament per piece.
- `parent` is usually the same part, so it moves with it in the viewer.
- **The pieces must not overlap.** Cut the pocket in the main part with the very same shape as the insert
  (one module used in both: see `mark_shape` in `model/parts.scad`), so they touch and fill each other
  exactly. `studio.check` fails on overlap between rigid parts.
- An insert may be many islands (the letters of a word): that is fine for a `print_with` part.
- Add the part like any other (`add-part` skill): module, dispatch row, assembly line, manifest entry.

## 4. Flexible parts

A part whose filament is flexible is treated differently by `studio.check`: overlap with a neighbour is
reported as a note ("squeezed by N mm^3"), not a failure, because a seal or a pad is meant to be compressed.
Read the note and make sure the squeeze is what was intended (see the pattern card for how much).

The viewer does not bend anything: a flexible part is shown in its printed shape. A living hinge or a strap
is modelled in the shape it is printed in; say so to the user rather than faking motion.

## 5. Make the plan

`python -m studio.check`, then `python -m studio.print_prep`:

- `out/print/<part>.stl` for every printed part; parts of one object share one placement.
- `out/print/filaments.md` — the plan: a table of filaments (slot, material, parts, weight, notes) and, per
  object, which file gets which filament, how much height has filament changes, and advice when two
  materials in one object bond poorly.
- `out/print/report.json` — the same as data.
- For files that carry the filaments with them, pack plates (`plates` skill): each plate is also written as
  one 3MF file with every part's filament as a named, coloured material.

Tell the user, from the plan: how many filaments the print needs, which objects are multi-filament and that
their files are loaded together as one object with several parts, and any advice lines. Fail-safe: a
printed part with no filament, when the model defines filaments, is reported as a problem.

Orientation: for a multi-filament object the tool weighs overhang against the height over which filaments
alternate (each such layer costs a change and a purge). If the result is wrong for the design, set
`"print": {"up": [x, y, z]}` on the main part. Keeping the second filament in a thin horizontal band
(an inlay 2-3 layers deep, on a face that prints flat) is what makes multi-colour prints quick.
