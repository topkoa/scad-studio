---
name: fit-inside
description: Find where something fits inside the model - a battery, a board, a speaker, a motor - by searching the free space left by every part through all its motion, and give the position to paste into OpenSCAD. Use when the user asks whether or where a component fits, how much room is left inside, what the biggest thing that fits is, or says a component has to go "somewhere in there".
---

# Fitting something inside

```
python -m studio.space                                   # free volume, and the biggest cube that fits
python -m studio.space --box 36 20 8 --name battery      # where a 36 x 20 x 8 mm thing can go
python -m studio.space --box 36 20 8 --near 0 0 10       # ... the place nearest this point
python -m studio.space --box 50 25 12 --inside base --ignore old_battery --clear 1.5
```

"Inside" is the shrink-wrapped outline of the `--inside` parts (default: all). Taken away: every part at
every pose the collision check uses, so **room a moving part sweeps through is never offered**, plus `--clear`
(default 1 mm). The thing is tried in all six upright orientations, and with `--turn z` (or `x`, `y`) in the
same six turned about that axis every 15 degrees (`--turn z 30`: every 30; `--turn z 20 45`: those angles).

## Steps

1. Get the component's real size, with its connector and the bend of its wires: add them to the box. Ask
   which face needs to be reachable (a charging port, a switch, a card slot).
2. Run it. For each orientation that fits it prints the centre and a line to paste:
   `translate([x, y, z]) cube([a, b, c], center = true);   // battery`
   and writes a picture of the best place, `out/space.png`. Read the picture.
3. Choose with the user, not for them: the roomiest place is not always the right one (weight, wire length,
   access). `--near` pulls it toward a point you care about.
4. Model it: the component as a `"kind": "bought"` part at that position (`add-part` skill), with whatever
   holds it (`mounts` skill). Positions go in `spec.scad` as named values, not pasted numbers.
5. Then prove it properly: `python -m studio.check`, and an `insertion` entry (see the `check` skill) for
   how it gets in. Route its wires with the `wiring` skill.

## Reading the result

- `NO ROOM ... in any orientation`: try it turned (`--turn z`) when the free room runs at an angle to the
  axes (a slanted wall, a wedge-shaped body). Then check the biggest cube it reported against the component. Options: lower
  `--clear`, a smaller component, or change the model. Don't shave the clearance below what assembly needs.
- `N mm to spare beyond the clearance` near zero: it fits on paper. Printed parts are not that exact: prefer
  a place with spare room.
- The grid is about a million cubes (0.5 mm at best). Sizes are rounded up, so a reported place is really
  free; a fit with less than one cube to spare can be missed (two cubes, for a turned box): try `--pitch 0.5`.
- A turned place comes with its `rotate(a = ..., v = [...])` in the line to paste. Prefer an upright place
  with the same room: it is easier to hold and to dimension.

## Limits

Boxes only: a cylinder is its bounding box. Turned about one model axis at a time, not tumbled freely. It knows nothing
about how the thing gets in, how it is held, or heat. `--inside` matters for an open model: the outline of an
open tray includes the space above it.
