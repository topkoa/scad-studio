---
name: assembly-guide
description: Make step-by-step assembly instructions with a picture for every step - the new parts pulled out in colour over what is already built, then in place - as a printable page and a Markdown file. Use when the user asks for assembly or build instructions, a build guide, a manual, or pictures of how the parts go together.
---

# Assembly guide

```
python -m studio.guide                       # out/guide/assembly.html, ASSEMBLY.md, img/
python -m studio.guide --view iso_back --size 1200x800
```

It draws from the manifest's `steps`, so write those first (`explode` skill for the order and the pull-apart
directions):

```json
"steps": [
  {"title": "Screw the controller down", "text": "Set the board on its four standoffs and drive the four screws.",
   "parts": ["controller"], "hardware": ["4 x M2 x 6 self-tapping screw"], "tools": ["PH0 screwdriver"]},
  {"title": "Wire it", "text": "Run the signal lead over the tie anchor and tie it down.", "parts": []}
]
```

For each step: one picture with the step's parts in colour, moved out along their `explode` vector, over
everything built so far in grey; one with them in place. Later steps' parts are left out. A step with no
parts gets text only. Parts in no step are shown from the start, and it says so.

## Writing good steps

- One action per step. Order as a person would really build it: inserts before the part that covers them,
  wires before the lid.
- `text` says what to do and how to know it is right ("until its head stops", "flush with the top").
- `hardware` and `tools` per step, in words: they are printed under the step's title.
- A step is only true if it can be done. For each step that puts a part in or drives a fastener, there
  should be an `insertion` or `access` entry with `"step": n` (`check` and `fasteners` skills), and
  `python -m studio.check` should pass. Parts fitted in later steps are then left out of those checks.
- Part IDs (`part-ids` skill) appear next to part names: use them when parts look alike.

## After running it

Look at the pictures yourself before handing them over: a part pulled the wrong way, or hidden behind what is
already built, needs a different `explode` vector or `--view`. Pictures are of the model at rest.

To hand everything over in one file: `release` skill. For a parts and shopping list: `parts-sheet` skill.
