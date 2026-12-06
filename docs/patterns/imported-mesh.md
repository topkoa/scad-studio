# Imported mesh: building on a shape made elsewhere

**Use for** a downloaded STL, a 3D scan or a sculpt that the model modifies: hollowed, cut open, given mounts.
Skill: `import-mesh`. Tool: `python -m studio.mesh`.

## Bring it in once, properly

```
python -m studio.mesh info  thing.stl
python -m studio.mesh prep  thing.stl --name skull --source <url> --license "CC BY 4.0" --units in --center --floor
```

`prep` writes `model/mesh/skull.stl` (repaired, in millimetres, standing on Z = 0 over the origin) and a row
in `model/mesh/SOURCES.md`. Do the scaling and placing here, not in OpenSCAD: then the file, the viewer's
coordinates and the checks all agree.

**Licence.** A repository that contains a mesh publishes it. Record where it came from and what its licence
allows. No-derivatives and non-commercial terms bind what you make from it too. If the licence does not allow
sharing, keep the repository private and don't release the print files.

## Use it

```openscad
module skull_raw() { import("mesh/skull.stl", convexity = 10); }
module cavity()    { translate(cavity_at) scale(cavity_scale) sphere(d = cavity_d); }       // named in spec.scad
module shell()     { difference() { skull_raw(); cavity(); } }
```

- A mesh has no dimensions to compute from. Get positions by pinning spots in the viewer (the pin's
  coordinates are model coordinates), and name them in `spec.scad`.
- Hollowing: subtract your own shapes. A uniform shell (an inward offset of the mesh) is not something
  OpenSCAD does well on a large mesh; a few scaled spheres and boxes that follow the shape are faster and
  easier to control.
- Splitting for the bed: cut with big boxes, add pins or screws across the cut (`fasteners` skill).
- Every triangle is re-processed on every export. Decimate a scan before `prep`.

## Check the carving

```
python -m studio.mesh skin shell --mesh skull --min-wall 1.2 --allow-openings 2
```

Compares the part with the mesh it was made from: every patch of original surface that is gone (an opening
you meant, or a cavity that came through), and where the wall is thinner than you asked. Once the openings
are the ones you meant, `--allow-openings N` turns any new one into a failure.

## Pitfalls

- Units: STL files carry none. A 3-unit skull is inches or metres, not millimetres.
- A mesh that looks fine but is not closed makes OpenSCAD's cuts fail or vanish. `info` says; a mesh editor
  fixes what `prep` cannot.
- Several shells overlapping (a model exported with its parts merely touching): `prep` fuses them; if it
  cannot, cuts will leave internal walls.
- Thin spots hide on the inside. `skin` samples them; a cut view in the viewer shows them.
- Moving the import in OpenSCAD later shifts every position measured before. Re-run `prep` instead.
