# Electronics bay: boards, components, cables, and getting them in

**Use for** any model with something inside it that is bought, not printed: a controller board, a driver, a
battery, a speaker, and the wires between them. Skills: `fit-inside`, `mounts`, `wiring`, `check`. Working
example: `examples/controlbox`. Low voltage only.

The order that wastes least time:

1. **Find the room** (`python -m studio.space --box X Y Z`), before designing mounts.
2. **Model the component** as a `"kind": "bought"` part where it goes.
3. **Hold it** (`model/mounts.scad`).
4. **Prove it goes in** (`insertion`) and that its screws can be reached (`access`).
5. **Route the cables** (`cables`), then cut what they need.

## Finding room

```
python -m studio.space --box 36 20 8 --name battery --near 0 0 10
```

Free space is what is left inside the outline of the model after every part, at every pose, plus a clearance.
A moving part's whole sweep is kept clear, so a place it offers is free with the lid open and shut. Add the
connector and the bend of the wires to the box: a 50 mm board with a plug in its end needs 65.

## Holding a board

```openscad
use <mounts.scad>
board_standoffs(floor_top, "top", "RPI-ZERO", h = 5);            // in the part's union()
board_standoff_holes(floor_top, "top", "RPI-ZERO", h = 5);       // in its difference()
```

| | |
|---|---|
| Standoff height | 3 mm at least under a board (solder joints); more if anything is mounted underneath |
| Screws | straight into plastic (`kind = "thread"`) for a board that stays; heat-set inserts (`"insert"`) if it comes out often |
| Posts | `base` adds a wider foot. A bare 5 mm post 10 mm tall snaps: brace it or thicken it |
| Card guides | a board on edge between two `card_guide`: tool-free, but it must have a way in from above |
| Snap latches | 1.6 mm arm, 1 to 1.5 mm hook, printed upright; the first one is a guess until printed |
| Connectors | leave the plug's length plus a finger; an opening in the wall where a cable must leave |

The board sizes in the library are typical. Measure the board, or print the hole pattern as a thin plate.

## Getting it in

A component in a pocket it cannot reach is the classic mistake, and the collision check cannot see it: the
assembled model is fine. Declare the way in:

```json
"insertion": [{"name": "driver board into its guides", "parts": ["driver"], "dir": [0, 0, 1], "distance": "$driver_out", "step": 3}],
"access":    [{"name": "controller screws", "at": "$board_screws", "from": [0, 0, 1], "tool_d": 5, "tool_len": 80, "step": 2}]
```

`dir` is the way the part comes out. `step` is the assembly step: parts fitted later are left out, parts
fitted earlier are in the way, as on the bench.

## Cables

```json
"cables": [{"name": "servo lead", "d": 3, "from": "controller", "to": "servo", "path": "$servo_path", "slack": 15, "extra": 10}]
```

- Route along surfaces, round the outside of bends, away from anything that moves or gets warm.
- A cable across a hinge: points on the moving side are written `{"at": [...], "part": "lid"}`. The tool
  measures it at every pose and says how much loop must be taken up. Run it along the hinge axis where you
  can: there the length hardly changes.
- Through a wall: a notch from the rim (the cable can be laid in) beats a hole (the plug has to pass).
- Tie it down within 30 mm of every plug: `tie_anchor` (a bridge on a surface) or `tie_slot` (cut in).
- `python -m studio.wiring` gives the cut lengths and says where a route runs through plastic.

## Pitfalls

- Sizing the pocket to the bare board and forgetting the plug, the wires' bend radius, or the SD card.
- Standoffs that fit the drawing of the board, not the board.
- No way to get a screwdriver to the board screws once the walls are there: `access` finds it.
- A cable cut to the straight-line distance. Routes are longer, and the tool's figure excludes whatever the
  cable does outside the model.
- Heat: a closed box round a regulator or a servo driver needs vents.
