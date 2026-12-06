---
name: view
description: Open the live 3D viewer for the model (start the server, give the user the address), or look at the model yourself via renders or a browser. Use when the user wants to see the model, after a CAD change, or when you need to check what something looks like.
---

# View

## For the user: the live viewer

1. See if it is already running: `curl -s http://127.0.0.1:8770/api/manifest` (any JSON back = running).
2. If not, start `python -m studio.server` **in the background** and leave it running. Read its first lines:
   it prints `Viewer running: http://127.0.0.1:8770/`. If the port is taken by something else, add
   `--port 8771`. For an example: `--project examples/waver`. For a phone on the same network: `--lan`.
3. Give the user the address. In VS Code they can open it beside the chat with "Simple Browser: Show".

The server watches `model/` and `control/`. Saving a file re-exports and swaps the meshes in the open page;
camera, pose and pins stay. If the files don't export, the page shows the error in a red box and keeps the
last good model. So after an edit you don't run export or ask the user to refresh; you check the server's
output (or `/api/manifest`'s `export_error`) to see that the edit went through.

What the page offers: orbit / pan / zoom, view buttons, joint sliders and animations (or, for models with
control software, mode buttons, inputs and actuator bars), a pull-apart slider with assembly steps, a cut
plane, part show / hide / see-through, an "only" button on each group that shows that sub-assembly by itself
(again to bring everything back; `window.__view.only("group")`), "colour by net" for printed wiring (`window.__view.nets(true)`), a two-click measuring tool, and marks for Claude (pins, boxed areas
and measurements with notes: `marks` skill).

Three sections appear at the top of the panel when there is something in them:

- **What changed**, after `python -m studio.changes`: each changed part with the material added and removed,
  and three views: Now, Changes (the model faint, added in green, removed in red) and Before. Clicking a line
  turns the camera to that place. Run it after every change you report, with `--note`; `--again` after a
  further fix to the same request, so the user still sees the whole change; `--reset` after starting a new
  model. (`window.__view.changes.set("diff")`.)
- **Claude's replies**, after `python -m studio.reply`: your answers pinned on the model (`marks` skill).
- **Check**, after `python -m studio.check`: a pass, or each problem pinned in red where it is; a click shows the
  pose it happens in (`check` skill).

**Dimensions**, further down: the plain numbers of `model/spec.scad` (in a model without one, of the source
file) as sliders. Letting go of one writes the number into the file and the model rebuilds; the hook tells you
once what the user changed. Give a dimension a sensible range with a comment in OpenSCAD's customizer form,
`wall = 2;  // [1:0.2:4] wall thickness`; a dimension worked out from others is not listed.
`python -m studio.dimensions` lists them.

A pin the user drops lights up what it is on (a face, a hole, a round, an edge when the click is close to one)
and says so in the list; that goes to you with the mark (`marks` skill).

## For yourself: look before you report

- `python -m studio.render` -> `renders/assembly-{iso,front,right,top}.png`. Read them with the Read tool.
  - one part: `--part lid`; a pose: `--set lid_open=70`; other sides: `--views back,left,bottom,iso_back`;
    exact geometry rather than preview: `--full`.
- If a browser tool is available (Playwright MCP), you can drive the real viewer:
  wait for `window.__view.ready`, then `window.__view.setJoint("lid_open", 60)`,
  `window.__view.setExplode(1)`, `window.__view.setStep(2)`, `window.__view.setCamera("front")`, and take a
  screenshot. Useful for checking explode vectors, steps and simulated behaviour, which renders can't show.
  (In a scripted browser the page only draws a frame around a screenshot or an interaction: take one before
  reading values that are updated per frame.)
- Simulated state without a browser: `curl -s http://127.0.0.1:8770/api/state`.

Front of the model is -Y: "front" view looks at the -Y face.
