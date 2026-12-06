// Waver: example of a model driven by control software. A servo in the base swings an arm; a button makes it
// wave; a light shows what it is doing. The code is in ../control/ and runs in the viewer's simulator.
// Units mm. Front faces -Y, top is +Z.

part = "assembly";      // assembly | base | arm | lens
arm_angle = 0;          // joint (degrees): 0 = straight up, positive = toward +X

body      = [60, 40, 30];
shaft_pos = [0, -body.y / 2, 20];       // where the servo shaft comes out of the front face
boss      = [10, 1];                    // diameter, height of the boss the arm rides on
arm_t     = 4;
arm_len   = 48;
lens_pos  = [20, -body.y / 2, 8];
lens_d    = 6;

$fa = 4;
$fs = 0.3;

studio_values = [["shaft_pos", shaft_pos]];
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

module facing_front() { rotate([90, 0, 0]) children(); }      // children's +Z points out of the front face (-Y)

module base() {
    difference() {
        union() {
            translate([-body.x / 2, -body.y / 2, 0]) cube(body);
            translate(shaft_pos) facing_front() cylinder(d = boss.x, h = boss.y);
        }
        translate(lens_pos) facing_front() translate([0, 0, -2]) cylinder(d = lens_d + 0.4, h = 3);     // lens pocket
    }
}

module arm() {
    y0 = shaft_pos.y - boss.y;                                  // back face of the arm sits on the boss
    translate([shaft_pos.x, y0, shaft_pos.z]) facing_front() linear_extrude(arm_t) {
        hull() { circle(d = 12); translate([0, arm_len]) circle(d = 8); }
        translate([0, arm_len]) circle(d = 18);                 // the "hand"
    }
}

module lens() {
    translate(lens_pos) facing_front() translate([0, 0, -2]) cylinder(d = lens_d, h = 3.5);
}

module arm_pose() { translate(shaft_pos) rotate([0, arm_angle, 0]) translate(-shaft_pos) children(); }

if (part == "base") base();
else if (part == "arm") arm();
else if (part == "lens") lens();
else if (part == "assembly") {
    color("#5b6470") base();
    color("#e0a23a") arm_pose() arm();
    color("#dfe6ee") lens();
}
else assert(false, str("unknown part: ", part));
