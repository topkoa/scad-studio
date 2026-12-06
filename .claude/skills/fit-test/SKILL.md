---
name: fit-test
description: Find the clearances the user's printer and filament really need, with a small test print, and feed the results into the model's fit dimensions. Use before the first print of a model with moving, sliding, press-fit or screwed parts, when the user says something came out too tight or too loose, when they change printer, nozzle or filament, or asks what tolerance to use.
---

# Fit test

Printed holes come out small and pins come out fat, by an amount that depends on the printer, the nozzle, the
filament and which way up the part was printed. Guessing costs a long print. A ten-minute test piece does not.

## The ready-made gauge

`examples/fit-test`: a plate with a row of round holes and a row of square slots, 6 mm plus 0 to 0.5 in steps
of 0.1 (each marked), a row of M3 holes straight from `fasteners.scad` (thread, close, clear, countersunk,
heat-set insert, nut trap), and a plug with a 6 mm round end and a 6 mm square end.

```
python -m studio.print_prep --project examples/fit-test      # out/print/gauge.stl, plug.stl
```

Ask the user to print both **in the filament and with the settings the real model will use**, the plug lying
down (as most pins print), and to try the plug in each hole:

| What they find | It gives |
|---|---|
| the smallest hole the plug pushes into with force | press fit (a pin that must stay) |
| the smallest it slides into by hand and turns in | running fit (a hinge pin, a slide) |
| the same for the square end | fits for tabs and slots, usually 0.1 more |
| an M3 screw in the thread, close and clear holes; an insert in its hole | whether `fit` on the fastener modules needs adjusting |

## Putting the answers in the model

Fits are named values in `spec.scad`, never numbers inside modules:

```openscad
pin_fit   = 0.2;    // press: from the fit test, <date>, <filament>
pin_free  = 0.4;    // running
```

Fastener holes take `fit = ...`; set it once as a named value and pass it. Note in `docs/STATUS.md` which
printer and filament the numbers came from. They are diametral: 0.4 means 0.2 a side.

## When the model needs its own test piece

A snap fit, a thread, a dovetail or an odd shape is not on the gauge. Make a coupon from the model itself:
a part that is only the joint (`intersection()` of the real part with a small box round the feature), added
as its own part with `"print": {...}` and removed once it has done its job. That tests the real geometry,
which is the point. Vary one dimension across two or three copies when unsure.

## Rules

- Don't promise a fit from typical numbers. Say what the model assumes and that the test piece settles it.
- One change at a time: new filament or nozzle means the test again.
- `studio.check` needs real clearance between moving parts in the CAD (0.3 to 0.5 mm); the fit test tells
  you where in that range to be.
