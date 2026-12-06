# Tracks (tank treads): hinged links round two sprockets

**Use for** a tracked vehicle, a conveyor, a crawler base. Library: `model/drive.scad` (the `track_` modules).
Working example: `examples/track`.

**Don't use for** speed or load. Printed tracks are for models and light robots; they stretch at the pins and
throw themselves off if the sprockets are not in line.

## Shape

```openscad
use <drive.scad>
links = 26;  pitch = 12;  teeth = 10;                       // teeth even; links - teeth even
centres = track_centres(links, pitch, teeth);              // between the two axles: the loop comes out exact
module one_link()   { track_link(pitch, track_w, t = link_t); }
module sprocket_a() { track_sprocket(pitch, teeth, track_w, shaft = axle, turn = track_turn("a", links, teeth), link_t = link_t); }
module track()      { track_loop(links, pitch, teeth, skip = [spare]) one_link(); }      // every link but one
module link()       { track_place(spare, links, pitch, teeth) one_link(); }             // the one that is printed
```

The library draws the loop in the XY plane with the axles along Z, the first sprocket's axle at the origin and
the second at `[centres, 0]`. Stand it up for a vehicle: `translate(axle_a) rotate([90, 0, 0]) ...`, and the
sprockets' joint axis becomes `[0, -1, 0]`.

| | |
|---|---|
| `pitch` | pin to pin. 10 to 15 mm for hand-sized models; at least 2.5 times the link thickness |
| `teeth` | per sprocket, an even number, the same on both. Sprocket size follows: `track_radius(pitch, teeth)` |
| `links` | the loop. `links - teeth` must be even: the straight runs are `(links - teeth) / 2` links each |
| Link `t` | 4 mm with a 1.75 mm pin leaves a printable wall round the hole; the library refuses less |
| Pin | a length of 1.75 mm filament through each joint, ends melted over. `pin_fit` 0.3 |
| `grouser` | the bar on the ground side. 0 for a smooth track |
| More wheels | road wheels and return rollers are plain wheels (`wheel_rim` or a cylinder) inside the loop: the loop's shape here is two sprockets only |

## Manifest

The loop is not a print and does not move in the viewer, so it is one reference part; the print is one link:

```json
{"name": "sprocket_a", "parent": "side", "joint": {"id": "drive", "type": "revolute", "origin": "$axle_a", "axis": [0, -1, 0]}},
{"name": "sprocket_b", "parent": "side", "joint": {"id": "idle",  "type": "revolute", "origin": "$axle_b", "axis": [0, -1, 0]}},
{"name": "track", "parent": "side", "flexure": true, "print": false},
{"name": "link",  "parent": "side", "print": {"qty": "$links", "up": [0, 0, 1]}}
"coupled":  [{"joint": "idle", "from": "drive", "ratio": 1}],
"hardware": [{"item": "1.75 mm filament, cut to 22 mm", "qty": 26, "for": "hinge pins of the track"}]
```

- `track`: every link but one, drawn where it sits. `"flexure": true` leaves it out of the collision test (it
  is drawn still while the sprockets turn under it); `"print": false` keeps it off the print list.
- `link`: the remaining place in the loop, chosen in a straight run where no sprocket tooth reaches it
  (`spare`). It is the part that is printed, `links` times.

## What is proved, and where

The viewer cannot run the track round, so `studio.check` on a model does not test teeth against links. The
library's own tests do: the sprockets and the loop are built at ten positions through one link of travel and
must not overlap, neighbouring links must not overlap round the bend, and the loop must close. Change the
link or the tooth in the library and those tests are what to run (`python -m pytest tests/test_drive.py`).
In a model, check what the library cannot know: that the two axles are `track_centres` apart, and that
nothing else is in the track's way.

OpenSCAD's own preview does run the track: the example's assembly passes `phase = drive / (360 / teeth)` to
`track_loop`, so `python -m studio.render --set drive=18` shows it half a tooth on.

## Printing

- Links ground side down, 26 on one plate (`plates` skill).
- Sprockets flat. A driven sprocket needs a D or hex hole (`shaft = [5, "d", 4.2]`); an idler a round one.
- Tension: there is no adjuster in the library. Make one axle's position a slot, or add a link pair.

## Pitfalls

- `links - teeth` odd, or an odd tooth count: the loop cannot close; the library says so.
- Sprockets out of phase with each other. Use `track_turn("a", ...)` and `track_turn("b", ...)`, not the same turn.
- Axles not exactly `track_centres` apart: too slack and it skips, too tight and the pins bind.
- Expecting the viewer's animation to move the links. It turns the sprockets; the track is drawn still.
