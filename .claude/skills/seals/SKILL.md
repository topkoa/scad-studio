---
name: seals
description: Make a joint between printed parts water- and dust-tight - an O-ring or O-ring cord in a groove, a bead of flexible filament (TPU) printed into a lid, a flat gasket, a grommet for a cable - from the seals library, with the squeeze set by the geometry and checked. Use when the user wants a box, lid or housing to be waterproof, weatherproof, splash-proof, rain-proof, dust-proof or sealed, mentions O-rings, gaskets, seals, an IP rating, outdoor use, a cable gland or grommet, or a TPU seal.
---

# Seals

Library: `model/seals.scad` (read its header: every module and helper). Recipe and the reasons:
`docs/patterns/seals.md`. Worked example: `examples/sealedbox` (a TPU bead printed into a lid, a ridge on the
rim, screws outside the seal, a cable grommet).

## 1. Ask what you cannot infer

- **Sealed against what**: rain from above, spray and dust from any side, or under water. Rain from above often
  needs no seal, only a lid that overlaps and openings underneath. Under water is beyond a printed box on its
  own: say so before designing.
- **What goes through the wall**: cables, buttons, a window, a vent. Each is its own leak.
- **Their printer**: one filament or several. Several: a TPU bead printed into the lid. One: an O-ring cord in
  a groove (bought), or a gasket printed separately in TPU.
- **How often it is opened**. Often: an O-ring or a printed bead. Rarely: either, or a gasket.

## 2. Lay it out

- The seal is **one unbroken loop** round the opening, with rounded corners, on a face that prints smooth (the
  top of a print or the face on the bed).
- **Screws outside the loop**, on posts outside the wall, no more than about 50 mm apart; a lid 3 mm or more.
- **Faces that meet** set the squeeze: lid on rim, hard to hard. Never the screws.
- 1 mm or more of lid outside the groove.

Dimensions in `spec.scad`: the seal line (`size`, corner radius), cord or bead size, ridge height. Squeeze from
the library, with the check in the model:

```openscad
squeeze = seal_squeeze(bead_depth, tongue = tongue_h);
seal_check("lid seal", squeeze);                      // stops the build outside 10 to 30 %
```

## 3. Parts and manifest

| Seal | Geometry | Manifest |
|---|---|---|
| TPU bead | `seal_groove` cut in the lid, `seal_bead` as its own part, `seal_tongue` on the other part | seal: `"filament"` a TPU, `"print_with": "lid"` |
| O-ring / cord | `oring_groove` cut in one part, flat face on the other, `oring_cord` as a part | ring: `"kind": "bought"`, `"flexible": true`; a `hardware` or `item` line with `seal_length` or `oring_id` |
| Flat gasket | `gasket_flat` minus the screw holes; stops that leave the squeezed gap | gasket: `"filament"` a TPU, its own print |
| Grommet | hole of `grommet_hole_d` in the wall, `grommet` as a part | `"filament"` a TPU |

A seal on the underside of a lid: `translate([0, 0, face_z]) mirror([0, 0, 1]) seal_groove(...)`.

## 4. Check and look

`python -m studio.check`. A seal that works shows as a **note**: "seal is flexible: squeezed by ... against
box". No note: the seal touches nothing. An overlap reported as a **problem**: the seal part is not marked
flexible (its filament's material, or `"flexible": true` on a bought part). Render a cut through the seal and
look at it: bead in its groove, ridge in the bead, faces meeting.

## 5. Tell the user

- What the check cannot see: whether the printed walls themselves hold water. Four or more walls, five or more
  top and bottom layers, PETG or ASA outdoors, a coat of varnish or epoxy for anything that matters.
- The squeeze, groove and grommet sizes are typical values. Print a short piece of the seal and its mating
  face first (`fit-test` skill).
- Test before trusting: closed, empty, paper towel inside, under a tap.
- Not for mains voltage, and not for holding anything under water or pressure.
