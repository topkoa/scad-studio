# Patterns

Short recipes for things that come up again and again. Each says when to use it, what goes in the manifest,
what goes in OpenSCAD, what goes in control code, and what usually goes wrong.

Motion (no code needed):

- [hinge.md](hinge.md) — anything that turns about a fixed axis: lids, doors, flaps, wheels
- [living-hinge.md](living-hinge.md) — a thin strip that bends: parts printed flat in one piece and folded
- [springs.md](springs.md) — a flat spring, a snap hook: how far plastic may bend, and a joint whose travel comes from that
- [slider.md](slider.md) — anything that slides in a straight line: drawers, latches, pistons
- [gears.md](gears.md) — spur gears, rack and pinion, worm and wheel: spacing, phase, ratios, proving the mesh; other fixed-ratio followers
- [wheels.md](wheels.md) — wheels with a soft tyre, shafts and the holes that grip them, universal joints, a follower by table
- [rod-ends.md](rod-ends.md) — rod ends (heim joints): a link between things that do not move in one plane; a part with a list of joints
- [tracks.md](tracks.md) — tank treads: hinged links round two sprockets, printed one link many times
- [pan-tilt.md](pan-tilt.md) — one joint carried by another
- [servo-linkage.md](servo-linkage.md) — horn, pushrod and lever: motion a fixed ratio can't describe

Joining parts:

- [threads.md](threads.md) — printed screw threads: caps, necks, big bolts and nuts; fit, pitch, how to print them
- [seals.md](seals.md) — keeping water and dust out: O-rings, a printed TPU bead, gaskets, a cable grommet; what a printed box can and cannot keep out
- [fasteners.md](fasteners.md) — screws, heat-set threaded inserts, nut traps, magnets: hole sizes, design rules, hardware list, tool access
- [printed-circuits.md](printed-circuits.md) — conductive filament: traces, touch pads, LEDs, joining wires and plugs, measuring a filament

Things inside:

- [electronics-bay.md](electronics-bay.md) — boards on standoffs, rails and guides, finding room for a component, cable routes and lengths, getting it all in
- [imported-mesh.md](imported-mesh.md) — building on a downloaded or scanned mesh: units, repair, licence, hollowing without breaking through

Surface and printing:

- [text-and-svg.md](text-and-svg.md) — names, labels, logos and icons: raised, engraved or inlaid; fonts; what SVG import really does
- [multi-material.md](multi-material.md) — a filament per part, inlays and lettering, flexible TPU parts, mixing materials

Control software:

- [behaviours.md](behaviours.md) — modes, idle motion, timed sequences, state machines
- [inputs.md](inputs.md) — buttons, switches and sensors, and how to fake them in the viewer
- [led-indicator.md](led-indicator.md) — lights that show in the viewer and on the device
- [safety-limits.md](safety-limits.md) — ranges, speeds, and keeping a mechanism from hurting itself
- [hardware-driver.md](hardware-driver.md) — running the same code on a Raspberry Pi with real servos
- [first-power-up.md](first-power-up.md) — the checklist before power, calibrating limits on the bench, starting at boot
- [porting-firmware.md](porting-firmware.md) — when the target is an Arduino or other microcontroller

Working examples to copy from: `model/` as shipped (hinge), `examples/bracket/` (static), `examples/enclosure/` (screws into heat-set inserts), `examples/controlbox/` (boards, cables, insertion), `examples/fit-test/` (clearance gauge), `examples/jar/` (printed threads), `examples/clamshell/` (living hinge), `examples/pushbutton/` (flat spring), `examples/gears/` (gears, rack, worm), `examples/wheel/` (rim, TPU tyre, D axle), `examples/ujoint/` (universal joint), `examples/track/` (tank track), `examples/lightpad/` (printed wiring),
`examples/waver/` (servo, button, light, two behaviours).
