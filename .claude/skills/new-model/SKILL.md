---
name: new-model
description: Start a new CAD model from an idea in a fresh copy of the scad-studio template - short interview, design brief, parts and joints, OpenSCAD files, manifest, first render, viewer open. Use when the user describes something they want to design and model/studio.json is still the hinged-box example, or when they ask to start over with a new model.
---

# New model

The user should be able to say what they want and see it in the viewer a few minutes later, without asking
for any scaffolding. Get to a first rough shape fast; refine in the loop after.

## 1. Check the machine

`python -m studio.doctor`. If it is not ready, do the `setup` skill first.

If `model/studio.json` is *not* the hinged-box example, a design already lives here: confirm with the user
before replacing it.

## 2. Ask only what you can't assume

Ask in one go, and only what the answer changes. Usually:

- What is it for, and what must it fit or hold? Get the real dimensions of anything it mates with.
- Does anything move? (lid, hinge, slide, wheel, arm) -> tier.
- Is it driven by electronics or code? (servo, motor, light, button, sensor) -> tier.
- How will it be made? 3D printer bed size if not 220 x 220 x 250; anything bought rather than printed;
  more than one filament (colours, flexible TPU parts)? -> `filaments` skill.

State the assumptions you made for everything else. Don't run a long interview.

Pick the tier:

| Tier | When | Read first |
|---|---|---|
| 0 static | nothing moves | `examples/bracket/`, `examples/enclosure/` (screwed-on lid) |
| 1 moving | joints moved by hand | `model/` as shipped (hinged box), `docs/patterns/hinge.md` |
| 2 driven | actuators, inputs, lights run by code | `examples/waver/`, then the `logic` skill |

## 3. Write the brief

Fill `docs/SPEC.md`: purpose, what it must fit (numbers), parts list (name, what it is, printed or bought),
joints and their travel, constraints, open questions. Keep it to a page. Show the parts list to the user in
your reply; carry on unless something is truly ambiguous.

## 4. Replace the example with the design

- `model/spec.scad`: every dimension as a named variable, with the mating objects' sizes first.
- `model/parts.scad`: one module per part, drawn where it sits in the assembly at rest; the `part` selector;
  `studio_values` for pivots; the dispatch with an `assembly` branch that colours and poses everything.
- `model/studio.json`: name, description, bed, parts (label, colour, group, parent, explode vector, joint),
  joints with ranges, an animation if it moves, assembly steps if it has more than a couple of parts.
  Reference: `docs/MANIFEST.md`.
- Follow the conventions in `CLAUDE.md` (front is -Y, top +Z, lower_snake_case names, real clearances).
- Keep `model/art.scad` (the text and SVG library) and `model/fasteners.scad` (screw, insert, nut and magnet
  holes: `fasteners` skill, whenever parts are screwed together) and `model/electrics.scad` (conductive
  filament: `circuits` skill). Delete the example's `model/art/star.svg` unless used.
  Names, labels or logos on the model: `artwork` skill.
- Tier 2: also do the `logic` skill.
- Move the template's `README.md` to `docs/SCAD-STUDIO.md` and write a short `README.md` for this model.
  Leave `examples/` in place as reference unless the user wants it gone.

Start simple: correct overall sizes, interfaces and motion first. Fillets, text and styling come later.

## 5. Prove it

1. `python -m studio.check` -> fix until `all checks pass`.
2. `python -m studio.changes --reset`: the new model is the starting point for "what changed" in the viewer,
   not the example it replaced.
3. `python -m studio.render` (add `--set joint=value` for an opened pose) and read the PNGs. Check that it
   looks like what was asked for: proportions, which way things face, nothing floating.
4. Tier 2: `python -m studio.sim.run --seconds 5` shows the code running.

## 6. Hand over

Start the viewer (`view` skill) and tell the user:

- the address, and what they are looking at;
- that they can orbit, pull it apart, cut through it, move the joints;
- that to ask for a change they can just say it, or press **Pin**, click the spot, type a note and press
  **Send to Claude**; the note reaches you with their next message.

Write the first entry in `docs/STATUS.md`: date, what exists, assumptions made, what's next.
