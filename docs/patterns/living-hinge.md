# Living hinge: a strip that bends where a hinge would turn

**Use for** two stiff parts printed flat in one piece and folded: a clamshell box, a flip lid, a cable clip, a
fold-up stand. No pin, no assembly. Library: `model/flexures.scad`. Working example: `examples/clamshell`.

**Don't use for** PLA (it cracks within a few folds), a hinge that carries load, or one that must hold a
position. Use a pin hinge (`hinge.md`).

## Shape

```openscad
use <flexures.scad>
gap = living_hinge_gap(depth, strip_t);                    // wide enough to fold flat shut: 2 * depth - t, and a bit
module strip() { living_hinge(hinge_at, length = hinge_len, gap = gap, t = strip_t); }
pivots = living_hinge_pivots(hinge_at, gap, strip_t);      // -> "$pivot_a", "$pivot_b" for the manifest
```

| | |
|---|---|
| Thickness | 0.3 to 0.5 mm: two layers. Thinner tears, thicker cracks |
| Where | on the face that lies on the bed, so the strip prints as the first layers, flat |
| Line direction | lines must run **across** the hinge line (from one part to the other). Lines along it peel apart. Turn the part on the bed, or set the first layers' direction in the slicer |
| Gap | to fold 180 degrees flat: twice the depth of the parts at the hinge, less the strip. For 90 degrees, about the depth |
| Length | stop a few millimetres short of each corner: tears start at the ends |
| Filament | polypropylene (best), PETG, nylon, TPU. Say so in the filament's notes |

## Manifest

Three parts, one printed object. The strip is its own part, marked `"flexure": true`:

```json
{"name": "strip", "print_with": "half_a", "flexure": true, "parent": "half_a",
 "joint": {"id": "fold_a", "type": "revolute", "origin": "$pivot_a", "axis": [0, -1, 0]}},
{"name": "half_b", "print_with": "half_a", "parent": "strip",
 "joint": {"id": "fold_b", "type": "revolute", "origin": "$pivot_b", "axis": [0, -1, 0]}}
```
```json
"joints":  {"fold": {"label": "Fold", "min": 0, "max": 180, "rest": 0, "unit": "deg"},
            "fold_a": {"min": 0, "max": 90, "rest": 0}, "fold_b": {"min": 0, "max": 90, "rest": 0}},
"coupled": [{"joint": "fold_a", "from": "fold", "ratio": 0.5}, {"joint": "fold_b", "from": "fold", "ratio": 0.5}]
```

The strip is drawn as a stiff link that turns at both ends, half the fold each. That is close to what a short
strip does, and it is what lets the checks work: `studio.check` and `studio.limits` test the two stiff parts
against each other through the fold, so a gap that is too narrow shows up as a collision before printing.
The flexure itself is left out of the collision test (a stiff drawing of a bending strip always cuts into
its neighbours) and out of the wall-thickness check (it is thin on purpose).

## Pitfalls

- The model is drawn as printed: open and flat. `rest` is the printed state, not the closed one.
- A gap sized for the plate thickness when the parts have walls or lips: use the depth at the hinge edge.
- A strip the full width with sharp ends: it tears from the ends. Shorten it, round the ends.
- First fold: warm it (a hair dryer) and fold it fully a few times straight off the bed. That lines the
  plastic up and makes the hinge last.
- It springs open. Add a catch (`mounts.scad` snap latch, a magnet) if it must stay shut.
- Life is limited: PETG some hundreds of folds, polypropylene far more. Nobody can compute it: test one.
