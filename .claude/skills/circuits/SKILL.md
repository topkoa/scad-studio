---
name: circuits
description: Build low-voltage electrics into a print with conductive filament - printed traces, capacitive touch pads, LEDs, and the connections to real wires and plugs (screw terminals on heat-set inserts, staked pins, JST / Molex / Dupont headers, wire channels) - and check what the conductors will really do (resistance, opens, shorts, LED current). Use when the user mentions conductive filament, printed or built-in wiring, traces, touch sensors or touch buttons, wiring an LED into a part, connectors or plugs on a print, or asks whether a printed conductor will work.
---

# Printed circuits

Library: `model/electrics.scad` (read its header). Rules and reasons: `docs/patterns/printed-circuits.md`.
Examples: `examples/lightpad` (touch pad + LED on screw terminals), `examples/coupons` (test pieces).
Low voltage only: batteries, USB, logic. Refuse mains.

**Say this early, plainly**: conductive filament is a resistor, not a wire. Touch pads and signals work
well; an indicator LED works dimly to moderately with short fat traces; anything hungry (LED strips, motors)
needs real wire, which the model can route (`wire_channel`). Decide per net, with numbers, not hope.

## 1. Ask

- What is being connected (touch pad, LED and its colour, a signal), and the supply voltage.
- Which conductive filament, and whether they have measured it. If not: the numbers are placeholders until
  the coupons are printed (step 6). Never present a calculated current as a promise.
- How wires will join it: default is a screw terminal on a heat-set insert. A standard plug: which one, how
  many pins.
- Can their printer print two filaments in one object? If not, conductors must be separate pieces fitted
  into the body (still works: model them as ordinary parts with clearance instead of `print_with`).

## 2. Filament

In `model/studio.json` (`filaments` skill for the rest):

```json
"cond": {"label": "Conductive PLA", "material": "PLA", "color": "#33363b", "conductive": true,
         "resistivity_ohm_cm": 30, "resistivity_z_ohm_cm": 115}
```

`resistivity_ohm_cm` is along the layers, `_z_` across them. Take them from the user's measurement, else the
maker's sheet, else leave 30 / 115 and say it is a guess for carbon PLA.

## 3. Model the conductors and the connections

Pattern (see `examples/lightpad/model/parts.scad`): one `conductors()` module with every `trace`, `pad`,
`terminal_pad` and `touch_pad`; one `cutters()` module with every `terminal_hole`, `pin_row`, `led_seat`...;
then

```openscad
module body()   { difference() { shell(); conductors(); cutters(); } }
module traces() { difference() { intersection() { shell(); conductors(); } cutters(); } }
```

- `traces` is a part of its own: conductive filament, `"print_with": "body"`, `"parent": "body"` (`add-part` skill).
- Positions are named in `spec.scad`. Use `led_leg_points`, `pin_points`, `electric_point` to get the points
  pads and nets need, rather than repeating arithmetic.
- Rules that matter: traces flat in the print's layers; short and fat where current flows (start at 3 x 2 mm);
  1.5 mm of plain plastic between nets where there is room, never under 0.8; a fat island at every joint;
  strain relief (`wire_channel`, `tie_slot`) so a wire's pull never reaches a joint.
- Touch pad: 10-20 mm across, `cover` 0.6-2 mm, other nets kept a few mm away.
- LED: `led_seat(..., leg_span = 7.62)` and a `pad` at each of `led_leg_points(...)`.
- Plug: `pin_row` wells each inside its own `pad`, `plug_shroud` or `header_pocket` round them. Check the
  connector's real size with the user: the library's table is typical values.
- Real wire for real current: `wire_channel(points, d)`, with the connector pocket at its end.

## 4. Declare nets and loads

Add each pad's point to `studio_values`, then in the manifest:

```json
"nets": [{"name": "led_plus", "kind": "led", "parts": ["traces"],
          "pads": [{"name": "terminal", "at": "$term_plus", "r": 3.5}, {"name": "led", "at": "$led_plus"}]}],
"loads": [{"name": "led", "supply_v": 5, "vf": 2.0, "series_ohm": 0, "want_ma": [1, 20],
           "through": [["led_plus", "terminal", "led"], ["led_minus", "led", "terminal"]]}]
```

- `kind`: `touch`, `signal`, `led`, `power` (a label for the reader; the checks come from the fields).
- Pad `r`: how far round the point the metal touches conductor. 1.5 for a pin or LED leg, 3.5 round an M3
  insert (the hole itself is empty, so a small `r` there finds nothing).
- Per net, optional limits: `"max_ohm"`, or `"current_ma"` with `"max_drop_v"`.
- `vf`: LED forward voltage (red / yellow / green about 2, blue / white about 3).
- Reference: `docs/MANIFEST.md`.

## 5. Check

```
python -m studio.check        # collisions, printability, tool access to the terminals
python -m studio.circuits     # resistance of every net, opens, shorts, current in every load
```

| It says | Do |
|---|---|
| `OPEN: ... not joined by the conductor` | the trace is broken or misses a pad: look at a render of the traces part |
| `pad ... is not on the conductor (nearest ... mm away)` | the pad point is wrong, or its `r` is too small for a hole |
| `SHORT` / `NEAR SHORT` | move the conductors apart; don't lower `clearance_mm` below 0.8 |
| `only N mA (wants ...)` | shorter and fatter traces, higher supply, a better filament, or real wire. It gives the total resistance to aim for |
| `N mA, more than ...` | add the resistor it suggests (`series_ohm`), and a place for it in the model |
| `pieces of conductor belong to no net` | a forgotten pad, or leftover geometry: remove it |

Then look: `python -m studio.render --part traces`, and the assembly with the body see-through in the viewer.
In the viewer, "colour by net" (under Printed wiring; `window.__view.nets(true)` in a scripted browser)
paints each conductor in the colour of the net whose pad sits on it, with a legend: two nets in one colour
are joined, a conductor in grey ("on no net") has no pad. Tell the user about it: it is the quickest way for
them to see which trace is which. A net can choose its colour: `"color": "#rrggbb"` on the net.
`python -m studio.print_prep` for the filament plan; all filament changes should fall in a few layers.

## 6. Measure, then trust

Before the user relies on any number, have them print `examples/coupons` in their conductive filament (it
needs no second filament) and measure with a multimeter:

```
python -m studio.circuits --project examples/coupons --measured strip_30=<ohms> strip_60=<ohms> strip_120=<ohms> bar_z_15=<ohms> bar_z_30=<ohms>
```

It prints the `resistivity_ohm_cm` and `resistivity_z_ohm_cm` to put in the filament entry (in the coupons'
manifest and in the user's model). Then, with the hardware fitted in the contact bars:

```
python -m studio.circuits --project examples/coupons --measured contact_insert=<ohms> contact_pin=<ohms> contact_wire=<ohms> contact_screw=<ohms>
```

gives ohms per connection for each method. Add that (twice: both ends) to a load's `series_ohm` so the
current figure includes the joints. `--measured` on the user's own model compares a finished print with the
calculation the same way.

## 7. Report honestly

- Each net's resistance, each load's current, and which numbers rest on a measured resistivity versus a guess.
- What was routed as real wire and why.
- The hardware (`fasteners` and `parts-sheet` skills): inserts, screws, pins, the LED.
- Limits: the calculation covers the conductor's shape, not the joints unless `series_ohm` includes them;
  touch sensitivity is not calculated at all (pad size and cover are rules of thumb); the grid is accurate to
  10-15 %; and no check knows about stringing between nets, which is what actually shorts fine gaps.
