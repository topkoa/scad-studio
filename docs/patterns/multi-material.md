# Several filaments: colours, flexible parts, mixed materials

**Use for** anything printed in more than one filament: a part per colour, lettering and logos, soft pads
and grips, seals, hard and flexible in one piece. How to declare it: the `filaments` skill. Working example:
`model/` as shipped.

## Two ways to use more than one filament

| | How | Cost |
|---|---|---|
| **A filament per part** | each part has its own `filament`; parts are separate prints, assembled after | none: no filament changes within a print |
| **Several filaments in one object** | the second filament's volume is its own part with `print_with` | a filament change (and purge) on every layer where both appear |

Prefer the first when a joint can do the job: a separate TPU foot pressed into a hole, a lid in another
colour. Use the second for things that can't be assembled: inlaid text, bonded grips, printed-in seals.

## Inlays, text and logos (same material, another colour)

```openscad
module mark_shape(over = 0) { translate([x, y, top - depth]) cylinder(d = 14, h = depth + over); }
module lid()      { difference() { ...; mark_shape(1); } }     // pocket: same shape, overshooting upward
module lid_mark() { mark_shape(); }                            // the insert fills it exactly
```

- **One shape, used twice.** The pocket and the insert come from the same module, so they can't drift apart
  or overlap.
- **Depth**: 2-3 layers (0.4-0.6 mm). Deeper only adds filament changes; one layer can show the colour
  beneath through it.
- **Put it on a face that prints flat** (on the bed or on top). Then all the changes fall in a few layers.
  The same inlay on a vertical wall changes filament on every layer of its height.
- **Text**: `linear_extrude(depth) text("...", size = 8, font = "Liberation Sans:style=Bold", halign = "center")`.
  Keep strokes at least two nozzle widths wide (about 0.9 mm); thin serifs vanish. Mirror text that sits on
  the face printed on the bed only if you model it from the wrong side: model it where it is, and it is right.
- An insert on the underside prints first, straight onto the bed: the crispest result.

## Flexible parts (TPU, TPE)

- **Thickness sets stiffness**: under 1 mm is floppy, 2 mm bends easily, 4 mm and more is firm rubber.
  Shore 95A is the usual printable grade; 85A and softer is harder to feed.
- **Seals and gaskets**: design the flexible part 10-25% thicker than the gap it fills, so it is squeezed.
  `studio.check` reports the squeeze as a note. A round or D-shaped bead seals better than a flat strip.
- **Pads and feet**: flush with the surface, or standing proud by a layer or two. Standing further proud
  lifts the main part off the bed, so it then needs support: `studio.print_prep` shows that as overhang.
- **Grips and bumpers** over a hard core: 1.5-2.5 mm of TPU.
- **Living hinges and straps**: 0.6-1 mm thick, printed flat so layers run along the bend, not across it.
  Model them in the shape they are printed; the viewer does not bend parts.
- **Clearances**: TPU strings and swells a little. Holes come out tight (+0.2 mm); press fits of TPU into
  rigid parts want interference, not clearance (0.2-0.4 mm).
- **No supports under TPU** where it can be avoided: they weld on.

## Different materials in one object: will they hold?

| Pair | Bond | What to do |
|---|---|---|
| Same material, different colour | good | nothing |
| TPU on PLA / PETG / ABS / ASA | fair | add a mechanical lock |
| PLA with PETG, ABS, ASA, nylon, PC | poor | lock mechanically, or don't: this pair is used for supports that peel off |
| Anything not listed | unknown | print a small test first |

`studio.print_prep` prints this advice in the plan when it applies.

**Mechanical locks**, when the bond can't be trusted:

- holes or slots through the rigid part that the second material fills, so it is riveted on;
- a dovetail or undercut groove for a strip or seal;
- a lip of the second material wrapping round an edge;
- a larger contact area with a rough (ribbed) interface.

Also: two materials in one object share one bed and chamber temperature, so pick pairs that print in similar
conditions; and the stiffer, better-sticking material should be the one on the bed.

## Support in another material

A second filament can be the support interface (a material that doesn't bond to the model peels cleanly; a
soluble one washes away). That is a slicer setting, not geometry: it needs no parts here. Record the spool in
`filaments` with a note if the user wants the plan to list it.

## Getting it right

- **Count the filaments** the whole print needs against what the user's printer can hold, before designing
  in a fifth colour.
- **Purge is real**: every layer with a change wastes filament and time. Fewer, thicker bands of the second
  filament beat scattered detail through the height.
- **Every printed part needs a filament** once any are defined; `print_prep` reports the ones without.
- **Name filaments for their job** (`body`, `accent`, `soft`), not their colour, so a spool swap is one edit.
