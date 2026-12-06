---
name: print
description: Make bed-ready STL files for 3D printing with a report (orientation, size, overhang), and optionally publish them as a GitHub release. Use when the user wants to print the model, asks for STLs, or asks about print orientation or supports.
---

# Print files

1. `python -m studio.check` must pass first.
2. `python -m studio.print_prep` (or name parts: `python -m studio.print_prep lid base`).
   - `out/print/<part>.stl` — turned the best way up, sitting on the bed, centred.
   - `out/print/report.json` — per part: which model direction is up, size, volume, weight if solid,
     overhang area still needing support, quantity.
3. Read the report and tell the user, per part: which way up it prints and why, whether supports are needed
   (overhang area near zero = none), quantity, anything close to the bed limits.

If the model uses more than one filament, or the user mentions colours, TPU or a multi-filament printer, use
the `filaments` skill: it adds `out/print/filaments.md`, the plan of which file prints in which filament.

## Controlling it (per part, in `model/studio.json`)

```json
"print": {"up": [0, 0, -1], "qty": 2, "mirror": true, "material": "PETG"}
```

- `up`: the model direction that should point up on the bed. Set it when the automatic choice (least
  overhang among the six axis directions, then lowest) is wrong for strength, surface finish or a face that
  must be flat. Layer lines are weakest in tension across them: orient hooks, clips and snap arms so the
  load runs along the layers.
- `qty`: how many to print. `mirror`: also write `<part>_mirrored.stl` for a left/right pair.
- `"kind": "bought"` or `"print": false` on a part: never printed.

Each file holds only the part: no labels, plates or extras unless the user asks.
Several pieces per print job, or many copies: the `plates` skill packs these files onto plates.

If the overhang is large in every orientation, that is a design question: chamfer the overhang to 45
degrees, split the part, or turn a horizontal hole into a teardrop. Propose the change; don't just accept
supports.

## Sharing files

STLs are generated, so they are git-ignored. To hand them over, zip `out/print/` or, if the user asks for a
release: commit first, then
`gh release create print-YYYY-MM-DD out/print/*.stl out/print/report.json --notes "..."`.
Ask before publishing anything; the repository may be private on purpose.
