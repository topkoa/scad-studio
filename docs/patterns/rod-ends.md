# Rod ends (heim joints) and ball-jointed links

**Use for** a link between two things that do not move in the same plane: a steering tie rod, a pushrod from a
servo horn to a flap, a bell crank. Each end of the rod holds a ball with a hole through it; the ball sits on a
pin and the rod is free to lean and swivel on it. Library: `model/drive.scad`. Working example:
`examples/tierod`.

**Don't use for** two levers that swing in the same plane: a plain pin through a hole does that. Or for real
loads: a printed eye splits along its layers. Printed rod ends are for light linkages.

## The parts

```openscad
use <drive.scad>
module rod()    { translate(ball_a) rod_end_housing(12, shank = [6, 20]); ... }   // the eye and its shank
module ball_a() { translate(ball_a) rod_end_ball(12, bore = 4.3); }               // a part of its own
module lever()  { ...; translate(ball_a) rod_end_stud(12, pin = 4, shoulder = 3); }   // shoulder and pin, part of the lever
```

Rod and balls print **in place**: one print, the balls already inside, flat on the bed (eye and ball are flush
underneath). `gap` (0.35) is the space between ball and eye: the joint's play, and what your printer needs to
keep them from fusing. It is a typical value: print one rod end before a set (`fit-test` skill), and twist the
ball free after printing.

`rod_end_tilt(ball_d, pin)` is how far the rod can lean on its ball before the eye meets the shoulder: about
27 degrees for a 12 mm ball on a 4 mm pin. Swivelling about the pin is unlimited.

## In the manifest

A ball joint is not a joint type. It is two turns about the ball's centre, and **a part's `"joint"` may be a
list** of up to three joints, applied in order, the first nearest the parent:

```json
{"name": "rod", "parent": "lever",
 "joint": [{"id": "rod_yaw",   "type": "revolute", "origin": "$ball_a", "axis": [0, 0, 1]},
           {"id": "rod_pitch", "type": "revolute", "origin": "$ball_a", "axis": "$pitch_axis"}]},
{"name": "ball_a", "parent": "rod", "print_with": "rod",
 "joint": [{"id": "ball_a_x", "type": "revolute", "origin": "$ball_a", "axis": [1, 0, 0]},
           {"id": "ball_a_y", "type": "revolute", "origin": "$ball_a", "axis": [0, 1, 0]}]}
```

- The rod is a child of one lever and turns about that lever's ball.
- Each ball is a child of the rod, `"print_with"` it, and turns about its own centre so that its hole stays on
  its pin.
- The far lever is a child of the frame, as it would be without the rod.

Nothing in that ties the rod to the far lever. The model does: every one of those joints is `coupled` to the
driving joint by a table the model prints.

## The tables

Work the linkage out in OpenSCAD, where the dimensions are. `drive.scad` has what it takes:

| Helper | Gives |
|---|---|
| `turn_about(axis, degrees)` | the 3 x 3 matrix for a turn; `turned_back(m)` undoes one |
| `solve_angle(function (f) ..., guess)` | the angle at which the function is zero |
| `ball_turns(v)` | the two turns, about X then Y, that point a ball's hole (along Z) along `v` |
| `ball_lean(turns)` | how far that leans the ball in its eye, to hold against `rod_end_tilt` |

The steps, as in `examples/tierod/model/parts.scad`:

1. Write where each ball is as a function of its lever's angle.
2. The far lever's angle is the one that keeps the balls `rod_len` apart: `solve_angle`.
3. The rod's yaw and pitch are the direction from ball to ball, seen from the lever the rod hangs on.
4. Each ball's two turns are `ball_turns` of its pin's direction, seen from the rod.
5. Print a table of each against the driving angle through `studio_values`, and `assert` the most any ball
   leans is under `rod_end_tilt`.

Give the driving joint `"check_steps"`. `studio.check` then moves the whole linkage, and it only passes if the
far ball stays on its pin, both pins stay in their holes and the eyes clear the shoulders: that is the proof
that the tables and axes are right. A table left flat, or a ball that does not swivel, fails it.

## Pitfalls

- Axes are the ones at rest, in model coordinates. The pitch axis is level and square to the rod at rest.
- The order of a joint list matters: yaw then pitch is not pitch then yaw.
- A shank thicker than the eye will not lie flat: the library refuses it.
- Plain pins, as in the example, let the rod lift off. On a real linkage put a screw down through each ball
  (`fasteners` skill) and give it an `access` entry.
- A table has a point every few degrees and straight lines between: steps of 2.5 degrees keep the error far
  under the play in the joint.
