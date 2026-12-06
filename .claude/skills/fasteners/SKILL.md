---
name: fasteners
description: Join parts with real hardware - screws, heat-set threaded inserts, nut traps, magnets - using the fasteners library for correct hole sizes, then list the hardware to buy and prove a tool can reach every fastener. Also printed screw threads (a jar and its cap, a threaded neck, a knob on a stud, a big bolt and nut) from the threads library. Use when the user wants parts screwed or bolted together, mentions heat-set or threaded inserts, nuts, bolts, M3 and the like, magnets, a removable lid or cover, a screw cap, a threaded lid, neck or collar, printed threads, or asks whether a screw can be reached.
---

# Fasteners

Library: `model/fasteners.scad` (read its header: it lists every module). Design rules and the reasons for
them: `docs/patterns/fasteners.md`. Worked example: `examples/enclosure` (lid, four screws, four inserts).

## 1. Decide with the user

Ask only what you can't infer: how often it is opened (often: inserts or nut traps; once: screws into the
plastic), what hardware they already have (size, head type, **the inserts' dimensions**: makers differ),
and which side the screws should be driven from. Propose a size: M3 suits most hand-sized prints, M2 or
M2.5 small electronics, M4 and up for loads.

## 2. Put the positions in `spec.scad`

One list of positions per group of fasteners, in model coordinates, on the surface the fastener enters:

```openscad
screw      = "M3";
screw_xy   = [for (sx = [-1, 1], sy = [-1, 1]) [sx * (box.x / 2 - post_in), sy * (box.y / 2 - post_in)]];
insert_pos = [for (p = screw_xy) [p.x, p.y, box.z]];            // where each insert is pressed in
screw_pos  = [for (p = screw_xy) [p.x, p.y, box.z + lid_t]];    // where each screw head sits
```

The same lists then drive the holes in both parts, the hardware count and the access check.

## 3. Cut the holes (`use <fasteners.scad>` in `parts.scad`)

Every module is a cutter for the part's `difference()`: `(pos, face, size, ...)`, with `face` the way the
surface looks (`"top"`, `"bottom"`, `"front"`, `"back"`, `"left"`, `"right"`).

| Need | Call |
|---|---|
| Screw passes through | `screw_hole(p, "top", "M3", length = t + 1)`; add `head = "socket"` or `"countersunk"` to sink the head |
| Heat-set insert | `insert_hole(p, "top", "M3")`; `screw_past = n` for a longer screw; `d =, l =` for the user's inserts. Needs a post or wall: `insert_boss_d("M3")` wide |
| Captive nut | `nut_trap(p, "bottom", "M3")`, `slot = 10, spin = a` to slide it in from an edge; plus a `screw_hole` from the other side |
| Screw cuts its own thread | `screw_hole(p, face, "M3", length = 8, kind = "thread")` |
| Disc magnet | `magnet_pocket(p, face, d = 6, h = 2)` |

Check the arithmetic, don't eyeball it: screw length = thickness passed through + depth into the insert or
nut; the insert pocket (length + 1 mm) must fit inside the post with floor left under it; a countersink
needs the part thicker than `(screw_csk_d - screw_clear) / 2 + 1`.

## 4. Hardware list, from the model

```openscad
hardware = [[str(screw, " x ", screw_l, " countersunk screw"), len(screw_xy), "lid to tray"],
            [str(screw, " heat-set insert"), len(screw_xy), "tray corner posts", "4.0 mm hole, 5.7 mm long"]];
// add ["hardware", hardware] to studio_values
```

and `"hardware": "$hardware"` in the manifest. `python -m studio.sheet` then lists it (`parts-sheet` skill).
A hand-written list in the manifest also works; the model-driven one can't go stale.

## 5. Declare tool access, and check it

For every group of fasteners add an entry to the manifest's `access` list (add the position lists to
`studio_values` first):

```json
"access": [
  {"name": "fitting the inserts", "at": "$insert_pos", "from": [0, 0, 1], "tool_d": 8, "tool_len": 60, "without": ["lid"]},
  {"name": "lid screws", "at": "$screw_pos", "from": [0, 0, 1], "tool_d": 6, "tool_len": 80}
]
```

- `from`: the direction the tool comes from, pointing away from the spot (a screw driven down from above:
  `[0, 0, 1]`).
- `tool_d` / `tool_len`: the straight run needed. Screwdriver or hex key: 6 x 80. Soldering iron for
  inserts: 8 x 60. A nut driver or socket: its outer diameter.
- `without`: parts not yet fitted when this is done (the lid, when fitting inserts in the tray). Or, when
  the manifest has assembly `steps`, `"step": 2`: every part first fitted in a later step is left out.
- `pose`: joint values it is done in (`{"lid_open": 110}`); `part`: the part the spots ride on, when it moves.

`python -m studio.check` fails with "a 6 mm tool is blocked by <part> (N mm out)" when something is in the
way. Fix the design (move the fastener, open a slot, change the side it is driven from, or change the
assembly order with `without`), not the declaration.

## 6. Prove and report

1. `python -m studio.check`: collisions, and every access spot clear.
2. Look at a cut through one fastener (`python -m studio.render --part <part>` plus the viewer's cut plane,
   or a temporary `difference()` with a half-space): insert pocket depth, floor under it, wall round it,
   the head seated, the screw not bottoming.
3. Tell the user: the hardware to buy (sizes and counts), which hole sizes are typical values they should
   confirm against their inserts, and that a small test piece of one post is worth printing first.
4. Add the assembly steps (`explode` skill) when fitting order matters: inserts before the lid goes on.

## Printed threads

Two printed parts that screw into each other (a cap on a jar, a knob on a stud): `model/threads.scad`, recipe
`docs/patterns/threads.md`, example `examples/jar`. Only from M8 up; anything smaller gets a metal screw and an
insert or nut as above.

- `thread_rod(d, pitch, h)` in the `union()` of one part, `thread_cut(d, pitch, h, fit = 0.35, taper = 1)` in
  the `difference()` of the other, **both translated to the same height** (one variable in `spec.scad`), so
  the threads are in step. The parts are modelled screwed home; `studio.check` then proves the flanks clear.
- Ask what it is for: a cap wants a coarse pitch (2 to 4 mm) and maybe `starts = 2..4` to close quickly; a
  clamping thread wants a single start.
- `fit` is a starting value. Say so, and offer a test pair (a 10 mm ring of each) before a long print.
- Both parts print with the thread axis upright: set `"print": {"up": ...}` on each part.
- Give the part that turns a screw joint so it unscrews in the viewer and the check covers the whole travel:
  `"joint": {"id": "cap_turn", "type": "screw", "origin": "$thread_axis", "axis": [0, 0, 1], "lead": "$thread_lead"}`
  with `lead` = pitch times starts and a range in degrees long enough to come off (`motion` skill). Then
  `python -m studio.limits`: it must be clear to the end, and it tells you where screwing tighter stops.

Honest limits: the access check is a straight cylinder, so it knows nothing of a hand, an angled driver or
a ball-end key; and it covers only the fasteners that were declared.
