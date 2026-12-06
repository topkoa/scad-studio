---
name: parts-sheet
description: Make a parts sheet (bill of materials) for the model - what to print with quantities and filament, what to buy (bought parts, screws and other hardware), filament weights, the assembly steps - as a printable page with pictures, plus a shopping list by supplier with pack sizes and cost, and every printed part's outline at real size for sorting loose parts. Use when the user asks for a parts list, BOM, shopping list, what to buy or what it costs, how much filament it takes, or a sheet to lay printed parts on.
---

# Parts sheet

```
python -m studio.sheet            # out/sheet/parts.html (printable), parts.md, parts.json, img/
python -m studio.sheet --no-pictures
python -m studio.sheet --builds 3     # the shopping list for three of them
python -m studio.sheet --outlines     # also out/sheet/outlines.html: each printed part's outline at real size
```

It exports first, then reads the manifest and the meshes. Nothing is typed twice: fix the manifest, not the
sheet.

## What feeds each section

| Section | Comes from |
|---|---|
| **Print** | every part not `"kind": "bought"` and not `"print": false`. Quantity: `"print": {"qty": n}` (doubled by `"mirror": true`). Filament from the part's `filament` |
| **Filament** | solid weight per filament, quantities included |
| **Buy** | parts with `"kind": "bought"`, counted together when their `"item"` text is the same; and the manifest's `"hardware"` list |
| **Shown for reference** | parts with `"print": false` that are not bought (the router a mount is for) |
| **Assembly** | the manifest's `steps` (`explode` skill) |

## Before running it: make the manifest say what is really needed

1. **Bought parts that are modelled** (servo, bearing, magnet, board): give each `"item"`: the text someone
   would search a shop for, with the size that matters (`"item": "MG90S micro servo"`,
   `"item": "608 bearing, 8 x 22 x 7"`). Four identical magnets modelled as four parts with the same `item`
   become one line of 4. One part that draws several pieces: `"qty": 4` on it.
2. **Hardware that is not modelled** (screws, nuts, inserts, glue, wire): the top-level list
   ```json
   "hardware": [
     {"item": "M3 x 8 socket-head screw", "qty": 4, "for": "lid to base"},
     {"item": "M3 heat-set insert, 4.6 mm OD", "qty": 4, "for": "base corners", "note": "set with a soldering iron"}
   ]
   ```
   Work the list out from the CAD: every screw hole, insert pocket and magnet pocket in `spec.scad` should be
   accounted for by a modelled bought part or a hardware line. Take lengths from the dimensions (a screw
   through a 3 mm lid into a 6 mm boss: 8 mm), don't guess. Ask the user when a choice is theirs (head
   type, what they already have).
3. **Notes worth printing**: `"note": "..."` on any part appears in its row (e.g. "print two extra, they are
   easy to lose").
4. Quantities of printed parts: `"print": {"qty": 2}`.

## After running it

- Read `out/sheet/parts.md` yourself and check it against the model: is every part there once, are the
  quantities right, does every fastener hole have its screw?
- Give the user the path to `out/sheet/parts.html` (opens in a browser; prints cleanly) and a three-line
  summary: pieces to print, things to buy, filament.
- **Weights are for solid parts**: an upper limit. Say so. The slicer's figure, with the user's infill, is the
  real one.
- `out/` is git-ignored. If the user wants the sheet kept with the design or published, copy it somewhere
  tracked (e.g. `docs/parts/`) and say you did.

## Shopping list: `out/sheet/buy.md`

Written whenever there is something to buy: items grouped by supplier, how many packs, cost, a tick box.
The purchase details are the user's to give. Never invent a price, a supplier or a link: ask, or leave them
out (the list still works, with "no supplier chosen" and no totals).

- On a hardware row or a bought part: `"supplier"`, `"price"` (of one pack), `"pack"` (pieces in a pack,
  default 1), `"url"`, `"status"` (`"have"` or `"ordered"`: listed but left out of what is still to buy).
- For hardware the model prints (`"hardware": "$hardware"`), and to keep parts tidy, the same fields go in a
  table keyed by the item's exact text:
  `"buy": {"M3 heat-set insert": {"supplier": "...", "pack": 100, "price": 6.0, "status": "have"}}`
- `"currency": "EUR"` at the top level labels the totals. `--builds N` multiplies the quantities.
- Packs are rounded up: 8 screws from packs of 50 is one pack.

## Outlines at real size: `--outlines`

`out/sheet/outlines.html` draws each printed object's footprint as it lies on the bed, at 1:1, with its
name, ID and quantity. Printed on paper it is a sorting mat: lay each loose part on its outline. Tell the
user to print at 100 % ("actual size", not "fit to page") and to check the 50 mm bar on the page with a
ruler. Look-alike parts are easier still with engraved IDs (`part-ids` skill).

The sheet does not check stock or look prices up.
