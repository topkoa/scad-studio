---
name: plates
description: Pack the model's print files onto print plates, one plate per print job - quantities laid out, pieces spaced, grouped by filament, with a drawing and a plan. Use when the user wants to print everything in as few jobs as possible, asks how many plates or prints it takes, wants parts arranged on the bed, or needs several copies of a part printed together.
---

# Print plates

```
python -m studio.plates                    # each plate holds objects that use the same filaments
python -m studio.plates --mix --slots 4    # multi-filament printer: different filaments share a plate
python -m studio.plates --gap 8 --margin 10
python -m studio.plates --boxes            # pack the box round each piece, not its real outline
```

It runs `studio.print_prep` first (so orientation, the filament plan and its PROBLEM lines are the same as
the `print` skill's), then lays every piece out: `"print": {"qty": n}` copies and mirrored copies included.
Pieces are packed by the outline of what they cover on the bed, turned in quarter turns where that helps: a
small piece may end up in the crook of an L-shaped one or inside a ring, with the gap kept between the real
outlines.

Output in `out/print/plates/`:

- `plate-N/plate-N.3mf`: the whole plate in one file. Every piece in place, the parts of a multi-filament
  object grouped, each part carrying its filament as a named, coloured material. Plain 3MF: nothing in it is
  specific to a slicer.
- `plate-N/<filament>.stl`: the same plate as one STL per filament, already in place on the bed.
- `plates.md`: the plan. `plates.svg`: a drawing (front of the bed at the bottom). `plates.json`: data.

## Choosing the options: ask, don't assume the printer

- **Bed size** comes from the manifest's `"bed": [x, y, z]`. Check it is the user's printer before packing;
  the template default is 220 x 220 x 250.
- **Single-filament printer, or the user wants one colour per job**: the default. Multi-filament objects
  (an inlay, soft pads) still get plates of their own with the filaments they need.
- **Multi-filament printer**: `--mix --slots <how many filaments it holds>`. Fewer plates, more filament
  changes: every layer where two objects on the plate use different filaments costs a change and a purge.
  Say so, and offer the default as the low-waste choice.
- **Print settings classes** (`"print": {"settings": "strong"}`, `print` skill): objects of different classes
  go on different plates, because most people set walls and infill per plate. The plan says which settings
  each plate needs. `--mix-settings` lets them share (the user then sets them per object in the slicer).
- `--gap`: 6 mm suits most printers. More for tall thin parts, or when the user prints objects one at a time
  ("sequential" printing needs the print head's clearance: ask for the figure, often 30 mm or more, and add
  `--boxes` so no piece is put inside or in the crook of another).
- `--margin`: free space at the bed edge. Raise it for a brim, or for a purge tower / wipe area on a
  multi-filament printer (the tool does not place one: leave the room).

## Telling the user how to use a plate

Read `plates.md` and the drawing yourself first, then say per plate what is on it and which filament each
part takes.

The 3MF file is the easy way: open `plate-N.3mf`, and the plate arrives laid out, with each part's material
named after its filament ("Blue PLA"). What the slicer does with those materials differs: the colours
usually show, the filament assignment may or may not be taken over. So always say: check that each part has
the filament its material names, and don't auto-arrange. This has not been tried in every slicer; if the
user's slicer loads it wrong, fall back to the STL files and tell them which behaviour they saw.

The STL way works everywhere, and the instruction is the same in every slicer:

> Open all the files in the plate's folder at once. When the slicer asks whether to load them as a single
> object with multiple parts, say yes. Don't auto-arrange. Then set each part's filament.

A plate with one file is just that file. Files for single objects, to arrange by hand, stay in `out/print/`.

## Limits to be honest about

- Pieces are packed by their rectangular footprint, a quarter turn allowed. Odd shapes that could nest
  (an L inside an L) are not nested: a slicer's own arrange may fit more.
- Because each filament on a plate is one file, a slicer treats the plate as one object: to drop or move a
  single piece, use the per-object files in `out/print/` instead.
- A plate that mixes material families (PLA with PETG or TPU) is flagged in the plan: bed temperature and
  speeds must suit all of them, and that is the user's call.
- Print time and real filament use are not estimated: the slicer has those.
- An object too big for the bed is reported as a PROBLEM: split the part (`add-part` skill) or change
  `"print": {"up": ...}`.
