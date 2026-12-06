# Fasteners: screws, heat-set inserts, nuts, magnets

**Use for** anything that holds two parts together and comes apart again. How to do it step by step: the
`fasteners` skill. Library: `model/fasteners.scad`. Working example: `examples/enclosure`.

## Which one

| | Good for | Costs |
|---|---|---|
| **Heat-set insert** + machine screw | lids and covers opened often; a clean metal thread; thin posts | an insert per screw, a soldering iron, a post with wall round it |
| **Nut trap** + machine screw | strongest pull-out; no tools; easy to replace | room for the hexagon and a way to get the nut in; the nut can fall out until the screw is in |
| **Screw straight into plastic** (`kind = "thread"`) | closed once or a few times; small loads | the thread wears: a handful of cycles |
| **Magnets** | lids that lift off, catches | weak in shear; polarity mistakes; glue |
| **Snap fit / printed hinge pin** | no hardware at all | needs the right print orientation; fatigues |

## Heat-set inserts

```openscad
use <fasteners.scad>
post_d = insert_boss_d("M3");                                   // 8 mm: the insert hole plus 2 mm of wall all round
module tray() { difference() {
    union() { shell(); for (p = post_xy) translate([p.x, p.y, 0]) cylinder(d = post_d, h = box.z); }
    for (p = insert_pos) insert_hole(p, "top", "M3", screw_past = 1);
} }
module lid() { difference() { plate(); for (p = screw_pos) screw_hole(p, "top", "M3", length = lid_t + 1, head = "countersunk"); } }
```

- **Hole diameter is the insert maker's number.** The table in `fasteners.scad` holds typical values for
  common tapered brass inserts (M3: 4.0 mm hole, 5.7 mm long). Inserts sold as "M3 x 5 x 4" and the like
  differ: measure, or read the sheet, and pass `d =` and `l =`. Too small a hole and plastic is pushed up
  into the thread; too large and the knurls don't bite.
- **Depth = insert length + at least 1 mm** (`extra`). The melted plastic has to go somewhere. For a screw
  longer than the insert add `screw_past`.
- **Wall round the hole: 2 mm or more** (`insert_boss_d`). In the slicer, 4 or more perimeters there: an
  insert held by sparse infill pulls out.
- **Print the hole upright** (its axis along the print's Z) when you can. A hole printed on its side is
  not round: add `fit = 0.2` and expect to clean it.
- **Which side it goes in from.** From the mating face is the usual way, and fine for lids. Where the joint
  carries a real pulling load, put the insert in from the far side, so the screw pulls it into the part
  rather than out of it.
- **Fitting**: soldering iron a little hotter than the printing temperature, light pressure, let the heat do
  the work. Stop just short of flush and press it home with something flat and cold so it sits square.
  Declare it under `access` (below) with `"without"` naming the parts not yet on: an iron needs a straight
  run in, about 8 mm wide.
- **Screw length** = what it passes through + most of the insert's length. A screw that bottoms out before
  it clamps is the usual assembly fault: check with a cut view.

## Screw holes

- `kind = "clear"` for the part the screw passes through, never a threaded fit in both parts: the screw
  must pull the two together.
- **Countersunk** heads centre the part and sit flush; they need thickness of `(head - shaft) / 2` plus a
  millimetre under the cone. **Socket (cap) heads** in a counterbore are stronger and kinder to thin
  plastic; the counterbore needs `screw_head_h` of depth.
- A counterbore on the face printed on the bed is fine. One on a face that prints as a ceiling (the hole
  opens downward into a wider recess) bridges badly: flip the part, or use a countersink.
- Screw into the plastic itself only across layers, not between them, and not near an edge: the screw wedges
  layers apart.

## Nut traps

- `nut_trap(pos, face, "M3")` sinks a hexagon into a face; the screw comes from the other side through a
  `screw_hole`. `slot = 10, spin = angle` stretches it to an edge so the nut slides in from the side and is
  held captive.
- Fit 0.3 on the across-flats size suits most printers: the nut should push in, not drop in.
- A trap opening downward needs a bridge over it or a pause to drop the nut in. Simpler: open it to a side.

## Magnets

- `magnet_pocket(pos, face, d = 6, h = 2)`: press fit at `fit = 0.15`; a drop of glue anyway.
- Mark polarity before gluing (a pen dot on every face that points out). Pairs must attract through the
  material between them: leave 0.4-0.6 mm of floor if the magnets should not touch.
- Fully buried magnets need a print pause: say so in the part's `"note"`.

## Hardware list and tool access

Both come from the model, so they cannot drift from the CAD.

```openscad
screw_pos = [for (p = screw_xy) [p.x, p.y, box.z + lid_t]];
hardware  = [["M3 x 8 countersunk screw", len(screw_xy), "lid to tray"],
             ["M3 heat-set insert", len(screw_xy), "tray corner posts"]];          // [item, how many, what for, note]
studio_values = [["screw_pos", screw_pos], ["insert_pos", insert_pos], ["hardware", hardware]];
```

```json
"hardware": "$hardware",
"access": [
  {"name": "fitting the inserts", "at": "$insert_pos", "from": [0, 0, 1], "tool_d": 8, "tool_len": 60, "without": ["lid"]},
  {"name": "lid screws", "at": "$screw_pos", "from": [0, 0, 1], "tool_d": 6, "tool_len": 80}
]
```

`python -m studio.check` then proves a straight tool of that width and length reaches every spot, and
`python -m studio.sheet` lists what to buy. Fields: `docs/MANIFEST.md`.

## Pitfalls

- A fastener nobody can reach: a screw under an overhang, an insert in a pocket the iron can't enter, a nut
  behind a wall. That is what `access` is for: declare every fastener, not only the easy ones.
- Posts standing free in a box snap at the base. Tie them into a wall or corner, or add a fillet.
- Two parts both with clearance holes and a nut on the far side need a way to hold the nut while tightening.
- Tolerances stack: four screws in a rigid lid need clearance holes (`"clear"`, not `"close"`) or they bind.
