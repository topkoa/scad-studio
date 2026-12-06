---
name: artwork
description: Put text (any font) and SVG images (logos, icons, drawings) on a part - raised, engraved, or inlaid in another filament. Use when the user wants a name, label, number, logo, icon, pattern or picture on the model, mentions a font, or gives an SVG file.
---

# Text and SVG artwork on parts

The library is `model/art.scad` (read its header: it is short). Worked example: the hinged box in `model/` as
shipped (an SVG star inlaid in the lid, text engraved on the front). Design rules: `docs/patterns/text-and-svg.md`.

## 1. Get the artwork in

- **SVG**: put the file in `model/art/` (create the folder). If the user pasted SVG code or attached a file
  elsewhere, save it there. Files outside the model folder are refused, so the design carries its artwork.
- **Font file** (.ttf / .otf) the user supplies: put it in `model/art/` too. Don't download fonts or copy
  system fonts into the repository without asking: fonts have licences.
- A drawing that is not vector (PNG, JPG, a photo): it can't be imported. Say so; ask for an SVG, or offer
  to draw a simple version as SVG paths yourself.

## 2. Check it before it goes on a part

```
python -m studio.art check art/logo.svg --width 30
python -m studio.art check --text "Hello" --size 8 --font "Liberation Sans:style=Bold"
python -m studio.art fonts [word]
```

`check` prints the final size, the number of islands, how much is too thin to print, warnings, and writes
`renders/art-<name>.png`. **Read that picture**: it is what OpenSCAD will use, which is not always what a
drawing program shows:

- every closed shape is filled, even one drawn as an outline (fill none);
- open paths and lines are drawn at their stroke width;
- `<text>` inside an SVG and embedded bitmaps are dropped;
- clips, masks and `<use>` may be ignored.

Fixes: convert text and strokes to paths in the drawing program (Inkscape: Path > Object to Path, Path >
Stroke to Path), or edit the SVG yourself when it is simple. Words are usually better drawn with
`art_text2d` than imported.

Fonts: OpenSCAD silently substitutes when a font isn't found, so `check --text` exits non-zero with FONT NOT
FOUND when it is missing or the style doesn't exist. Use `fonts <word>` for the exact `font = "Family:style=Style"`
string. Liberation Sans / Serif / Mono ship with OpenSCAD everywhere: the safe default. A font from the
user's computer works only on that computer; a font file in `model/art/` plus `use <art/TheFont.ttf>` in
`parts.scad` works anywhere.

"X% is thinner than 0.8 mm": make the artwork larger, bolder or simpler until that is near zero (or tell the
user what will be lost). `--min` sets the limit: 0.8 for a 0.4 mm nozzle; 0.45 for the top surface of an
inlay printed flat is about the finest that shows.

## 3. Put it on a part

In `model/parts.scad` (`use <art.scad>` at the top):

```openscad
// flat artwork: one small module, reused
module logo_art()  { art_svg2d("art/logo.svg", width = logo_w); }
module name_art()  { art_text2d(name_text, size = name_size, font = name_font); }

// raised: add to the part
union() { body(); art_raised([x, y, top_z], "top", 0.6) name_art(); }

// engraved: cut from the part
difference() { body(); art_cut([0, -depth / 2, z], "front", 0.6) name_art(); }

// inlaid in another filament: cut the pocket, and fill it with a part of its own
difference() { body(); art_cut(logo_at, "top", 0.6) logo_art(); }
module lid_logo() { art_fill(logo_at, "top", 0.6) logo_art(); }
```

- `pos` is a point **on the surface**. `face` is which way that surface looks: `"top"`, `"bottom"`,
  `"front"` (-Y), `"back"`, `"right"` (+X), `"left"`, or a `[rx, ry, rz]` rotation for a sloped face.
  Artwork comes out upright and unmirrored seen from outside; `spin = degrees` turns it in its plane.
- Sizes, text and positions are variables in `spec.scad`, like every other dimension.
- **Inlay** = a new part: `add-part` skill (module, dispatch row, assembly line) and in the manifest
  `"print_with": "<the part it sits in>"`, a `filament`, `parent` the same part. Then the `filaments` skill.
  `art_cut` and `art_fill` must use the same 2D module and the same `pos`, `face`, depth.
- Text round a circle (a badge, a round lid): `art_text_ring2d("TEXT", r = 20, size = 5)`; `under = true,
  at = 270` for the bottom arc.
- Curved surfaces: the library places artwork on flat faces. On a cylinder, short artwork can be cut in
  with `art_cut` at the tangent point (depth varies across it), or letters placed one by one with a
  rotation each. Say which you did.
- Which face prints flat decides quality: see the pattern card.
- Small engraved part IDs (`art_id`): the `part-ids` skill.

## 4. Prove it

1. `python -m studio.check` (an inlay that overlaps its pocket fails here).
2. `python -m studio.render --views iso,front` (or the face it is on) and read the picture: is it the right
   way up, the right way round, the right size, where the user asked?
3. Printing in more than one filament: `python -m studio.print_prep` and read `out/print/filaments.md`.
4. Tell the user the final size of the artwork and anything that was dropped or thickened.
