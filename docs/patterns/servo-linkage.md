# Servo, horn and pushrod (custom kinematics)

**Use for** motion where the driven angle is not a fixed multiple of the driving one: a servo horn pushing a
rod to a lever, a four-bar linkage, a crank and slider, a cam. For a servo sitting directly on the axis, a
`map.linear` table is enough and you don't need this.

## Idea

The joint tree stays in the manifest (lever is a revolute joint, horn is a revolute joint). What changes is
*who sets the values*: a function works out the following joints from the driving one.

- Model with control software: `control/kinematics.py`, `joints(actuators, joints) -> dict`.
  Used by the simulator and by `studio.check`.
- Model moved by hand only: `model/kinematics.js`, `export function derive(joints, manifest)`, with
  `"kinematics": true` and the followers marked `"driven": true`. Viewer only; the checker skips them.

## The geometry, once, in OpenSCAD

```openscad
horn_r   = 12;                      // servo shaft to rod hole
lever_r  = 30;                      // lever pivot to rod hole
rod_len  = norm(lever_hole_rest - horn_hole_rest);
studio_values = [["servo_pos", servo_pos], ["lever_pos", lever_pos],
                 ["horn_r", horn_r], ["lever_r", lever_r], ["rod_len", rod_len]];
```

## Python (control/kinematics.py)

```python
import json, math
from pathlib import Path

V = json.loads((Path(__file__).resolve().parent.parent / "out/view/manifest.json").read_text())["values"]
REST_FLAP = 0.0        # set to what the formula below gives at the rest input, so the joint reads 0 at rest

def joints(actuators, joints):
    a = math.radians(actuators["lift_servo"] - 90)                  # horn angle from its rest
    # horn hole position in the plane of the linkage
    hx = V["servo_pos"][0] + V["horn_r"] * math.cos(a)
    hz = V["servo_pos"][2] + V["horn_r"] * math.sin(a)
    # lever hole lies on a circle of lever_r about the lever pivot, rod_len from the horn hole:
    dx, dz = hx - V["lever_pos"][0], hz - V["lever_pos"][2]
    d = math.hypot(dx, dz)
    k = (d * d + V["lever_r"] ** 2 - V["rod_len"] ** 2) / (2 * d * V["lever_r"])
    lever = math.atan2(dz, dx) + math.acos(max(-1, min(1, k)))      # pick the branch that matches rest
    return {"horn": math.degrees(a), "flap": math.degrees(lever) - REST_FLAP}
```

Two circles meet in two places: pick the `+` or `-` branch that gives the rest pose at the rest input, and
subtract the rest angle so the joint reads 0 at rest.

## The rod itself

A rod's ends follow two different parts, so it can't just have a parent. Simplest: leave the rod out of the
moving model, or parent it to the horn and accept that its far end drifts. To show it properly give it its
own revolute joint about the horn hole and return that angle from the same function.

## Getting it right

- **Check against the CAD.** At a few inputs, compare the function's result with a render posed by the same
  numbers (`studio.render --set`). Rod length must stay constant: assert it in a quick test.
- **Lock-up.** Near where horn and rod line up, a small servo move gives almost none at the lever and loads
  go very high. Keep the working range away from it; if `acos` gets an argument outside -1..1 the linkage
  can't reach, so narrow the actuator `range`.
- **Don't type lengths twice.** Read them from `values` as above.
