# scad-studio

Design 3D-printable things by talking to [Claude Code](https://claude.com/claude-code). You say what you
want; Claude writes [OpenSCAD](https://openscad.org); you look at the result in a live 3D viewer, click on
the spots you want changed, type a note, and Claude changes the model.

This repository is a template. It holds the skills, tools and viewer that make that loop work, plus a small
example model, so a new idea starts with a sentence instead of a scaffold.

![Pin a spot, type a note, send it to Claude](docs/img/viewer-marks.png)

## Quick start

You need [Claude Code](https://claude.com/claude-code), Python 3.10+, git, and OpenSCAD (the
**development snapshot** from [openscad.org/downloads](https://openscad.org/downloads.html): it is far faster
than the old stable release).

**1. Make your own copy** (private by default; your models stay yours):

```
gh repo create my-model --template topkoa/scad-studio --private --clone
cd my-model
```

No GitHub CLI? Press **Use this template** at the top of the GitHub page, then `git clone` your new repository.

**2. Open the folder in Claude Code and say what you want to make:**

> I want a wall mount for my router. It's 180 x 120 x 30 mm and the cables come out the back.

That is the whole setup. Claude checks your machine (and helps install anything missing), asks a few
questions, writes the model, checks it, and gives you a link to the viewer.

**3. Look, point, repeat.** In the viewer:

- drag to orbit, scroll to zoom; move the sliders to open lids and turn joints
- **Pull apart** shows an exploded view and assembly steps; **Cut through** slices the model open;
  **Measure** gives the distance between two spots you click
- to ask for a change: press **Pin**, click the spot, type what you want, press **Send to Claude**, then
  send any message in the chat (even just "go"). Claude gets the exact coordinates and a picture.
- or just say it in the chat: "make the walls 3 mm", "add a second screw hole"

The viewer updates by itself each time Claude changes the model.

**4. Print it:** ask "make the print files". You get STLs turned the best way up in `out/print/`.
Printing in several filaments? Say which part is which ("lid in blue, feet in TPU, my name inlaid in
white") and you also get a filament plan to follow in your slicer.

Want to try the viewer before designing anything?

```
python -m studio.doctor      # is this machine ready?
python -m studio.server      # then open http://127.0.0.1:8770/
```

That shows the example (a box with a hinged lid).

## What you get

| | |
|---|---|
| **Live 3D viewer** | Orbit, joint sliders, animations, exploded view with assembly steps, cut plane, show / hide / see-through per part. Reloads when the model changes; shows the error and keeps the last good model when it doesn't build |
| **Marks for Claude** | Pins and boxed areas with notes, saved with a picture. A hook hands them to Claude with your next message. Coordinates are OpenSCAD coordinates, so Claude goes straight to the geometry |
| **Seeing what changed** | After each change Claude lists what it did to the model, and the viewer draws it: added material in green, removed in red, the rest faint, and the model as it was before one click away. A part that is not on the list was not touched |
| **Replies on the model** | Claude answers each pin where you put it: done, not changed and why, or a question. Press OK, or type what is still wrong and it goes back to Claude with your next message |
| **Pins that know what they are on** | A pin lights up the thing it sits on and says what it is: a flat face and which way it looks, a hole or a peg with its diameter and depth, a rounded edge with its radius, or the edge itself when you click close to one. "Make this 4 mm" then needs no more words |
| **A size, and what it should be** | Measure between two faces, two holes, or a hole and a face: the viewer gives the size between them, wherever on them you clicked, and you type the size you want beside it. Claude gets "face to face 28, should be 25" |
| **Millimetres or inches** | The viewer shows sizes in either: measurements, what a pin is on, the problems a check found, the cut plane. A size you want can be typed in inches. The model, its files and what Claude is sent stay in mm (Claude is told "25.4 mm, typed as 1 in"), and the dimension sliders keep the file's own numbers with the size in inches beside each |
| **Sliders for the model's dimensions** | Every plain number among the model's named dimensions is a slider in the viewer. Let go and the model rebuilds: for trying a wall at 2.4 instead of 2 there is no need to ask. Claude is told what you changed |
| **Problems shown where they are** | What the check finds (parts that overlap, a wall too thin to print, a screw no tool reaches, a part that cannot be put in) is pinned on the model in red. Click one: the model goes to the pose it happens in and the camera turns to it |
| **Measuring** | Click two spots for the distance between them (snaps to corners). The number follows the joints, so you can read a gap with the lid open. Add "make this 90" and send it like a pin |
| **Motion** | Hinges, slides, screws, gears and linkages described in one manifest file; the viewer poses the parts |
| **Simulated control software** | For things run by code (servos, lights, buttons, sensors): your control code runs in the viewer against a virtual rig with real range and speed limits, and the same code later runs on the hardware |
| **Design checks** | Real collision tests through every joint's travel, each overlap located and drawn in red; closed-mesh, single-body and fits-the-bed checks; proof that a screwdriver (or soldering iron) can reach every fastener you declare, and that every part you say slides in really can |
| **Wall thickness** | Measures every printed part for walls too thin to print (the floor under a pocket, the web beside a hole) and shows where, dotted in red |
| **Travel limits** | Sweeps each joint to find where parts first touch, so ranges and servo limits come from the geometry |
| **Room inside** | Searches the free space left by every part through all its motion and says where a battery or board of a given size fits |
| **Mounts and wiring** | A library of board standoffs, rails, card guides, snap latches and tie anchors. Cable routes with cut lengths, a check that no route runs through plastic, the slack a cable across a hinge needs, and a wiring table |
| **Imported meshes** | Build on a downloaded STL or a scan: repaired, scaled, its source and licence on record, and a check that hollowing it did not break through the skin |
| **Fasteners** | A library of correct holes for screws, heat-set threaded inserts, nut traps and magnets (M2 to M6). The hardware to buy is counted from the model |
| **Flexures** | Living hinges: parts printed flat in one piece and folded on a thin strip; the viewer folds it, and the checks prove the gap is wide enough to close. Flat springs and snap hooks: the model works out how far the plastic may bend, stops the build when it is asked for more, and gives the joint its travel |
| **Gears** | Involute spur gears, a rack for a pinion, a worm and its wheel, with helpers for spacing, tooth phase and ratios. The collision check runs the teeth through their travel: a tooth on a tooth or a follower turning the wrong way fails before printing |
| **Wheels and shafts** | Wheels whose tyre is its own part in a flexible filament, fused to the rim or stretched on; shafts and the holes that grip them (round, D, double-D, hex); universal joints, whose parts follow the driving shaft by tables the model works out; rod ends (heim joints) printed in place, for links between things that do not move in one plane; tank tracks of hinged links round sprockets, one link printed many times |
| **Seals** | Keeping water and dust out of a lid: grooves for O-rings and O-ring cord, a bead of flexible filament printed into the lid with a ridge that presses into it, flat gaskets, a grommet for a cable. The squeeze comes from the geometry and the build stops when it is outside what seals. Splash-proof at best, and only after you test it |
| **Printed threads** | Screw caps, threaded necks, big bolts and nuts: a rod and its matching hole with the clearance you choose, and the collision check proves they mesh. A screw joint unscrews them in the viewer |
| **Print prep** | Bed-ready STLs with the best orientation picked, a report, and a list of parts that need particular print settings |
| **Print progress** | Remembers what you printed and tells you which parts a later design change means printing again |
| **Fit test** | A gauge and plug that find the clearances your printer and filament really need, before a long print |
| **Print plates** | Every piece, quantities included, packed by their real outlines (a small piece goes inside a ring or in the crook of an L) onto as few plates as it can: one folder per print job, grouped by filament, with a drawing. Each plate also as one 3MF file with the filaments named and coloured |
| **Filament per part** | Each part gets a colour and a material (PLA, PETG, flexible TPU, anything). Inlays, lettering and soft pads print fused into their part as one multi-filament object. Output is aligned STLs plus a filament plan, for any multi-filament printer and any slicer |
| **Text and SVG artwork** | Names, labels, logos and icons on any face: raised, engraved, or inlaid in a second filament. Any font; SVG files. A checker shows what will really be cut (dropped SVG text, outlines that fill in, strokes too thin to print, fonts that silently fell back) |
| **Printed circuits** | For conductive filament: traces, touch pads, LED seats, screw terminals and pin headers for standard plugs. A solver works out each conductor's resistance from its real shape, finds opens and shorts, and tells you what current an LED will get. The viewer colours each net. Test coupons turn multimeter readings into your filament's numbers |
| **Part IDs** | A small engraved letter on each part, placed where it can't be seen once assembled, so look-alike parts don't get mixed up |
| **Parts sheet** | A printable page: what to print (with pictures, quantities, filament), what to buy, filament weights, assembly steps. A shopping list by supplier with pack sizes and cost. Every part's outline at real size, to sort loose parts on |
| **Assembly guide** | A picture for every step: the new parts pulled out in colour over what is built so far |
| **Showcase** | A turntable, a joint moving, or the model coming apart, as a GIF |
| **Release bundle** | One zip with print files, plans, parts sheet, assembly guide and wiring table. Publishing it is a separate step that only happens when you ask |
| **Add-on kit** | Hand out a reference mesh, keep-out space and attachment points so others can design parts that fit, and check what they send back |
| **Design review** | A written routine for a hard second look before a long print: every check that applies, then what checks cannot see |
| **Template updates** | A model made from the template months ago can pull in the newer tools and skills with one command. Files you changed are never overwritten; your model is never touched |
| **Skills** | `new-model`, `view`, `marks`, `add-part`, `motion`, `limits`, `logic`, `bring-up`, `explode`, `assembly-guide`, `check`, `design-review`, `fit-test`, `print`, `print-progress`, `plates`, `filaments`, `artwork`, `fasteners`, `seals`, `gears`, `drivetrain`, `mounts`, `fit-inside`, `wiring`, `circuits`, `import-mesh`, `part-ids`, `parts-sheet`, `showcase`, `addon-kit`, `release`, `update-template`, `setup`: the workflow written down, so Claude does it the same way every time |
| **Pattern cards** | [docs/patterns/](docs/patterns/README.md): hinge, slider, gears, pan-tilt, servo linkage, fasteners, electronics bay, imported mesh, printed circuits, text and SVG, multi-material and flexible parts, behaviours, inputs, lights, limits, hardware driver, first power-up, firmware port |

![Exploded view](docs/img/viewer-explode.png)

What Claude changed, in green and red, and its replies pinned where you asked:

![The box drawn faint, a longer thumb tab in green, the old corners in red, a tick on each pin](docs/img/viewer-changes.png)

A problem from the check in red, and pins that say what they are on (the lid's top face, an edge of the base):

![The closed box with the overlap at the hinge in red, the lid's top tinted and one upright edge of the base drawn as a line](docs/img/viewer-check.png)

The model's dimensions as sliders (the wall was moved from 2 to 3), and a measurement between two faces with the size it should be:

![The open box, a measurement reading 28.00 mm with an arrow to 25, and a list of sliders with the wall slider marked as moved](docs/img/viewer-dimensions.png)

Measure between two clicks, with the numbers sent to Claude along with your note:

![Two measurements on the box in the viewer](docs/img/viewer-measure.png)

| | |
|---|---|
| ![Two hinge knuckles drawn in red where they overlap](docs/img/check-overlap.png) | ![A circuit board pulled out above the box it goes into](docs/img/guide-step.png) |
| The collision check draws where two parts overlap | One step of an assembly guide |
| ![Three printed conductors, each in its own colour, inside a see-through body](docs/img/viewer-nets.png) | ![Two print plates with the pieces laid out](docs/img/plates.svg) |
| Printed wiring coloured by net | Pieces packed onto print plates |
| ![A screw cap turning off a pot](docs/img/jar.gif) | ![Two trays folding shut on a thin strip](docs/img/clamshell.gif) |
| Printed threads, unscrewed by a screw joint | A living hinge folding |
| ![A button pressed into its frame against a zigzag spring](docs/img/pushbutton.gif) | ![Two plates: small pieces inside a ring and in the crook of an L](docs/img/plates-nested.svg) |
| A button on a printed spring: its travel is what the plastic can take | Packing by outline (a test model, not one of the examples) |
| ![A pinion turning a gear and sliding a rack, beside a worm and its wheel](docs/img/gears.gif) | ![Two shafts out of line, joined by yokes and a cross, turning together](docs/img/ujoint.gif) |
| Gears: the collision check runs the teeth through their travel | A universal joint: the cross and second yoke follow by table |
| ![A wheel with a black treaded tyre on a yellow rim, turning](docs/img/wheel.gif) | ![A track of hinged links running round two sprockets](docs/img/track.gif) |
| A rim with a TPU tyre, its own part and filament | A tank track: one link, printed 26 times |
| ![A lever on a plate working an upright bell crank through a rod with a ball joint at each end](docs/img/tierod.gif) | |
| Rod ends: the ball leans in the rod's eye as the crank swings | |

## Three kinds of model

Not everything moves. The template handles each case without the others getting in the way.

| | Example | What it adds |
|---|---|---|
| **Static** | [examples/bracket](examples/bracket), [examples/enclosure](examples/enclosure) (a lid screwed into heat-set inserts), [examples/sealedbox](examples/sealedbox) (a lid screwed down onto a printed TPU seal, a cable grommet), [examples/controlbox](examples/controlbox) (boards on standoffs and in card guides, cable routes), [examples/fit-test](examples/fit-test) (a clearance gauge), [examples/jar](examples/jar) (a pot and screw cap: printed threads), [examples/lightpad](examples/lightpad) and [examples/coupons](examples/coupons) (conductive filament) | parts only |
| **Moving** | [model/](model) (the hinged box), [examples/clamshell](examples/clamshell) (two trays on a living hinge, printed flat, folded shut), [examples/pushbutton](examples/pushbutton) (a button on a printed spring, in one piece), [examples/gears](examples/gears) (pinion, gear and rack; worm and wheel), [examples/wheel](examples/wheel) (a rim with a TPU tyre on a D axle), [examples/tierod](examples/tierod) (a rod with a ball joint at each end, between a lever and a bell crank), [examples/ujoint](examples/ujoint) (a universal joint), [examples/track](examples/track) (a tank track) | joints, sliders, animations |
| **Software-driven** | [examples/waver](examples/waver) | `control/` code, actuators, inputs, lights, a simulator |

```
python -m studio.server --project examples/waver --port 8771
```

![Control software running in the viewer](docs/img/viewer-sim.png)

The waver's code ([examples/waver/control](examples/waver/control)) sways an arm, waves when a button is
pressed and changes its light. The viewer draws what the servo can really do: ask for a faster wave than
the servo's speed and you see it fall behind, as it would on the bench. On the device the same code runs
with `python -m studio.sim.run --hw`.

## How it fits together

```
model/studio.json      the manifest: parts, colours, joints, explode vectors, actuators, inputs
model/spec.scad        every dimension, named
model/parts.scad       one module per part, selected with -D part="name"
model/art.scad, art/   text and SVG artwork on faces; SVG and font files
model/fasteners.scad   holes for screws, heat-set inserts, nuts and magnets
model/electrics.scad   conductive traces, touch pads, terminals, pin headers
model/mounts.scad      board standoffs, rails, card guides, snap latches, tie anchors
model/threads.scad     printed screw threads: a threaded rod or neck and the matching hole
model/gears.scad       spur gears, rack and pinion, worm and wheel
model/drive.scad       shafts, wheels with a separate tyre, universal joints, rod ends, tracks
model/flexures.scad    living hinge, flat spring, and the sums for how far a printed arm may bend
model/seals.scad       O-ring grooves, a flexible bead printed into a lid, gaskets, a cable grommet
model/mesh/            meshes from elsewhere, with where each came from and its licence
control/               control software (only for software-driven models)
docs/SPEC.md           the design brief        docs/STATUS.md   the design log
studio/                the tools (Python, standard library; checks and print prep use trimesh + manifold3d)
viewer/                the viewer page (three.js from a CDN, no build step)
.claude/               skills, permissions, and the hook that delivers marks
CLAUDE.md              the working agreement Claude follows
out/  renders/         generated, git-ignored
```

Each part is exported at rest as its own STL, in model coordinates. The viewer poses the parts from the
manifest's joints, which is why a spot you click is always a coordinate Claude can find in the OpenSCAD
source, whatever pose or exploded state you were looking at.

Tools, if you want to run them yourself (all take `--project DIR`):

| Command | Does |
|---|---|
| `python -m studio.doctor` | checks OpenSCAD, Python packages and the manifest |
| `python -m studio.server` | the viewer, with live reload (`--lan` to open it on a phone) |
| `python -m studio.render --set lid_open=70` | PNG views in `renders/` |
| `python -m studio.check` | collisions, printability, tool access, insertion paths |
| `python -m studio.changes` | what changed since the last run, per part, shown in the viewer |
| `python -m studio.dimensions` | the model's named numbers: list them, set one (the viewer's sliders do the same) |
| `python -m studio.limits --beyond 20` | how far each joint can really go |
| `python -m studio.space --box 36 20 8` | where a thing of that size fits inside |
| `python -m studio.wiring` | cable lengths and routes, wiring table in `out/wiring/` |
| `python -m studio.mesh info file.stl` | look at a mesh before importing it (`prep`, `skin`) |
| `python -m studio.print_prep` | print files in `out/print/` |
| `python -m studio.plates` | the print files packed onto plates in `out/print/plates/` |
| `python -m studio.sheet` | parts sheet and shopping list in `out/sheet/` (`--outlines` for real-size outlines) |
| `python -m studio.guide` | assembly guide with pictures in `out/guide/` |
| `python -m studio.printed` | what is printed, what changed since |
| `python -m studio.showcase --joint lid_open --turn` | an animation in `out/showcase/` |
| `python -m studio.release` | everything in one zip in `out/release/` (never published unless you add `--publish`) |
| `python -m studio.addon kit` | a kit for add-on makers; `check file.stl` for what comes back |
| `python -m studio.sim.run --seconds 5` | run control code without the viewer |
| `python -m studio.update` | show what is newer in the template (`--apply` to take it) |

`pip install -r requirements.txt` is needed for everything that measures geometry (`check`, `limits`, `space`,
`changes`, `mesh`, `wiring`, `print_prep`, `plates`, `sheet`, `guide`, `printed`, `ids`, `circuits`, `addon`, `showcase`).
A GIF from `showcase` also needs Pillow (`pip install pillow`); without it you get the frames.

Reference: [docs/MANIFEST.md](docs/MANIFEST.md).

## Keeping a model up to date with the template

Your model repository is a copy, so it does not follow this template by itself. To take newer tools and
skills, ask Claude to "update the template", or:

```
python -m studio.update            # shows what would change
python -m studio.update --apply
```

Only the tooling is replaced (`studio/`, `viewer/`, skills, pattern cards, `CLAUDE.md`). A file you edited
is left alone and listed for merging by hand. `model/`, `control/` and your docs are never touched.

## Sharing models

A model folder is code, not only drawings. Opening one in Claude Code and running its tools runs what its
sender put there:

- `.claude/settings.json` has a hook that runs on every message, and a list of commands Claude may run
  without asking;
- `control/` is loaded by the viewer server as soon as the model has control software;
- `studio/` is the sender's copy of the tools, so every `python -m studio...` command is theirs.

So open model folders only from people you trust: Claude Code's question whether you trust the folder is the
moment to decide. To look first, compare the folder with the template from your own copy of the template,
which runs your tools and not theirs:

```
python -m studio.update --project path/to/their-model --from .
```

It writes nothing, and lists every tooling file that differs under "needs a look". Read those, `control/`,
and anything else that is not the model, or ask Claude to, before running anything in the folder. To hand
someone only what they need to print and build, send a release (`python -m studio.release`) instead: print
files and documents, no code.

The tools themselves refuse a manifest whose `"source"` points outside the project folder. An OpenSCAD file
can still `include` or `import` any file it names: reading the `.scad` files is part of looking first.

## Notes

- The viewer listens on your own computer only (127.0.0.1) unless you pass `--lan`. It loads three.js from
  the jsDelivr CDN, so the first load needs an internet connection.
- Built and tested on Windows with OpenSCAD 2026.10 and Python 3.13. The tools are plain cross-platform
  Python and look for OpenSCAD in the usual places on macOS and Linux, but those have had less use: if
  something is off, `python -m studio.doctor` is the place to start, and issues are welcome.
- If your system's Python command is `python3`, change `python` in `.claude/settings.json` (the marks hook).

## Tests

```
pip install -r requirements.txt pytest pytest-xdist
python -m pytest -n auto --dist loadgroup
```

Runs every shipped model through every tool, and breaks models on purpose to prove each check can fail
(an overlap, a wall too thin to print, a blocked insertion path, a cable through a wall, a screw no tool can reach, a misspelt variable).
A few minutes run like that, several at once (plain `python -m pytest` works too: about ten). Each
run of the checks can take a few hundred MB: if tests fail with "Unable to allocate", there are more processor
cores than memory for them, and `-n 8` in place of `-n auto` is the fix. The tests of the
viewer's JavaScript need `node` and skip themselves without it. The same tests run on Linux, Windows and macOS for every change to the template. In a
model made from the template they still work: the ones about the template's own example skip themselves.

## Roadmap

Ideas, not promises. Issues and pull requests welcome.

Saying what you want, and seeing what you got:

- **A timeline.** A snapshot of the model at every change, to scrub back through and restore from.
- **More from a picked feature.** A pin already says what it is on. Still to come: the wall thickness there,
  two faces picked giving the distance between them, and the feature lighting up under the pointer before the click.
- **Drag to say how far.** Pull a face or a feature: Claude gets a direction and a distance.
- **Sketch over the view.** Draw freehand on the picture; it is sent with the camera, so the lines can be laid
  back onto the model.
- **Spoken notes** on a pin, typed out by the browser.
- **Which dimensions drive this?** Click a feature to see the sliders that move it; and rebuild only the parts
  a slider touches, so that it answers faster.
- **Variants.** Two or three ways to do it, drawn as see-through overlays, to pick from with a click.
- **A mark that becomes a rule.** "In this pose these two clear by 2 mm", kept in the manifest and checked
  from then on.
- **Marks from the real thing.** A photo of the print or a caliper reading pinned to a spot ("this hole came
  out 2.8, wanted 3.0"), fed into the fit dimensions.

Elsewhere: turning pieces by any angle when packing plates, drawing a flexure bent instead of stiff.

## License

MIT. See [LICENSE](LICENSE).
