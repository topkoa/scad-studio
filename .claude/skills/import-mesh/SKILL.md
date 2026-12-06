---
name: import-mesh
description: Bring a mesh made elsewhere into the model - a downloaded STL, a 3D scan, a sculpt - repaired, scaled to millimetres and recorded with its source and licence, then build on it (hollow it, cut it, add mounts) and check the carving did not break through. Use when the user gives or mentions an STL / OBJ / 3MF file, a scan, a model from a download site, or wants to modify an existing shape instead of drawing one.
---

# Imported meshes

Tool: `python -m studio.mesh`. Meshes live in `model/mesh/`, with `model/mesh/SOURCES.md` saying where each
came from. Card: `docs/patterns/imported-mesh.md`.

## 1. Look before touching

```
python -m studio.mesh info path/to/file.stl
```

Tells you: triangles, size, closed or open, how many bodies, and a guess when the units look wrong (a 3-unit
"skull" is in inches or metres). Ask the user what size it should really be if that is not obvious.

## 2. Ask where it came from

Before importing: **the source (a URL, or "own work") and the licence.** A model repository that contains
someone else's mesh publishes it. If the licence forbids remixing or sharing, say so plainly: it can still be
used in a private repository, and the print files must not be released. Never invent a licence.

## 3. Prepare it

```
python -m studio.mesh prep path/to/file.stl --name skull --source <url> --license "CC BY 4.0" --author "<name>" \
       [--units in | --scale 25.4 | --fit 120] [--center] [--floor]
```

- Repairs (merge vertices, fix facing, close small holes, fuse overlapping bodies), scales, writes
  `model/mesh/skull.stl` and its row in `SOURCES.md`.
- `--center --floor` puts it over the origin standing on Z = 0, which makes everything after easier.
- `PROBLEM: still not closed`: OpenSCAD may refuse to cut it. It needs a mesh editor; say so, don't carry on.
- Keep the original file out of the repository unless the user wants it there.

## 4. Use it in the model

```openscad
module skull_raw() { import("mesh/skull.stl", convexity = 10); }
module shell() { difference() { skull_raw(); cavity(); mount_holes(); } }
```

- Use the mesh **where it lies**: no translate or scale round the import (re-run `prep` instead). Then a pin
  from the viewer, the mesh file and the checks all share one set of coordinates.
- Positions on a mesh cannot be computed: read them from the viewer (the user pins the spot, `marks` skill) or
  from renders with axes, and put them in `spec.scad` as named points.
- Heavy meshes make every export slow. Tens of thousands of triangles is fine; millions is not: ask for a
  decimated copy.

## 5. After carving: did it break through?

```
python -m studio.mesh skin shell --mesh skull --min-wall 1.2
```

Compares the exported part with the prepared mesh:

- `surface missing: about N mm^2 round [x, y, z]`: the original outer surface is gone there. Each one is
  either an opening you cut on purpose or a cavity that came out through the skin. Look at every one
  (`python -m studio.render --part shell`, or the viewer). When all are meant, record the count:
  `--allow-openings N` makes a later extra one fail.
- `wall under 1.2 mm at ...`: the cavity comes too close to the surface there. Move or shrink it.
- Pass `--offset X Y Z` only if the model really must move the mesh.

Then the usual loop: `python -m studio.check`, render, viewer.

## Report

Say what was imported, its size after scaling, its source and licence as recorded, what `skin` found, and
that sharing the result is bound by that licence.
