---
name: part-ids
description: Give each printed part a small engraved ID (a letter or short code) in a spot that is out of sight once assembled, so loose and look-alike parts can be told apart after printing. Use when the user asks to label, number, mark or identify parts, has many similar or mirrored parts, or wants the parts sheet and the printed pieces to match up.
---

# Part IDs

An ID is a CAD feature like any other: a shallow engraving cut with `art_id()` from `model/art.scad`, in the
part's own module. A tool suggests where.

## 1. Ask before adding them

IDs are an extra feature: propose, don't just add. Worth it when parts look alike (left / right, several
lengths of the same link), when there are more than a handful, or when someone else will assemble it.

## 2. Get suggestions

```
python -m studio.ids            # per part: an id, and up to three spots, best first
python -m studio.ids --all
```

Each line is ready to paste:

```
lid: id B (suggested)
    art_id([4.0, -0.5, 30.0], "bottom", "B", size = 4);   // inside the model; 25.0 mm of room, 3.0 mm of wall behind
```

Ranking: hidden against another part > the underside of the whole model > inside the model > visible from
outside. "prints on the bed" means the face is the first layer, where small engraving comes out sharpest.
Parts printed into another part (`print_with`) and bought parts get no ID. "no flat face with room" (a pin,
a thin rod): leave it unmarked and say so, or tell it apart by its filament.

The tool looks at the model at rest, with a few rays: it can call a face "inside" that shows when a lid is
opened, and it knows nothing of what the user considers the show face. Read the suggestion against the
model before using it; a visible spot is only acceptable if the user agrees.

## 3. Cut them in

- `use <art.scad>` in `parts.scad`, then inside the part's `difference()`:
  `art_id(id_at_lid, "bottom", "B", size = id_size);`
- Position and size are named variables in `spec.scad` (`id_size = 4;`, positions tied to the dimensions
  they sit on, e.g. `[0, 0, box.z]`, not the tool's raw numbers when a meaningful expression exists).
- Defaults: 4 mm letters, 0.4 mm deep, bold sans. At least 0.8 mm of wall must remain behind. Don't go
  smaller than 3 mm.
- Keep IDs short: one letter, or letter + digit for families (`L1`, `L2`). Mirrored pairs: `L` and `R`.
- Record it on the part in `model/studio.json`: `"id": "B"`. The parts sheet then shows "marked B".

## 4. Prove it

1. `python -m studio.check` (an ID that breaks through a wall shows as an open mesh or a second body).
2. Render the face it is on and read the letter: `python -m studio.render --part lid --views bottom`.
   It must read the right way round from outside the face.
3. `python -m studio.ids` again: each part now reports its id as "already in the manifest".
4. Tell the user which part has which ID and where to look for it.
