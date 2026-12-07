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
5. `python -m studio.changes --note "what and why"`: it lists the material added to and removed from each
   part, and where. Read it: a part that is listed and should not be is a mistake to fix. The viewer shows the
   same list, green and red on the model. After a further fix to the same request, `--again`.
6. Make sure the viewer is running (`view` skill) and tell the user what changed and what to look at.
7. Add a dated line to `docs/STATUS.md`.

## Layout

- `model/` — the design. `studio.json` (manifest: parts, colours, joints, explode, actuators), `spec.scad`
  (shared dimensions), `parts.scad` (one module per part + the `part` dispatch), `art.scad` (text and SVG
  on faces) and `art/` (SVG and font files), `fasteners.scad` (holes for screws, heat-set inserts, nuts,
  magnets), `electrics.scad` (conductive traces, touch pads, terminals, pin headers), `mounts.scad` (board
  standoffs, rails, latches, tie anchors), `threads.scad` (printed screw threads: rod and matching cutter), `gears.scad` (spur gears, rack, worm and wheel), `drive.scad` (shafts, wheels with a tyre, universal joints, rod ends, tracks), `flexures.scad` (living hinge, flat spring, how far plastic may bend), `seals.scad` (O-ring grooves, a printed flexible bead, gasket, cable grommet), `mesh/` (meshes from elsewhere, with `SOURCES.md`: where each came
  from and its licence), `printed.json` (what has been printed). Project-owned, except the libraries
  `art.scad`, `fasteners.scad`, `electrics.scad`, `mounts.scad`, `threads.scad`, `gears.scad`, `drive.scad`, `flexures.scad` and `seals.scad`, which the
  template updates.
- `control/` — control software, only for models driven by code (`logic` skill). Project-owned.
- `studio/`, `viewer/`, `.claude/`, `docs/patterns/` — the tooling. Template-owned: fix bugs here if you must,
  but don't put project-specific things in them.
- `tests/` — tests of the tooling (template-owned). A change to `studio/` is not done until `python -m pytest`
  passes; a new check gets a test that makes it fail.
- `examples/` — small complete models: one per tier (static, moving, software-driven) and one per library
  (fasteners, mounts and cables, printed circuits, printed threads, gears, wheels and shafts, flexures, seals, a fit-test gauge). Read them before inventing a structure.
- `out/`, `renders/` — generated, git-ignored.

## Tools (run from the project folder; all take `--project DIR`)

| Command | Does |
|---|---|
| `python -m studio.doctor` | Is OpenSCAD found, are the packages there, is the manifest valid |
| `python -m studio.server` | Viewer at http://127.0.0.1:8770/ . Watches `model/` and `control/`, re-exports and reloads by itself. Run it in the background and leave it running |
| `python -m studio.export [--force]` | One STL per part + resolved manifest into `out/view/` (the server does this itself) |
| `python -m studio.render [--part P] [--set joint=value] [--views iso,front,...]` | PNGs in `renders/` for you to look at |
| `python -m studio.check` | Collisions through each joint's travel (where, with a picture in `out/check/`) + closed / one body / fits the bed / no wall too thin to print + a tool reaches every spot in the manifest's `access` list + every `insertion` path is clear. The viewer pins each problem where it is |
| `python -m studio.walls [part ...] [--min MM]` | Where a printed part is thinner than `min_wall` (default 0.8 mm), with a picture in `out/walls/`. Part of `check`; on its own for other limits |
| `python -m studio.limits [--beyond N]` | How far each joint really travels before parts touch; the matching actuator range |
| `python -m studio.space [--box X Y Z] [--near X Y Z] [--turn z]` | Free room inside the model through all its motion; where a box of that size fits (upright, or turned about an axis), with the OpenSCAD line |
| `python -m studio.mesh info F` / `prep F --source --license` / `skin PART --mesh NAME` | A mesh from elsewhere: look at it; repair, scale and record it in `model/mesh/`; after carving, find breakthroughs and thin walls |
| `python -m studio.wiring` | Cables: cut lengths, routes that run through parts, slack across joints; wiring table in `out/wiring/` |
| `python -m studio.print_prep [part ...]` | Bed-ready STLs + `out/print/report.json` + filament plan `out/print/filaments.md` |
| `python -m studio.plates [--mix --slots N] [--boxes]` | Print files packed by their real outlines onto plates, one per print job: `out/print/plates/` with a plan and a drawing; each plate as STLs per filament and as one 3MF with the filaments as materials |
| `python -m studio.circuits [--measured NET=OHMS ...]` | Printed conductors: resistance of each net, opens, shorts, current in each load; resistivity from coupon readings |
| `python -m studio.ids` | Suggest a hidden spot on each part for a small engraved ID (`art_id` in `art.scad`) |
| `python -m studio.sheet [--outlines] [--builds N]` | Parts sheet in `out/sheet/`: what to print, what to buy, filament weights, assembly steps; shopping list `buy.md`; outlines at real size |
| `python -m studio.guide` | Assembly guide with a picture per step: `out/guide/` |
| `python -m studio.printed [mark PART ... | unmark PART]` | What is printed, and which parts changed since and need printing again (`model/printed.json`) |
| `python -m studio.showcase [--joint ID] [--turn] [--explode]` | Animation frames and a GIF in `out/showcase/` |
| `python -m studio.addon kit` / `check FILE.stl` | A kit for people designing add-ons; check a mesh they send back |
| `python -m studio.release [--tag T]` | One zip of print files, sheet, guide and wiring in `out/release/`. `--publish` makes a GitHub release: only when the user asks |
| `python -m studio.art check art/x.svg --width 30` / `check --text "..." --font "..."` / `fonts [word]` | Check an SVG or text at its final size (dropped elements, too-thin features, missing font) with a picture; list fonts |
| `python -m studio.sim.run --seconds 5 [--press ID] [--mode M]` | Run the control code without the viewer and print its state |
| `python -m studio.sim.calibrate ACTUATOR [--hw]` / `studio.sim.service` | On the device: jog one actuator to find its real limits / write a start-at-boot service file |
| `python -m studio.pending_marks [--done all]` | Marks from the viewer not yet handled, and replies the user answered / archive the marks |
| `python -m studio.changes [--note T] [--again] [--reset]` | What changed since the last run: material added and removed per part, with where; the viewer draws it in green and red, with the model as it was one click away |
| `python -m studio.dimensions [set NAME VALUE] [--changed]` | The model's named numbers (plain numbers in `spec.scad`): list, set one. The viewer shows them as sliders, which write the file the same way |
| `python -m studio.reply PIN "text" [--status done / question / no]` / `--at PART X Y Z "text"` / `--list` | Answer a mark on the model itself: a pin with your reply, which the user accepts or answers back in the viewer |
| `python -m studio.update [--apply]` | Show / apply newer tooling from the template. Never touches the model |
| `python -m pytest` | The tooling's own tests (`tests/`): every shipped model through every tool, and each check made to fail on purpose. Run after changing anything in `studio/`. With pytest-xdist, `-n auto --dist loadgroup`: a few minutes instead of ten ("Unable to allocate" in failures means too many at once for the memory: `-n 8`) |

Skills in `.claude/skills/`: `setup`, `new-model`, `view`, `marks`, `add-part`, `motion`, `limits`, `logic`,
`bring-up`, `explode`, `assembly-guide`, `check`, `design-review`, `fit-test`, `print`, `print-progress`, `plates`,
`filaments`, `artwork`, `fasteners`, `seals`, `gears`, `drivetrain`, `mounts`, `fit-inside`, `wiring`, `circuits`, `import-mesh`, `part-ids`,
`parts-sheet`, `showcase`, `addon-kit`, `release`, `update-template`. Manifest reference: `docs/MANIFEST.md`.
Recipes for hinges, living hinges, springs and snap hooks, gears, wheels and universal joints, rod ends (heim joints), linkages, fasteners, seals (O-rings, gaskets, printed TPU beads), printed threads, electronics bays, imported meshes, printed circuits, multi-filament
and flexible parts, servos, lights, buttons, behaviours, first power-up, firmware: `docs/patterns/`.

## Marks from the viewer

The user clicks spots on the model (pins, boxed areas, or two-click measurements), types a note on each and
presses "Send to Claude". That writes
`out/feedback/marks-*.json` and a picture. A hook lists unhandled marks at the top of each user message. Handle
them with the `marks` skill: answer each on the model with `python -m studio.reply`, then archive with
`python -m studio.pending_marks --done all`. The user accepts a reply in the viewer or answers it back; the
same hook lists the ones they answered. `model_mm` in a
mark is an OpenSCAD model coordinate (parts are exported at rest and only posed by the viewer), so you can go
straight from the pin to the geometry in the part's module. A pin also carries `feature`: what the viewer
recognised under it from the mesh (a flat face, a hole, a cylinder, a rounded edge, a sharp edge) with its
sizes. That is what the user saw light up, so it is what they mean. A measurement may carry `target`: the size the
user typed beside it ("face to face 28, should be 25"). The viewer can show inches; everything you are sent is
still mm. A target typed in inches says so (`typed`: "1 in", with `want_mm` 25.4): answer that user in inches as
well as mm.

The user can also change the model without you: the viewer shows the plain numbers of `spec.scad` as sliders
and writes the file when one is moved. The hook says so once ("wall 2 -> 3"). Those values are theirs: build
on them, never put them back unasked, and run the check, which nobody has run on them yet. A dimension worth
trying by hand can be given its range in the file: `wall = 2;  // [1:0.2:4] wall thickness`.

## Model conventions

- Units mm. Front faces -Y, top is +Z, +X is the model's right. Say which face you mean in these terms.
- Every dimension is a named variable in `spec.scad`. No bare numbers in part modules.
- Screws, threaded inserts, nuts and magnets: holes come from `fasteners.scad`, never hand-typed diameters;
  each group of fasteners gets an `access` entry and a hardware line (`fasteners` skill). Printed threads
  (M8 and up: caps, necks, knobs) come from `threads.scad`, rod and cutter at the same height.
- A joint that has to keep water or dust out: `seals` skill. Grooves, beads and grommets come from `seals.scad`,
  the squeeze goes through `seal_check`, screws stay outside the seal line. Say what the check cannot see:
  whether the printed walls themselves are tight.
- Gears come from `gears.scad` (`gears` skill): spacing, phase and ratios from its helpers, and the driving
  joint gets `"check_steps"` so the collision check tries the teeth through the whole travel. Wheels, tyres,
  shafts and their holes, universal joints, rod ends (heim joints) and tracks come from `drive.scad` (`drivetrain` skill).
- One module per part, named like the part. `part = "assembly";` at the top of `parts.scad`, an `if / else if`
  dispatch at the bottom ending in `else assert(false, str("unknown part: ", part));`. Tools select a part
  with `-D part="name"`. The `assembly` branch draws everything, coloured and posed by the joint variables.
- Every part is modelled where it sits in the assembly, at rest (joints at their rest values). The viewer and
  the checks pose it from the manifest's joints; never export a part pre-rotated.
- A part's `"joint"` may be a list (a ball joint is two turns about one point): `docs/patterns/rod-ends.md`.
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
- `studio.check` must pass before you call a CAD change done. It does not prove that a wall is strong enough (only thick enough to print), holes that
  stop short, access to fasteners not declared under `access`, or that a part can be put in unless its way in
  is declared under `insertion`: declare those, and look at a cut view or a render for the rest.
- A part that slides, drops or is pushed in past other parts gets an `insertion` entry; a cable gets a
  `cables` entry. Reasoning that "it should fit" is not a check.
- A mesh from elsewhere comes in through `studio.mesh prep` with its source and licence recorded. Never
  guess a licence, and say when it limits sharing.
- Typical values in the libraries (insert, connector and board sizes) are starting points: say so, and ask
  for the real part's measurements before a long print.
- When a tool fails, report the failure with its output. A check that didn't run is not a check that passed.
- Judge a background command by its own exit code and output, not by the shell's.
- A model folder that came from someone else is code that runs (its hook and allowed commands in
  `.claude/settings.json`, its `control/`, its own `studio/`). Asked to look at one, read before running:
  compare its tooling with the template from a trusted copy (`python -m studio.update --project THEIRS --from .`,
  which writes nothing), read `control/` and the `.scad` files' `include` and `import` lines, and say what differs.
- Never commit secrets. `.env` and `studio.local.json` are git-ignored; keep them that way.
- This repository may be private even though the template is public: don't push it anywhere, or make it
  public, unless asked. The same goes for `studio.release --publish`: only on the user's request for that
  version, after telling them which repository it goes to and whether it is public.
