# Printed threads: screw caps, necks, big bolts and nuts

**Use for** two printed parts that screw together: a jar and its cap, a knob on a stud, a threaded collar, a
large bolt and nut. Library: `model/threads.scad`. Working example: `examples/jar`.

**Don't use for** anything under M8, or a joint that is undone often under load. Use a metal screw into a
heat-set insert or a nut (`fasteners.scad`): a printed M3 thread strips the first time.

## The pair

```openscad
use <threads.scad>
// in the part with the stud or neck, inside union():
translate([0, 0, neck_z]) thread_rod(d = neck_d, pitch = pitch, h = neck_h);
// in the part that screws onto it, inside difference():
translate([0, 0, neck_z]) thread_cut(d = neck_d, pitch = pitch, h = neck_h + gap, fit = thread_fit, taper = 1);
```

Same `d`, same `pitch`, same `starts`, and **the same height for both** (`neck_z`): then the two threads are
in step and the parts are modelled screwed home. `python -m studio.check` proves the flanks clear each other;
if the cutter starts at another height the threads cross and the check says so.

| | |
|---|---|
| `pitch` | 1.5 mm at least; 2 to 4 for caps and lids. Left out: the metric coarse pitch for that diameter |
| `fit` | gap on the radius, cutter only. 0.3 to 0.4 turns by hand on most printers; 0.2 is stiff; find yours with a test pair |
| `starts` | more starts, more travel per turn: `starts = 4, pitch = 2` closes a lid in a quarter turn |
| `taper` | chamfer that leads the thread in. The rod has one by default; give the cutter `taper = 1` at its mouth |
| Hollow rod | the bore may be up to `thread_minor_d(d, pitch)` minus two walls |
| Length | three turns engaged is plenty for a cap; more only adds friction |

## Unscrewing it

```json
{"name": "cap", "parent": "jar",
 "joint": {"id": "cap_turn", "type": "screw", "origin": "$thread_axis", "axis": [0, 0, 1], "lead": "$thread_lead"}}
"joints": {"cap_turn": {"label": "Unscrew the cap", "min": 0, "max": 1260, "rest": 0, "unit": "deg"}}
```

A screw joint turns the part about `axis` through `origin` and moves it along the axis by `lead` mm for every
turn. `lead` is the pitch times the starts. With these threads (right-handed) and the axis pointing the way
the part comes off, positive degrees unscrew. `max`: the threaded length divided by the lead, times 360, and
a little more. The collision check then runs through the travel, and `python -m studio.limits` says where
screwing tighter stops (the cap's skirt on the shoulder) and that nothing jams on the way off. A wrong lead
or a reversed axis shows up as a collision part-way.

## Printing

- Thread axis upright. Lying down, the flanks hang over and the thread comes out oval.
- The flanks are 30 degrees from flat, as on a metric thread: a steep overhang, but only a millimetre or two
  long, which prints without supports at these pitches. `print_prep` counts it as overhang; that is expected.
- No supports inside a threaded hole, ever: they cannot be got out.
- A fine layer height (0.15 or less) for pitches under 2 mm.
- Print the pair once as a test before a long print: a 10 mm tall ring of each (`fit-test` skill).

## Pitfalls

- Different heights for rod and cutter: the threads are out of step and collide. Share one variable.
- `fit` on both parts: only the cutter takes it.
- A cap whose skirt lands on the shoulder before the thread is home: leave a gap (`cap_gap` in the example).
- Elephant's foot on the first layers closes the mouth of a threaded hole printed mouth-down: the `taper`
  on the cutter is there for that.
