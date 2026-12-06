# scad-studio project

CAD by conversation. The user describes a thing; you write OpenSCAD; they look at it in a live 3D viewer, pin
spots on the model with notes; you change the CAD. This file is the working agreement. Design brief:
`docs/SPEC.md`. Design log and what's next: `docs/STATUS.md`.

If `model/studio.json` still says `"name": "hinged-box"`, this is a fresh copy of the template: when the user
describes what they want to make, use the `new-model` skill. Don't ask them to set anything up first.

## The loop

1. User asks for something (in chat, or with marks from the viewer).
2. Edit `model/*.scad` and `model/studio.json`.
3. `python -m studio.check` (exports first). Fix what it reports.
4. Look at it yourself: `python -m studio.render` then read the PNGs in `renders/`. Don't report a change as
   done on the strength of the code alone.
5. Make sure the viewer is running (`view` skill) and tell the user what changed and what to look at.
6. Add a dated line to `docs/STATUS.md`.

## Layout

- `model/` — the design. `studio.json` (manifest: parts, colours, joints, explode, actuators), `spec.scad`
  (shared dimensions), `parts.scad` (one module per part + the `part` dispatch), `art.scad` (text and SVG
  on faces) and `art/` (SVG and font files), `fasteners.scad` (holes for screws, heat-set inserts, nuts,
  magnets), `electrics.scad` (conductive traces, touch pads, terminals, pin headers). Project-owned, except
  the libraries `art.scad`, `fasteners.scad` and `electrics.scad`, which the template updates.
- `control/` — control software, only for models driven by code (`logic` skill). Project-owned.
- `studio/`, `viewer/`, `.claude/`, `docs/patterns/` — the tooling. Template-owned: fix bugs here if you must,
  but don't put project-specific things in them.
- `examples/` — one tiny complete model per tier (static, moving, software-driven). Read them before
  inventing a structure.
- `out/`, `renders/` — generated, git-ignored.

## Tools (run from the project folder; all take `--project DIR`)

| Command | Does |
|---|---|
| `python -m studio.doctor` | Is OpenSCAD found, are the packages there, is the manifest valid |
| `python -m studio.server` | Viewer at http://127.0.0.1:8770/ . Watches `model/` and `control/`, re-exports and reloads by itself. Run it in the background and leave it running |
| `python -m studio.export [--force]` | One STL per part + resolved manifest into `out/view/` (the server does this itself) |
| `python -m studio.render [--part P] [--set joint=value] [--views iso,front,...]` | PNGs in `renders/` for you to look at |
| `python -m studio.check` | Collisions through each joint's travel + closed / one body / fits the bed + a tool reaches every spot in the manifest's `access` list |
| `python -m studio.print_prep [part ...]` | Bed-ready STLs + `out/print/report.json` + filament plan `out/print/filaments.md` |
| `python -m studio.plates [--mix --slots N]` | Print files packed onto plates, one per print job: `out/print/plates/` with a plan and a drawing |
| `python -m studio.circuits [--measured NET=OHMS ...]` | Printed conductors: resistance of each net, opens, shorts, current in each load; resistivity from coupon readings |
| `python -m studio.ids` | Suggest a hidden spot on each part for a small engraved ID (`art_id` in `art.scad`) |
| `python -m studio.sheet` | Parts sheet in `out/sheet/`: what to print, what to buy, filament weights, assembly steps |
| `python -m studio.art check art/x.svg --width 30` / `check --text "..." --font "..."` / `fonts [word]` | Check an SVG or text at its final size (dropped elements, too-thin features, missing font) with a picture; list fonts |
| `python -m studio.sim.run --seconds 5 [--press ID] [--mode M]` | Run the control code without the viewer and print its state |
| `python -m studio.pending_marks [--done all]` | Marks from the viewer not yet handled / archive them |
| `python -m studio.update [--apply]` | Show / apply newer tooling from the template. Never touches the model |

Skills in `.claude/skills/`: `setup`, `new-model`, `view`, `marks`, `add-part`, `motion`, `logic`, `explode`,
`check`, `print`, `plates`, `filaments`, `artwork`, `fasteners`, `circuits`, `part-ids`, `parts-sheet`, `update-template`. Manifest reference: `docs/MANIFEST.md`. Recipes for hinges, linkages, fasteners, printed circuits, multi-filament and
flexible parts, servos, lights, buttons, behaviours, firmware: `docs/patterns/`.

## Marks from the viewer

The user clicks spots on the model (pins, boxed areas, or two-click measurements), types a note on each and
presses "Send to Claude". That writes
`out/feedback/marks-*.json` and a picture. A hook lists unhandled marks at the top of each user message. Handle
them with the `marks` skill, then archive with `python -m studio.pending_marks --done all`. `model_mm` in a
mark is an OpenSCAD model coordinate (parts are exported at rest and only posed by the viewer), so you can go
straight from the pin to the geometry in the part's module.

## Model conventions

- Units mm. Front faces -Y, top is +Z, +X is the model's right. Say which face you mean in these terms.
- Every dimension is a named variable in `spec.scad`. No bare numbers in part modules.
- Screws, threaded inserts, nuts and magnets: holes come from `fasteners.scad`, never hand-typed diameters;
  each group of fasteners gets an `access` entry and a hardware line (`fasteners` skill).
- One module per part, named like the part. `part = "assembly";` at the top of `parts.scad`, an `if / else if`
  dispatch at the bottom ending in `else assert(false, str("unknown part: ", part));`. Tools select a part
  with `-D part="name"`. The `assembly` branch draws everything, coloured and posed by the joint variables.
- Every part is modelled where it sits in the assembly, at rest (joints at their rest values). The viewer and
  the checks pose it from the manifest's joints; never export a part pre-rotated.
- Joint ids are also OpenSCAD variables (`lid_open = 0;`) so the assembly preview and `studio.render --set`
  can pose the model.
- Pivots and other numbers the manifest needs are written there as `"$name"` and printed by the model:
  add `["name", value]` to `studio_values` in `parts.scad`. Never copy a number from SCAD into the manifest.
- Part names, joint ids, actuator ids: `lower_snake_case`.
- A part in the manifest needs a module and a dispatch row, and the other way round. `add-part` skill.
- Moving parts need real clearance (0.3-0.5 mm) in the CAD; `studio.check` fails on overlap, as it should.

## OpenSCAD gotchas

- OpenSCAD exits 0 on a parse error and leaves the old output in place. All tools call it through
  `studio/scadrun.py`, which deletes the output first and fails on errors, unknown `-D` variables and missing
  includes. Any new tool must use it too.
- Top-level assignments are evaluated in file order: a variable used before its definition is silently
  `undef`. If a `"$name"` value comes back undef, that is why.
- `function` and `module` definitions can't go inside `if { }` blocks.
- `-D` reaches top-level variables of the main file and of `include`d files, not `use`d ones. The last
  assignment wins, so to silence an included file's own preview set its selector after the `include`.
- Use `include` for dimensions, `use` for modules from files that draw something at top level.
- A font that isn't found does not fail: OpenSCAD quietly draws another. `python -m studio.art check --text`
  catches it. In SVG import every closed shape is filled, and `<text>` is dropped (`artwork` skill).
- Check your work on Windows shells: write multi-line edits with the edit tools, not shell heredocs.

## Rules

- Don't add features nobody asked for to a part. Propose them.
- `studio.check` must pass before you call a CAD change done. It does not prove wall thickness, holes that
  stop short, access to fasteners not declared under `access`, or that a captive part can be put in: look at a cut view or a render for those.
- When a tool fails, report the failure with its output. A check that didn't run is not a check that passed.
- Judge a background command by its own exit code and output, not by the shell's.
- Never commit secrets. `.env` and `studio.local.json` are git-ignored; keep them that way.
- This repository may be private even though the template is public: don't push it anywhere, or make it
  public, unless asked.
