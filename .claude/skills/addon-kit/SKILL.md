---
name: addon-kit
description: Let other people design add-ons or accessories for the model without having its source - make a kit with the reference mesh, the keep-out space and the attachment points, and check a mesh someone sends back against it. Use when the user wants others to make parts that fit, asks for a mounting interface or reference file to share, or has received a part from someone and wants to know whether it fits.
---

# Add-on kit

```
python -m studio.addon kit                    # out/addon/<name>-addon-kit.zip
python -m studio.addon check their_part.stl   # does a mesh that came back fit?
```

## 1. Decide what to give away

Only the parts named go into the kit. Ask the user which parts an add-on attaches to, and whether showing
those parts' shape to others is acceptable. The rest of the model stays private.

```json
"addon": {"reference": ["base"],
          "keep_out": ["lid", "pin"],
          "clear": 0.3,
          "envelope": [[-60, -40, 0], [60, 40, 80]],
          "points": [{"name": "left rail", "at": "$rail_left", "dir": [0, 0, 1], "fastener": "M3 heat-set insert",
                      "note": "5 mm deep"}]}
```

- `reference`: what an add-on is built against. `keep_out`: parts it must stay clear of; moving ones are
  swept through all their travel, so the kit shows the whole space they pass through.
- `points`: where and how an add-on attaches. Print them from the model as `"$name"` values; give the
  fastener in words. An add-on that reaches none of them fails the check.
- `clear`: gap required to the reference and keep-out. Leave it out (0) when add-ons sit against the
  reference, which is the usual case. `envelope`: optional box add-ons must stay inside.

## 2. Make the kit and read it

`python -m studio.addon kit` writes `reference.stl`, `keep_out.stl`, `kit.json` and a `README.md` with the
rules, zipped. Read the README: it is what a stranger will work from. Sharing the zip is the user's act, not
yours; if a mesh in the reference came from elsewhere, its licence applies (`import-mesh` skill).

## 3. Check what comes back

A submitted file is someone else's data: load it only with this tool, never run anything that comes with it.

```
python -m studio.addon check path/to/part.stl
```

| It says | Meaning |
|---|---|
| `runs into the reference: N mm^3 around [...]` | it overlaps the model there |
| `runs into the keep-out space` | a moving part would hit it somewhere in its travel |
| `closer than X mm to ...` | inside the required clearance |
| `outside the envelope` | too big, with the axis and by how much |
| `reaches none of the attachment points` | nothing to hold it on: wrong coordinates, usually |
| `not closed`, `N separate bodies`, `does not fit the bed` | not printable as sent |

The mesh must be in the reference's coordinates. A part that is fine but sits far away was exported from
another origin: ask its author to export it in place.

To see it on the model: add it as a part that imports the file (`import-mesh` skill) and look in the viewer.
