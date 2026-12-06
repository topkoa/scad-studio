# Springs and springy arms: plastic that bends and comes back

**Use for** a printed spring that returns a button, a latch or a detent; a snap hook that has to move aside
and spring back; anything where the question is "will it break when it bends". Library: `model/flexures.scad`.
Working example: `examples/pushbutton`.

**Don't use for** a spring that stays loaded (plastic creeps: a printed spring held pressed for weeks stays
pressed), a force that matters to within a factor of two, or PLA that must last. Use a bought steel spring and
give it a seat.

## The sum that matters: strain

Bending stretches the outside of the bend. How much, as a fraction of its length, is the strain; every
plastic has a strain it takes again and again, and one where it cracks or stays bent.

```openscad
use <flexures.scad>
strain = beam_strain(length = arm_len, t = arm_t, deflect = hook);     // a springy arm, its tip pushed `hook` aside
flex_check("latch arm", strain, "PETG");                               // stops the build with the numbers if it is too much
```

| Printed in | Strain it takes, bent along its layers |
|---|---|
| PLA | 1.5 % |
| PETG, ABS, ASA | 2.5 % |
| PC | 3 % |
| PA (nylon) | 4 % |
| PP | 6 % |
| TPU | 20 % |

These are typical figures on the careful side (`flex_limit(material)`); filaments differ. Bent across the
layers, halve them, or better, turn the part so it does not. Print one arm or one spring and work it by hand
before a long print.

What moves the strain: it goes up with the thickness and the deflection, and down with the **square** of the
length. An arm twice as long is strained a quarter as much. `beam_travel(length, t, material)` gives the
furthest a given arm may be pushed.

## A snap hook

`snap_latch` in `mounts.scad` is a springy upright with a hook. To get past, the hook must move aside by its
own reach, so `beam_strain(h, arm[1], hook)` is its strain. A short, thick latch is over the limit long before
it looks wrong: the library's default (6.6 mm tall, 1.6 mm thick, 1.2 mm hook) works out near 6.6 %, which
only polypropylene takes. Make it taller, thinner, or the hook smaller, and check.

## A flat spring

```openscad
pitch  = flat_spring_pitch(spring_len, spring_legs);
travel = min(stick_out, flat_spring_travel(spring_w, spring_t, spring_legs, pitch, "PETG"));
module spring() { flat_spring([0, spring_y, 0], length = spring_len, width = spring_w, t = spring_t, h = thick, legs = spring_legs); }
```

A zigzag lying on the bed: bars across, joined at alternate ends, a stub at each end that fuses into the
parts it joins. Pressed end to end, each bar bends a little.

| | |
|---|---|
| `t` | bar thickness, 0.8 to 1.6 mm: two to four lines. Thinner is softer and travels further |
| `width` | bar length. Longer is much softer (the cube) and travels further (the square) |
| `legs` | more bars, more travel, softer |
| `h` | how tall it stands off the bed. Only makes it stiffer, in proportion |
| Travel | `flat_spring_travel(...)`: until the bars touch, or the strain limit, whichever is first |
| Force | `flat_spring_rate(...)` N per mm: an estimate, good to a factor of two |

## Manifest

The spring is its own part, printed with its neighbours and marked as a flexure. The part it pushes gets an
ordinary joint, and the joint's travel comes from the model:

```json
{"name": "spring", "print_with": "frame", "flexure": true},
{"name": "button", "print_with": "frame", "parent": "frame",
 "joint": {"id": "press", "type": "prismatic", "axis": [0, 1, 0]}}
"joints": {"press": {"min": 0, "max": "$travel", "rest": 0, "unit": "mm"}}
```

The spring is drawn stiff: the button moves into it in the viewer. The checks leave a flexure out of the
collision test and the wall check, and still test the parts it joins against each other.

## Printing

- Flat, as modelled: the bars must lie in the layers. A spring standing up bends across its layers and snaps.
- Print-in-place needs the gap round the moving part: 0.4 mm each side here (`fit-test` skill for your printer).
- No supports, no brim between the bars.

## Pitfalls

- PLA: fine for showing the idea, creeps and cracks in use.
- Bars closer than 0.8 mm fuse into a block: `flat_spring` refuses.
- A spring left pressed: it takes a set. Design it so it rests unloaded, or nearly.
- Taking the force estimate at its word. Print one and weigh it down.
