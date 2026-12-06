# Text and SVG artwork

**Use for** names, labels, numbers, logos, icons and patterns on a part. How to do it step by step: the
`artwork` skill. Library: `model/art.scad`. Working example: `model/` as shipped.

## Three ways to put artwork on a face

| | Call | Looks like | Notes |
|---|---|---|---|
| **Raised** | `art_raised(pos, face, 0.6)` in a `union()` | stands proud | easiest to read in one colour; wears on handled parts |
| **Engraved** | `art_cut(pos, face, 0.6)` in a `difference()` | sunk in | robust; needs light across it to read in one colour |
| **Inlaid** | `art_cut(...)` plus a part made with `art_fill(...)` | flush, second colour | needs a multi-filament printer (`print_with`), or paint, or a pause |

```openscad
use <art.scad>
module badge_art() { art_svg2d("art/badge.svg", width = 24); }
badge_at = [0, 0, top_z];

module lid()       { difference() { lid_body(); art_cut(badge_at, "top", 0.6) badge_art(); } }
module lid_badge() { art_fill(badge_at, "top", 0.6) badge_art(); }       // "print_with": "lid" in the manifest
```

## Which face, and how it prints

- **On the top face** (printed last): raised and engraved both work. Fine detail is limited by the nozzle
  width (about 0.4 mm lines).
- **On the face printed on the bed**: the sharpest result for inlays and engraving, since the first layer
  is pressed flat. Raised artwork there lifts the part off the bed: avoid.
- **On a vertical wall**: resolution is the layer height, so small text is crisper here than on top.
  Engrave rather than raise: raised letters on a wall have overhanging undersides (the bars of E, F, T).
  Keep engraving shallow (0.4-0.6 mm) so its upper edges bridge.
- **Inlays belong on a face that prints flat**: all the filament changes then fall in two or three layers.
  The same inlay on a wall changes filament on every layer of its height.

## Sizes that print

| | Minimum |
|---|---|
| Stroke width, raised or inlaid | 0.8 mm (two nozzle widths); 0.45 mm can show on a flat top or bed face |
| Gap between strokes, engraved | 0.5 mm |
| Text height (`size`), bold sans | 5 mm on a top face, 4 mm on a wall, 3 mm at best on the bed face |
| Depth or height | 0.4-0.8 mm (2-4 layers). Deeper adds nothing but print time |

`python -m studio.art check ... --min 0.8` measures how much of the artwork is under the limit.

- **Bold sans-serif** fonts print best. Serifs, scripts and light weights lose their thin parts first.
- Raised text reads best 0.6 mm high with a contrasting top (a filament change at that height, or a rub of
  paint over the tops).
- Inside corners come out rounded by the nozzle; sharp tips (a star's points) blunt slightly.

## SVG files: what OpenSCAD does with them

Found by test, and reported by `studio.art check`:

- Every **closed shape is filled**, including ones drawn as outlines with no fill.
- **Open paths and lines** are drawn at their stroke width.
- **`<text>` is dropped.** So are embedded bitmaps.
- Colours are ignored: the file is one flat shape. For a two-colour logo, split it into one SVG per colour
  with the same page size, and place both at the same `pos` so they line up.
- Holes work when the shape is one path with an inner sub-path (a letter O). Two separate overlapping
  shapes are simply merged.
- `art_svg2d(file, width = W)` centres the artwork and scales it to W mm wide, whatever units the file used.

Preparing a file in a drawing program: convert text to paths, convert strokes to paths, union overlapping
shapes, remove clipping, save as plain SVG. Simple icons are often quicker to write by hand as a `<path>`.

## Fonts

- `font = "Family:style=Style"`. Find exact names with `python -m studio.art fonts <word>`.
- **A missing font does not fail**: OpenSCAD quietly uses another one. `studio.art check --text ... --font ...`
  catches it. Run it whenever the font changes, and on another machine before trusting a design there.
- Liberation Sans, Serif and Mono come with OpenSCAD on every platform: use them for anything shared.
- Any other font: put the file in `model/art/` and add `use <art/TheFont.ttf>` to the `.scad` file. Then the
  design works on any computer. Check the font's licence before committing the file to a public repository.

## Getting it right

- **Look at the render from outside the face**: mirrored or upside-down text is the classic mistake. The
  library's faces are right by construction; a custom `[rx, ry, rz]` face needs a look.
- **Text that changes** (a name, a serial number): keep it in a `spec.scad` variable, so a variant is one
  edit or `-D name_text="..."`.
- **Don't let artwork cut through**: depth must be less than the wall behind it, with at least 0.8 mm left.
- **Long text on a short face**: measure first (`studio.art check --text` prints the width) rather than
  guessing the size.
