// Tie rod: a lever that swings flat on a plate works a bell crank that swings upright, through a rod with a ball
// joint (rod end) at each end. The crank's pin leans as it swings, so its ball swivels in the rod's eye.
// Shows the rod end in drive.scad, a list of joints on one part, and joints that follow by table.
// Units mm. Front faces -Y, top is +Z.

use <../../../model/drive.scad>           // in your own project: use <drive.scad>

part = "assembly";      // assembly | plate | lever_a | lever_b | rod | ball_a | ball_b

ball_d   = 12;
bore     = 4.3;         // the hole through each ball
pin      = 4;           // the pins the balls sit on
arm_a    = 14;          // pivot to ball, the lever
arm_b    = 18;          // pivot to ball, the bell crank
apart    = 50;          // the rod: ball to ball
ball_z   = 25;          // height of the balls over the plate, at rest
lever_t  = 3;
lever_w  = 10;
lift     = 1.6;         // the lever rides this far above the plate, on a boss
pivot_d  = 5;
pivot_fit = 0.5;
plate_t  = 3;
crank_t  = 8;           // the bell crank: thickness along its axle, width across it
crank_w  = 7;
crank_shoulder = 3;     // from the crank's arm up to its ball
post_t   = 6;           // the post that carries the crank's axle
post_w   = 14;
post_gap = 0.5;
swing    = 25;          // degrees the lever goes each way

eye_w   = rod_end_width(ball_d);
lever_top = lift + lever_t;

// --- where things are. The lever turns about Z at the origin, its arm along +X. The rod runs along +Y to the
// bell crank, which turns about an axle along X, its arm upright and its pin along the arm.
pivot_b = [arm_a, apart, ball_z - arm_b];
k       = [1, 0, 0];                                                 // the crank's axle
function ball_a_at(t) = turn_about([0, 0, 1], t) * [arm_a, 0, ball_z];
function ball_b_at(f) = pivot_b + turn_about(k, f) * [0, 0, arm_b];
function pin_b(f)     = turn_about(k, f) * [0, 0, 1];               // the way the crank's pin points
rod_len = norm(ball_b_at(0) - ball_a_at(0));

// --- the linkage. For the lever at t degrees:
function lever_b_at(t) = solve_angle(function (f) norm(ball_b_at(f) - ball_a_at(t)) - rod_len, -t * arm_a / arm_b);
at_rest  = (ball_b_at(0) - ball_a_at(0)) / rod_len;                  // the way the rod points at rest: level
yaw_0    = atan2(at_rest.y, at_rest.x);
pitch_axis = [-sin(yaw_0), cos(yaw_0), 0];                           // level, square to the rod: it pitches about this
function rod_way(t) = turned_back(turn_about([0, 0, 1], t)) * ((ball_b_at(lever_b_at(t)) - ball_a_at(t)) / rod_len);   // seen from the lever
function rod_yaw(t)   = atan2(rod_way(t).y, rod_way(t).x) - yaw_0;
function rod_pitch(t) = -asin(rod_way(t).z);
function rod_turn(t)  = turn_about([0, 0, 1], t) * turn_about([0, 0, 1], rod_yaw(t)) * turn_about(pitch_axis, rod_pitch(t));
function ball_a_turns(t) = ball_turns(turned_back(rod_turn(t)) * [0, 0, 1]);                // the lever's pin stays upright
function ball_b_turns(t) = ball_turns(turned_back(rod_turn(t)) * pin_b(lever_b_at(t)));     // the crank's pin leans with it

steps = [for (t = [-swing : 2.5 : swing]) t];
function table(f) = [for (t = steps) [t, f(t)]];

most_lean = max([for (t = steps) max(ball_lean(ball_a_turns(t)), ball_lean(ball_b_turns(t)))]);
assert(most_lean < rod_end_tilt(ball_d, pin), str("the rod leans ", most_lean, " degrees on a ball; this rod end allows ", rod_end_tilt(ball_d, pin)));

steer = 0;                                                           // joint: degrees the driving lever has turned
studio_values = [
    ["pivot_b", pivot_b], ["axis_b", k], ["ball_a", ball_a_at(0)], ["ball_b", ball_b_at(0)], ["pitch_axis", pitch_axis],
    ["swing", swing], ["most_lean", most_lean], ["lean_allowed", rod_end_tilt(ball_d, pin)],
    ["lever_b_table", table(function (t) lever_b_at(t))],
    ["rod_yaw_table", table(function (t) rod_yaw(t))], ["rod_pitch_table", table(function (t) rod_pitch(t))],
    ["ball_a_x_table", table(function (t) ball_a_turns(t)[0])], ["ball_a_y_table", table(function (t) ball_a_turns(t)[1])],
    ["ball_b_x_table", table(function (t) ball_b_turns(t)[0])], ["ball_b_y_table", table(function (t) ball_b_turns(t)[1])]];
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

$fa = 4;
$fs = 0.4;

module along_x() { rotate([0, 90, 0]) children(); }

module plate() {
    translate([-12, -12, -plate_t]) cube([arm_a + crank_t / 2 + post_gap + post_t + 16, apart + 24, plate_t]);
    cylinder(d = pivot_d + 5, h = lift);                                      // boss and pivot pin for the lever
    cylinder(d = pivot_d, h = lever_top + 1);
    difference() {                                                            // the post, with a hole for the crank's axle
        translate([pivot_b.x + crank_t / 2 + post_gap, pivot_b.y - post_w / 2, -0.01]) cube([post_t, post_w, pivot_b.z + post_w / 2]);
        translate(pivot_b) along_x() cylinder(d = pivot_d + pivot_fit, h = 40, center = true);
    }
}

module lever_a() {                                                            // pivot at the origin, arm along +X
    difference() {
        hull() {
            translate([0, 0, lift]) cylinder(d = lever_w, h = lever_t);
            translate([arm_a, 0, lift]) cylinder(d = lever_w, h = lever_t);
        }
        translate([0, 0, lift - 1]) cylinder(d = pivot_d + pivot_fit, h = lever_t + 2);
    }
    translate([arm_a, 0, ball_z]) rod_end_stud(ball_d, pin = pin, shoulder = ball_z - eye_w / 2 - lever_top + 0.01);
}

module lever_b() {                                                            // the bell crank: hub and axle along X, arm upright
    translate(pivot_b) {
        hull() {
            along_x() cylinder(d = lever_w, h = crank_t, center = true);
            translate([-crank_t / 2, -crank_w / 2, arm_b - eye_w / 2 - crank_shoulder - 0.01]) cube([crank_t, crank_w, 0.01]);
        }
        along_x() cylinder(d = pivot_d, h = crank_t / 2 + post_gap + post_t + 1);
        translate([0, 0, arm_b]) rod_end_stud(ball_d, pin = pin, shoulder = crank_shoulder);
    }
}

// Rod and balls are modelled as they print: flat and level, both balls square in their eyes.
module rod() {
    translate(ball_a_at(0)) rotate([0, 0, yaw_0]) rod_end_housing(ball_d, shank = [6, rod_len / 2 - rod_end_eye_d(ball_d) / 2 + 0.01]);
    translate(ball_b_at(0)) rotate([0, 0, yaw_0 + 180]) rod_end_housing(ball_d, shank = [6, rod_len / 2 - rod_end_eye_d(ball_d) / 2 + 0.01]);
}
module ball_a() { translate(ball_a_at(0)) rod_end_ball(ball_d, bore); }
module ball_b() { translate(ball_b_at(0)) rod_end_ball(ball_d, bore); }

module about(at, axis, a) { translate(at) rotate(a = a, v = axis) translate(-at) children(); }

if (part == "plate") plate();
else if (part == "lever_a") lever_a();
else if (part == "lever_b") lever_b();
else if (part == "rod") rod();
else if (part == "ball_a") ball_a();
else if (part == "ball_b") ball_b();
else if (part == "assembly") {
    color("#c9ced6") plate();
    about(pivot_b, k, lever_b_at(steer)) color("#6ea8d8") lever_b();
    about([0, 0, 0], [0, 0, 1], steer) {
        color("#d86e6e") lever_a();
        about(ball_a_at(0), [0, 0, 1], rod_yaw(steer)) about(ball_a_at(0), pitch_axis, rod_pitch(steer)) {
            color("#e8c468") rod();
            about(ball_a_at(0), [1, 0, 0], ball_a_turns(steer)[0]) about(ball_a_at(0), [0, 1, 0], ball_a_turns(steer)[1]) color("#33363b") ball_a();
            about(ball_b_at(0), [1, 0, 0], ball_b_turns(steer)[0]) about(ball_b_at(0), [0, 1, 0], ball_b_turns(steer)[1]) color("#33363b") ball_b();
        }
    }
}
else assert(false, str("unknown part: ", part));
