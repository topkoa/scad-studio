---
name: explode
description: Set up or fix the pull-apart (exploded) view and step-by-step assembly sequence in the viewer. Use when the user wants an exploded view, assembly instructions, or says parts come apart the wrong way or in the wrong order.
---

# Pull-apart view and assembly steps

## Explode vectors

Each part's `"explode": [dx, dy, dz]` in `model/studio.json` is how far (mm) it moves at 100% on the
viewer's "Pull apart" slider (the slider goes to 150%).

- Point it along the way the part really goes on or comes off: a lid lifts +Z, a pin pulls out along its
  axis, a front cover comes off toward -Y. Then the exploded view doubles as an assembly drawing.
- The part everything else is built on stays at `[0, 0, 0]`.
- Size it so the part clears its neighbours with a visible gap: usually the part's own size along that
  direction, plus 10-30 mm.
- The vector is in the part's own frame at rest, and a child does not inherit its parent's vector: a part
  that should travel with its parent and then a bit further needs the sum.
- Stacked parts along one direction: increasing distances (20, 45, 70) so the order reads.

## Assembly steps

```json
"steps": [
  {"title": "Lid onto the base", "text": "Set the lid on so its knuckle sits between the base's.", "parts": ["base", "lid"]},
  {"title": "Push the pin through", "text": "From the right, until the head stops.", "parts": ["pin"]}
]
```

In the viewer, at step N: parts from earlier steps are shown assembled, this step's parts are highlighted
and pulled apart (the slider flies them in), later parts are hidden. Parts in no step are always shown.

- Order the steps the way it can physically be built. Think about what blocks what: a captive part goes in
  before the thing that traps it.
- One action per step. `text` is one or two plain sentences: which way round, from which side, how far,
  what fastener. Say "front", "right", "top" in model terms (front = -Y).
- Mention hardware in the text ("two M3 x 8 screws").

## Check it

A browser tool (Playwright MCP) shows what the user will see: `window.__view.setExplode(1)`,
`window.__view.setStep(n)`, screenshot. Without one, reason from the vectors and ask the user to look.
`python -m studio.check` does not check the exploded view. Whether a step is physically possible it checks
only where you declare it: an `insertion` entry for a part that slides or drops in, an `access` entry for a
fastener, each with `"step": n` so parts of later steps are left out (`check` and `fasteners` skills).

Steps may also carry `"hardware": ["4 x M3 x 8 screw"]` and `"tools": ["2 mm hex key"]`. For a printable
guide with a picture per step: `python -m studio.guide` (`assembly-guide` skill).
