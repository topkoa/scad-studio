# Design brief

<!-- Filled in by the new-model skill. Keep it to a page; update it when the goal changes. -->

## What it is

The template's example: a small box with a hinged lid on a printed pin. Replace this file's content when a
real model starts.

## Must fit / hold

| Thing | Size (mm) | Source |
|---|---|---|
| Inside of the box | 76 x 46 x 28 | chosen |

## Parts

| Part | What | Made how |
|---|---|---|
| `base` | Box with two hinge knuckles, text engraved on the front | printed |
| `lid` | Lid with the centre knuckle and a thumb tab | printed |
| `pin` | Hinge pin with a head | printed, PETG |
| `lid_mark` | Star (from an SVG) inlaid in the lid, second colour | printed with the lid |
| `feet` | Four flexible grip pads flush in the underside | printed with the base, TPU |

## Motion

| Joint | Travel | Notes |
|---|---|---|
| `lid_open` | 0-110 degrees | about the pin, behind the back wall |

## Control software

None.

## Constraints

- Printer bed 220 x 220 x 250 mm. No supports.

## Open questions

None.
