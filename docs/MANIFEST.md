# The manifest: `model/studio.json`

One file that says what the model consists of. The exporter, viewer, checks, print prep and simulator all read
it. Geometry stays in OpenSCAD; this file only names things and says how they relate.

Complete examples: `model/studio.json` (moving), `examples/bracket/model/studio.json` (static),
`examples/waver/model/studio.json` (software-driven).

## Top level

| Field | Meaning |
|---|---|
| `name`, `description` | Shown in the viewer. A `name` of `hinged-box` marks an untouched template |
| `source` | The `.scad` file with the part dispatch. Default `model/parts.scad` |
| `selector` | The OpenSCAD variable that picks a part. Default `part` |
| `assembly` | Selector value that draws the whole model, for renders. Default `assembly` |
| `defines` | Extra OpenSCAD variables set on every run, e.g. `{"detail": 2}` |
| `bed` | Printer bed `[x, y, z]` mm |
| `parts` | List of parts (below). Required |
| `joints` | `{id: {"min", "max", "rest", "label", "unit"}}`. Degrees for revolute, mm for prismatic. `"driven": true` = set by `model/kinematics.js`, no slider |
| `coupled` | `[{"joint", "from", "ratio", "offset"}]`: joint = from x ratio + offset |
| `kinematics` | `true` to load `model/kinematics.js` (`export function derive(joints, manifest)`) |
| `animations` | `[{"name", "loop", "keys": [{"t": seconds, "<joint>": value, ...}]}]` |
| `steps` | Assembly steps: `[{"title", "text", "parts": [names]}]` |
| `filaments` | The spools: `{id: {"label", "material", "color", "slot", ...}}` (below) |
| `hardware` | Things to buy that are not modelled: `[{"item": "M3 x 8 screw", "qty": 4, "for": "lid to base", "note": ""}]`, or `"$name"` for a list the model prints as `[[item, qty, for, note], ...]`. For the parts sheet |
| `access` | Spots a tool must reach, checked by `studio.check`: `[{"name", "at": point, points or "$name", "from": [x, y, z] the way the tool comes from, "tool_d": 6, "tool_len": 80, "without": [parts not yet fitted], "pose": {joint: value}, "part": part the spots ride on}]` |
| `nets`, `loads`, `circuits` | Printed conductors, checked by `studio.circuits` (below) |
| `allow_overlap` | Pairs of parts meant to interfere: `[["a", "b"]]` |
| `check` | `{"overlap_mm3": 0.5}` collision threshold |
| `actuators`, `inputs`, `indicators`, `control` | Control software (below) |

## Parts

```json
{"name": "lid", "label": "Lid", "color": "#6ea8d8", "group": "box", "parent": "base",
 "explode": [0, 0, 35],
 "joint": {"id": "lid_open", "type": "revolute", "origin": "$hinge_pos", "axis": [-1, 0, 0]},
 "print": {"up": [0, 0, 1], "qty": 1, "mirror": false, "material": "PLA"}}
```

| Field | Meaning |
|---|---|
| `name` | `lower_snake_case`. Also the selector value and the module name |
| `label`, `color`, `group` | For the viewer's parts list. `"metal": true` for a metallic look |
| `parent` | The part this one is fixed to or hinged on; it follows the parent's motion |
| `explode` | Offset in mm at 100% pull-apart, in the part's rest frame |
| `joint` | How it moves relative to its parent: `revolute` (needs `origin`, `axis`) or `prismatic` (`axis`) |
| `kind` | `"bought"`: shown and collision-checked, never printed |
| `id` | The ID engraved on the part (`part-ids` skill), shown in the parts sheet |
| `item`, `qty`, `note` | For the parts sheet. `item`: what a bought part is called in a shop (same text = counted together); `qty`: pieces one bought part draws; `note`: printed in the part's row |
| `filament` | Id from `filaments`: what this part is printed in. Sets its colour in the viewer when `color` is absent |
| `print_with` | Name of another part this one is printed fused into, as one multi-filament object |
| `print` | `false`, or options for `studio.print_prep` |
| `source`, `select`, `defines` | Per-part overrides: another `.scad` file, another selector value, extra variables |

## Filaments

```json
"filaments": {
  "body": {"label": "Sand PLA", "material": "PLA", "color": "#d8b26e", "slot": 1},
  "soft": {"label": "Black TPU 95A", "material": "TPU", "color": "#2b2b2e", "shore": "95A", "notes": "print slowly"}
}
```

| Field | Meaning |
|---|---|
| id | `lower_snake_case`; name it for its job (`body`, `accent`, `soft`) |
| `label`, `color` | Shown in the viewer and the plan |
| `material` | Free text (`PLA`, `PETG-CF`, `TPU 95A`, ...). Its first letters set density, whether the part is flexible, and bonding advice; unknown materials are fine |
| `density`, `flexible` | Override what `material` implies |
| `slot` | Optional feeder slot or toolhead number, for the plan |
| `conductive`, `resistivity_ohm_cm`, `resistivity_z_ohm_cm` | A conductive filament: resistivity along the layers and across them (measure with `examples/coupons`) |
| anything else | Kept and printed in the plan (`shore`, `brand`, `notes`, `nozzle`) |

Not tied to any printer or slicer: `studio.print_prep` writes aligned STL files and `out/print/filaments.md`.
See the `filaments` skill and `docs/patterns/multi-material.md`.

## Values from OpenSCAD: `"$name"`

Anywhere a value is needed you can write `"$name"`. The exporter fills it in from the model, which prints it:

```openscad
studio_values = [["hinge_pos", hinge_pos], ["arm_len", arm_len]];
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));
```

So a pivot is defined once, in OpenSCAD. All printed values also land in `out/view/manifest.json` under
`values`, where control code can read them.

## Printed circuits

```json
"nets": [{"name": "led_plus", "kind": "led", "parts": ["traces"],
          "pads": [{"name": "terminal", "at": "$term_plus", "r": 3.5}, {"name": "led", "at": "$led_plus"}],
          "max_ohm": 5000, "current_ma": 5, "max_drop_v": 1.0}],
"loads": [{"name": "led", "supply_v": 5, "vf": 2.0, "series_ohm": 0, "want_ma": [1, 20],
           "through": [["led_plus", "terminal", "led"], ["led_minus", "led", "terminal"]]}],
"circuits": {"clearance_mm": 0.8}
```

| Field | Meaning |
|---|---|
| `nets[].parts` | The conductive part(s) the net is made of. One part may carry several nets: each owns the piece of conductor its pads are on |
| `nets[].pads` | Named points on the conductor: `at` (a point or `"$name"`), `r` (radius that counts as contact, default 1.5 mm) |
| `nets[].kind` | `touch`, `signal`, `led`, `power`: a label |
| `nets[].max_ohm`, `current_ma`, `max_drop_v` | Optional limits, between the first pad and each other pad |
| `nets[].fit` | `"xy"` or `"z"`: a test strip whose measured resistance gives the filament's resistivity (`--measured`) |
| `loads[].through` | The path the current takes: `[net, from pad, to pad]` hops |
| `loads[].supply_v`, `vf`, `series_ohm`, `want_ma` | Supply, voltage the load itself drops (an LED's forward voltage), extra series resistance, acceptable current `[min, max]` |
| `circuits.clearance_mm` | Least plain plastic between two nets (default 0.8) |

## Control software

```json
"actuators": [{"id": "arm_servo", "label": "Arm servo", "type": "servo", "range": [0, 180], "rest": 90,
               "speed": 360, "drives": "arm_angle", "map": {"linear": [[0, -80], [180, 80]]}, "hw": {...}}],
"inputs": [{"id": "wave", "type": "button", "label": "Wave!"},
           {"id": "energy", "type": "range", "min": 0.2, "max": 2, "value": 1},
           {"id": "armed", "type": "toggle"}],
"indicators": [{"id": "light", "part": "lens", "type": "rgb", "hw": {...}}],
"control": {"module": "control.main", "hz": 50, "modes": ["idle", "wave"]}
```

| Field | Meaning |
|---|---|
| actuator `range` | Hard limits; the rig never commands outside them |
| actuator `speed` | Units per second it can move; omit for instant |
| actuator `rest` | Where it starts |
| actuator `drives` + `map.linear` | Joint it moves, and `[actuator value, joint value]` pairs. No map: one to one |
| input `type` | `button` (momentary), `toggle`, `range` (`min`, `max`, `value`) |
| indicator `part` | The part that lights up in the viewer |
| `control.module` | Python module with `class Controller` (`control/main.py` in the project root) |
| `control.hz` | Ticks per second |
| `control.modes` | Mode names; the first is the starting one. `manual` is always added |
| `hw` | Free-form wiring data for `control/drivers_hw.py`; ignored by the simulator |

For linkages, `control/kinematics.py` with `joints(actuators, joints) -> dict` replaces the linear map.

Unknown fields are kept and ignored, so a project can add its own.
