# Seals: keeping water and dust out

**Use for** a box that lives outdoors or gets splashed, a lid that must keep dust out, a cable through a wall.
Library: `model/seals.scad`. Working example: `examples/sealedbox`.

**Don't use for** anything held under water, under pressure, or where a leak does harm (mains electrics, fuel,
food). A printed box with a seal is rain- and splash-proof at best, and only after you have tested it.

## First, what "sealed" can mean for a print

| Wanted | What it takes |
|---|---|
| Rain from above | No seal at all: a lid with a skirt that overlaps the rim, openings underneath, a drip edge. Water runs off |
| Rain, spray and dust from any side | A squeezed seal round every opening, as on this page. Printed walls made tight (below) |
| Under water | Not a printed box on its own. A coating over the whole part, a proper O-ring, and a test at depth |

**The walls leak before the seal does.** A printed wall is a stack of threads with gaps. For anything that has
to keep water out: four or more walls, five or more top and bottom layers, a little extra flow, PETG or ASA
(not PLA outdoors: it softens in the sun), no seam across a sealing face. A brushed coat of epoxy or a clear
varnish closes the rest. Say this to the user: the CAD cannot check it.

## The rules every seal follows

1. **A soft thing squeezed by a known amount.** 10 to 30 % of its thickness. Under that it does not seal; over
   that the screws cannot close it and the lid bows. `seal_check(what, squeeze)` stops the build outside it.
2. **Hard faces set the squeeze, not the screws.** The lid meets the rim face to face; the seal sits in a groove
   whose depth leaves it proud by the squeeze. Tightening further adds nothing, and cannot crush the seal.
3. **Screws outside the seal line.** A screw hole inside it is a leak. Put the posts outside the wall.
4. **Screws close together and a stiff lid.** Between screws the lid bows and the squeeze drops. No more than
   about 50 mm apart on a 3 to 4 mm lid; closer on a thin one.
5. **One unbroken loop**, with rounded corners. A seal that ends, or turns a sharp corner, leaks there.
6. **A smooth face to seal on.** The top of a print (ironed if you can) or the face on the bed. Never across
   layer lines if it can be helped: a seal on the side of a print bridges ridges.

## The seal line

Every loop is described by its centreline: `size = [x, y]`, corners rounded to `r`, in the plane Z = 0, the part
that holds the seal below it. A circle of diameter d is `[d, d]` with `r = d / 2`. On the underside of a lid,
wrap the call in `mirror([0, 0, 1])`.

## A bead of TPU printed into the lid

Needs a printer that prints two filaments in one job. No loose part, nothing to lose or pinch.

```openscad
use <seals.scad>
squeeze = seal_squeeze(bead_depth, tongue = tongue_h);       // 0.5 into 2 = 25 %
seal_check("lid seal", squeeze);
module lid()  { difference() { ...; translate([0, 0, top]) mirror([0, 0, 1]) seal_groove(line, r, 2.4, bead_depth); } }
module seal() { translate([0, 0, top]) mirror([0, 0, 1]) seal_bead(line, r, 2.4, bead_depth); }
module box()  { ...; translate([0, 0, top]) seal_tongue(line, r, 1.2, tongue_h); }      // the ridge that presses in
```

```json
{"name": "seal", "filament": "rubber", "parent": "lid", "print_with": "lid"}
```

The bead is flush with the lid; a narrow ridge on the other part presses into it. The ridge is narrower than
the bead so the TPU it pushes aside has somewhere to go. Print the lid with the seal's face up, so the bead is
laid last. `studio.check` reports the ridge in the bead as a note ("seal is flexible: squeezed against box"):
that is the seal working. No note means no contact.

Without a ridge: `seal_bead(..., proud = 0.4)` against a flat face, `seal_squeeze(depth, proud = 0.4)`.

## An O-ring or O-ring cord in a groove

For any printer. Cord (sold by the metre, cut and glued end to end with cyanoacrylate) follows any loop; a
stock ring suits a circle.

```openscad
module box() { difference() { ...; translate([0, 0, top]) oring_groove(line, r, cs = 2); } }
module ring() { translate([0, 0, top]) oring_cord(line, r, cs = 2); }       // a bought part
```

The groove is `cs x (1 - squeeze)` deep (20 % squeeze by default) and wide enough for the squeezed ring to
spread. The lid's face is flat. `seal_length(line, r)` is the length of cord to cut; `oring_id(line, r, cs)` the
inside diameter of a stock ring. Soft cord (silicone, 50 to 60 Shore A) forgives a printed face; hard nitrile
needs a smoother one. Show the ring as a `"kind": "bought"` part with `"flexible": true` so the check reports
its squeeze as a note, and list it in `hardware`.

`oring_groove_radial(d, cs)` cuts a groove round a plug (or, `inside = true`, in a bore) for a ring squeezed
sideways: a plug in a round hole. It seals on the side of a print, across the layers: expect to sand or coat
it, and prefer a face seal where you can.

## A flat gasket

`gasket_flat(line, r, w, t)`: a part of its own in TPU (or cut from sheet, using the outline from
`studio.sheet --outlines`). Between two flat faces it has nothing to stop the screws crushing it: add stops
(posts or a step) that leave a gap of `t x (1 - squeeze)`, and `seal_squeeze(t, proud = 0, tongue = 0, gap = ...)`
does not apply: the squeeze is `1 - gap / t`.

## A cable through a wall

```openscad
difference() { ...; translate(at) rotate([90, 0, 0]) cylinder(d = grommet_hole_d(cable_d), h = wall + 2, center = true); }
module grommet_part() { translate(at) rotate([-90, 0, 0]) grommet(cable_d, wall); }
```

A TPU bush: a flange outside, a barb that springs out inside, a hole a tenth smaller than the cable. Put it on
a side or underneath, never on top, and give the cable a loop below the hole so water drips off before it gets
there. For a round cable that must take a pull, a bought cable gland (M12, PG7) in a plain hole is better: list
it in `hardware`.

## Other openings

- **Buttons, switches, sockets**: bought ones rated for it, with their own seal, in a plain hole.
- **A window or lens**: a flat seal round it, clamped by a frame; or glued in.
- **Pressure**: a sealed box breathes as it warms and cools and will pull water in past the seal. Outdoors, a
  bought vent plug with a membrane, underneath.
- **A hinge**: the pin holes are outside the seal line, or the lid is not hinged.

## Test it

Close it empty with a sheet of dry paper towel inside. Spray it, or hold it under a tap, turning it. Open it.
Then, and not before, put the electronics in.

## Pitfalls

- Screws inside the seal loop.
- No hard stop: the squeeze depends on how hard someone turns a screwdriver.
- A seal across the layer lines of a print, or across its seam.
- A groove so near the lid's edge that the lip outside it is a thread wide: keep 1 mm or more.
- A groove without rounded corners; a cord pushed round a corner tighter than its own thickness.
- A lid 2 mm thick with a screw at each corner of a long box: it bows in the middle.
- TPU fused to PLA: it peels. TPU holds to PETG.
- Believing it: nothing here has been tested on your printer until you test it.
