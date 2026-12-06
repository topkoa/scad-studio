# Patterns

Short recipes for things that come up again and again. Each says when to use it, what goes in the manifest,
what goes in OpenSCAD, what goes in control code, and what usually goes wrong.

Motion (no code needed):

- [hinge.md](hinge.md) — anything that turns about a fixed axis: lids, doors, flaps, wheels
- [slider.md](slider.md) — anything that slides in a straight line: drawers, latches, pistons
- [gears.md](gears.md) — joints that follow another at a fixed ratio: gears, belts, mirrored pairs
- [pan-tilt.md](pan-tilt.md) — one joint carried by another
- [servo-linkage.md](servo-linkage.md) — horn, pushrod and lever: motion a fixed ratio can't describe

Joining parts:

- [fasteners.md](fasteners.md) — screws, heat-set threaded inserts, nut traps, magnets: hole sizes, design rules, hardware list, tool access
- [printed-circuits.md](printed-circuits.md) — conductive filament: traces, touch pads, LEDs, joining wires and plugs, measuring a filament

Surface and printing:

- [text-and-svg.md](text-and-svg.md) — names, labels, logos and icons: raised, engraved or inlaid; fonts; what SVG import really does
- [multi-material.md](multi-material.md) — a filament per part, inlays and lettering, flexible TPU parts, mixing materials

Control software:

- [behaviours.md](behaviours.md) — modes, idle motion, timed sequences, state machines
- [inputs.md](inputs.md) — buttons, switches and sensors, and how to fake them in the viewer
- [led-indicator.md](led-indicator.md) — lights that show in the viewer and on the device
- [safety-limits.md](safety-limits.md) — ranges, speeds, and keeping a mechanism from hurting itself
- [hardware-driver.md](hardware-driver.md) — running the same code on a Raspberry Pi with real servos
- [porting-firmware.md](porting-firmware.md) — when the target is an Arduino or other microcontroller

Working examples to copy from: `model/` as shipped (hinge), `examples/bracket/` (static), `examples/enclosure/` (screws into heat-set inserts), `examples/lightpad/` (printed wiring),
`examples/waver/` (servo, button, light, two behaviours).
