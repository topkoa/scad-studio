---
name: design-review
description: Review the whole design critically before a long print or a release - run every check that applies, then go looking for what the checks cannot see (strength, printability, assembly order, access, wires, fits, documents out of step with the model) and report findings by severity. Use when the user asks whether the model is ready to print, asks for a review or a second look, before the first full print, and before making a release.
---

# Design review

The aim is to find what is wrong, not to confirm that it is fine. Assume there is at least one real problem
and look until you have either found it or can say exactly what you examined. Report what you did not check.

## 1. Run everything that applies

| Run | When |
|---|---|
| `python -m studio.doctor` | always |
| `python -m studio.check` | always: collisions, printability, tool access, insertion paths |
| `python -m studio.limits --beyond 20` | the model has joints |
| `python -m studio.print_prep` | always: orientation, overhang, filament plan |
| `python -m studio.circuits` | the manifest has `nets` |
| `python -m studio.wiring` | the manifest has `cables` |
| `python -m studio.sim.run --seconds 5` | the manifest has `control` |
| `python -m studio.mesh skin <part> --mesh <name>` | a part is carved from an imported mesh |
| `python -m studio.printed` | anything is already printed |

A tool that fails to run is a finding, not a pass.

## 2. Look, part by part

Render each part (`python -m studio.render --part <name> --views iso,front,top,bottom`) and the assembly at
rest and at each joint's ends. Use the viewer's cut plane, or a cut in a scratch render, for anything hollow.
For each part ask:

- **Printing**: which face is on the bed, and is it flat and big enough? Overhangs past 45 degrees, bridges
  longer than about 30 mm, features under 0.8 mm (two nozzle widths), tall thin parts that will wobble.
  Would turning it over or splitting it remove supports?
- **Strength**: where does the load go? Layers that peel apart under that load (a hook, a clip, a post
  printed lying the wrong way), sharp inside corners at the root of anything that bends, walls under 1.2 mm where they carry load (`python -m studio.walls --min 1.2` lists them; the 0.8 mm in `check` is only what can be printed)
  carrying anything, a screw boss with too little plastic round it (`fasteners` skill rules).
- **Fits**: every pair of mating faces has a named clearance, and moving parts have 0.3 to 0.5 mm. Has a fit
  test been printed for this printer and filament (`fit-test` skill)? If not, that is a finding.
- **Holes that stop short**, and holes cut from the wrong face: look from both sides.

## 3. Can it be put together, in the order written?

Walk the `steps` one at a time (`python -m studio.guide` and read the pictures):

- Does each part have a way in when its turn comes? Every captive or slid-in part should have an `insertion`
  entry, every fastener an `access` entry, each with its `"step"`. Missing entries are findings: add them and
  run the check, don't reason about it.
- Can fingers hold what has to be held (a nut, a small board) while the screw goes in?
- Is anything needed later trapped earlier (a wire under a board, an insert behind a wall)?
- Can it be taken apart again for the things that wear or fail: batteries, servos, fuses?

## 4. Things that are not printed

- Bought parts: are their modelled sizes the real ones (ask which were measured)? Connector and insert sizes
  from the libraries are typical values.
- Wires: a route for every one, slack across joints, strain relief, room for the plugs (`wiring` skill).
- Heat: anything that gets warm near PLA; a closed box with electronics and no vents.
- Low voltage only. Anything near mains is out of scope: say so.

## 5. Documents in step with the model

- `docs/SPEC.md` still describes what is being built; requirements in it are met or knowingly dropped.
- Every part in the manifest has a label; every bought part an `item`; `hardware` matches the fasteners in
  the model (prefer `"hardware": "$hardware"` so it cannot drift).
- Numbers quoted in `docs/` and step text match `spec.scad` (search for them). Stale numbers are findings.
- `docs/STATUS.md` has the recent changes.

## 6. Report

Findings first, most serious first, each with: what, where (part, face, coordinates or a picture), why it
matters, and the fix you propose.

- **Will fail**: collisions, cannot be assembled, cannot be printed, breaks in use.
- **Likely trouble**: thin or weak features, untested fits, awkward assembly, tight margins.
- **Worth improving**: supports that could be avoided, parts that could merge or split, tidiness.

Then: what you ran and what passed, and plainly what was not examined. Don't fix things in the middle of a
review unless they are trivial and you say so; propose, then let the user choose. If you found nothing in a
category, say what you looked at rather than "looks good".
