---
name: wiring
description: Plan the real wires in a model - where each cable runs, how long to cut it, whether its route is clear of the parts, how much slack a cable crossing a hinge needs - and produce a wiring table of what connects to what. Use when the user asks about cable routing, wire lengths, a wiring diagram or pinout, connecting boards, servos, LEDs or sensors, or wires that cross a moving joint. (Conductors printed in conductive filament are the circuits skill.)
---

# Wiring

Tool: `python -m studio.wiring` -> `out/wiring/wiring.md` (cables with cut lengths, connections) and
`wiring.json`. Example: `examples/controlbox`. Card: `docs/patterns/electronics-bay.md`.

## 1. Ask

What connects to what, with which cable (single wires, ribbon, a servo lead with its plug, USB), and its
outside diameter. Which connectors must pass through which gaps: the plug is usually the thick part.

## 2. Routes in OpenSCAD, declared in the manifest

A route is a list of points along the cable's centre line, named in the model and printed as a `"$name"`
value so it follows the geometry:

```openscad
lead_path = [[board_x + 27, 0, 10], [tie_at.x, tie_at.y, tie_top + lead_d / 2 + 0.3], [driver_x - 4, -14, 12]];
studio_values = [..., ["lead_path", lead_path]];
```

```json
"cables": [{"name": "signal lead", "d": 3, "from": "controller", "to": "driver", "path": "$lead_path",
            "slack": 15, "extra": 10, "wires": 3, "note": "3-way ribbon"}],
"connections": [{"from": "controller GP0", "to": "driver IN1", "cable": "signal lead", "wire": "yellow", "signal": "step"}]
```

- `d`: outside diameter of the cable or bundle. `slack`: spare length (default 10 % of the route). `extra`:
  for stripping and terminating both ends. `open_end`: the last point is outside the model.
- **A cable that crosses a joint**: write the points on the moving side as `{"at": [x, y, z], "part": "lid"}`.
  They ride on that part, so the cable is measured at every pose: the longest decides the cut length and it
  reports the loop that has to be taken up when the joint closes. Give that loop somewhere to go.
- `through`: parts the cable is meant to pass through (a grommet, a strain-relief clamp).
- Draw the cables in the assembly preview (hulled spheres along the path, as in the example): it makes
  routing mistakes obvious in renders.

## 3. Give the cable a way through

Solid plastic in the way needs a cut: `wire_channel(points, d)` and `tie_slot` from `model/electrics.scad`,
a notch in a wall's rim, a hole with room for the plug. Holding it down: `tie_anchor` from
`model/mounts.scad`. Strain relief at every exit, so a pull on the cable never reaches a solder joint.

## 4. Check

```
python -m studio.wiring
```

| It says | Do |
|---|---|
| `cable X (3 mm) runs through <part> around [x, y, z] at <pose>` | move the route, or cut a channel / notch there. If it only happens at one pose, the moving part crushes the cable there |
| `moves: 65 to 83 mm ... 18 mm of loop to take up` | fine if the loop has room: check with `python -m studio.space` or a render at the closed pose |
| `crosses a moving joint with almost no slack` | add `slack`; a cable pulled tight at one end of the travel breaks |
| `connection ...: cable 'x' is not in "cables"` | a typo, or a cable not yet routed |

The two ends, where the cable plugs in, are left out of the collision test over one diameter (`end_clear`).

## 5. Report

Give the user the cut list and the connections table (`out/wiring/wiring.md`), and say what was not checked:
bend radius, whether each plug passes through its gaps, cables against each other, and current rating.
Add the cables and connectors to `hardware` (`parts-sheet` skill) if they must be bought.
