# Printed circuits: conductive filament, touch pads, LEDs, connections to wires

**Use for** low-voltage electrics built into a print: touch sensors, indicator LEDs, signal lines, and the
places real wires and plugs join them. How to do it step by step: the `circuits` skill. Library:
`model/electrics.scad`. Checker: `python -m studio.circuits`. Working examples: `examples/lightpad` (touch
pad and LED on screw terminals), `examples/coupons` (test pieces for a new filament).

**Low voltage only**: batteries, USB, logic levels. Nothing here goes near mains.

## The one fact everything follows from

Conductive filament is a resistor, not a wire. Carbon-filled PLA is in the region of tens of ohm·cm along
the layers and several times worse across them; a 3 x 2 mm trace 30 mm long is around a kilohm. Metal-filled
filaments are far better and far fussier. Brand, temperature and layer bonding all move the number: **measure
your own** (below) and put it in the filament entry.

| What you want | Does a printed conductor do it? |
|---|---|
| Capacitive touch pad | Yes: almost no current flows, so resistance hardly matters |
| Signal to a microcontroller input, a switch contact | Yes |
| Indicator LED at 1-5 mA | Yes, with short fat traces. The trace is the LED's series resistor |
| A bright LED, 20 mA | Marginal: only with very short, very fat traces or a metal-filled filament |
| Addressable LED strips, motors, servos, anything in the hundreds of mA | No: real wire in a `wire_channel` |

## Conductors

```openscad
use <electrics.scad>
module conductors() {                                   // everything conductive, drawn once
    terminal_pad(term, "top", "M3");
    trace([at_z(term, 4), [5, 8, 4], led_leg], w = 3, h = 2);
    pad(led_leg, d = 4, h = 4);
    touch_pad(touch_at, "top", d = 16, cover = 1);
}
module cutters() { terminal_hole(term, "top", "M3"); led_seat(led_at, "top", leg_span = 7.62); }
module body()   { difference() { shell(); conductors(); cutters(); } }      // plain filament
module traces() { difference() { conductors(); cutters(); } }              // conductive filament, "print_with": "body"
```

- **Short and fat.** Resistance = resistivity x length / (width x height). Doubling the width halves it.
- **Run traces in the layers** (flat in X-Y as printed). Current climbing through layers meets several
  times the resistance, and one bad layer bond opens the circuit. Vertical links: make them wide.
- **Keep nets apart**: 0.8 mm of plain plastic at the very least, 1.5 mm when you can. Stringing and ooze from
  the conductive filament bridge thin gaps. A wipe tower helps.
- **Bury or expose** as you like: buried traces are protected; exposed ones can be probed and repaired with
  conductive paint.
- **Flat on the bed** prints traces best: every filament change then falls in a few layers.

## Touch pads

- Pad 10-20 mm across, under 0.6-2 mm of plain plastic (`touch_pad(..., cover = 1)`). Thinner cover and bigger
  pad: stronger signal.
- Keep other nets and their traces a few millimetres from a pad: a finger over a trace also registers.
- The trace back to the controller can be long and thin; resistance up to tens of kilohms is fine.
- In a software-driven model, a touch pad is an `input` and shows as a button in the viewer (`logic` skill).

## LEDs

- Current = (supply - LED forward voltage) / (resistance of both traces + any resistor).
  `python -m studio.circuits` does this from the real shape: declare the LED under `loads`.
- Red, yellow, green: about 2 V. Blue, white: about 3 V, which leaves little from a 3.3 V supply. Use 5 V.
- Too dim: shorter, fatter traces first. Too bright (it happens with metal-filled filament): the checker
  gives the resistor to add.
- `led_seat` takes a through-hole LED with its legs bent outward (`leg_span = 7.62`), so the two conductors
  they enter are well apart. Mark which side is + in the part's note or with `art_id`.

## Joining wires and plugs to a printed conductor

The joint, not the trace, is usually the weak point. Give every joint a fat island of conductor, and never let
a wire's pull reach it (`wire_channel` and `tie_slot` for strain relief).

| Way | Library | Notes |
|---|---|---|
| **Heat-set insert as a screw terminal** | `terminal_pad` + `terminal_hole` | Metal melted into the conductor over a large area; a screw holds a ring crimp or a bare wire. Reworkable. The default |
| **Pin pushed in hot** ("heat-staked") | `pin_well`, `pin_row` | A header pin, pressed in with a soldering iron. Gives something to solder to or plug onto |
| **Wire pushed in hot** | `wire_well` | Strip, tin, put a kink in the end, press in hot. Small and permanent |
| **Screw clamp** | `clamp_hole` | A screw into the conductor squeezing the wire under a washer. Plastic creeps: fine for touch, check LEDs again after a week |
| **Laid in during the print** | a `wire_channel` crossing the conductor, and a print pause | Probably the best contact; needs a pause and a steady hand |
| **Spring contact, copper tape** | a bare `pad` | For modules that come apart, and for quick experiments |

A dab of conductive paint or conductive epoxy improves any of them.

**Standard plugs** (Dupont, JST-XH, JST-PH, Molex KK): print the housing, use real pins.
`pin_row(pos, face, n, pitch)` makes the wells, each in its own island of conductor; `plug_shroud` adds a
wall that guides the plug on; or drop a bought header into a `header_pocket` and let its tails reach the
wells. At 2.54 mm pitch there is about 1 mm of plain plastic between islands; at 2.0 mm, too little to
trust: fan the conductors out, or bring fine-pitch connectors in on real wire.

The connector and insert sizes in the library are typical values. Measure the parts you have.

## Declaring it: nets and loads

```json
"filaments": {"cond": {"label": "Conductive PLA", "material": "PLA", "conductive": true,
                       "resistivity_ohm_cm": 30, "resistivity_z_ohm_cm": 115}},
"nets": [
  {"name": "touch", "kind": "touch", "parts": ["traces"],
   "pads": [{"name": "terminal", "at": "$term_touch", "r": 3.5}, {"name": "pad", "at": "$touch_pad", "r": 3}]},
  {"name": "led_plus", "kind": "led", "parts": ["traces"],
   "pads": [{"name": "terminal", "at": "$term_plus", "r": 3.5}, {"name": "led", "at": "$led_plus"}]}
],
"loads": [{"name": "led", "supply_v": 5, "vf": 2.0, "want_ma": [1, 20],
           "through": [["led_plus", "terminal", "led"], ["led_minus", "led", "terminal"]]}]
```

A pad is a point on the conductor (printed by the model as a `"$name"` value) and a radius `r` that takes
in the metal's contact area: 1.5 for a pin or leg, 3.5 round an M3 insert. One conductive part can carry
every net: each net owns the piece of conductor its pads sit on.

## Measuring a new filament: the coupons

`examples/coupons` prints in the conductive filament alone:

1. Three flat strips of different lengths. Measure each end to end. Three lengths let the checker separate
   the filament's resistivity from the resistance of your probes' contact.
2. Two upright bars: the same, across the layers.
3. Five bars with a different connection at each end pair (insert, staked pin, staked wire, screw, bare).
   Fit the hardware, measure between the two metal ends: what is left after the bar's own resistance is
   the contact, per end.

```
python -m studio.circuits --project examples/coupons --measured strip_30=820 strip_60=1510 strip_120=2900 bar_z_15=700 bar_z_30=1250
python -m studio.circuits --project examples/coupons --measured contact_insert=260 contact_pin=900
```

Put the resistivity it prints into your filament entry first, then run the contact readings.

## Pitfalls

- Probing printed conductor with meter tips gives hundreds of ohms of contact by itself: press hard, use
  the same spot, or clip onto fitted hardware.
- A trace that measures fine and then drifts: the joint, not the trace. Creep under a clamp, or a pin that
  was not hot enough to bond.
- Conductive filament is abrasive (carbon) or brittle (metal-filled): mind the nozzle, and print it slowly.
- Heat: a trace dropping volts at tens of mA is a small heater. The checker reports milliwatts; keep it low.
- Carbon conductors are fine for touch and logic, but too resistive for anything that needs a clean, fast,
  high-current signal (addressable LED data over long traces, I2C over long traces).
