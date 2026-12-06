// Wheel: a hard rim with a soft tyre on a D-shaped axle, in a stand. Shows drive.scad: shafts, the holes that
// grip them, and a wheel whose tyre is its own part in a flexible filament.
// Units mm. Front faces -Y, top is +Z. The axle runs along X, as on a vehicle.

use <../../../model/drive.scad>           // in your own project: use <drive.scad>

part = "assembly";      // assembly | stand | axle | rim | tyre

wheel_d   = 60;         // over the tyre
wheel_w   = 16;
tyre_t    = 4;          // rubber between rim and ground, tread included
axle      = [5, "d", 4.2];      // diameter, section, flat: the wheel turns with the axle
axle_fit  = 0.15;       // the rim on the axle: a push fit
bearing_fit = 0.5;      // the axle in the stand: it spins
stand_t   = 5;          // thickness of the upright
stand_w   = 24;
base      = [30, 50, 4];
head      = [9, 2.5];   // the axle's head: diameter, thickness
gap       = 0.5;        // between upright and wheel, and under the head
ground    = 3;          // the tyre clears the base by this

axle_z    = base.z + ground + wheel_d / 2;
wheel_x   = stand_t + gap;                                  // inner face of the wheel
axle_len  = stand_t + 2 * gap + wheel_w;                    // from under the head to the wheel's outer face
wheel_at  = [wheel_x, 0, axle_z];

spin = 0;                                                   // joint: degrees the wheel has turned
studio_values = [["axle_line", [0, 0, axle_z]], ["axle_travel", axle_len + 2]];      // travel: how far the axle is pulled back to come out
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

$fa = 4;
$fs = 0.4;

module along_x() { rotate([0, 90, 0]) children(); }         // the libraries draw about Z: lay it along X

module stand() {
    difference() {
        union() {
            translate([-base.x + stand_t, -base.y / 2, 0]) cube(base);
            hull() {                                                              // the upright, rounded over the axle
                translate([0, -stand_w / 2, 0]) cube([stand_t, stand_w, base.z]);
                translate([0, 0, axle_z]) along_x() cylinder(d = axle[0] + 10, h = stand_t);
            }
        }
        translate([0, 0, axle_z]) along_x() shaft_hole(axle[0], stand_t, "round", fit = bearing_fit / 2);
    }
}

module axle() {
    translate([-gap, 0, axle_z]) along_x() {
        shaft_rod(axle[0], axle_len, axle[1], axle[2]);
        translate([0, 0, -head[1]]) cylinder(d = head[0], h = head[1]);
    }
}

module rim()  { translate(wheel_at) along_x() wheel_rim(wheel_d, wheel_w, tyre = tyre_t, shaft = axle, shaft_fit = axle_fit); }
module tyre() { translate(wheel_at) along_x() wheel_tyre(wheel_d, wheel_w, tyre = tyre_t, tread = "blocks"); }

module turned() { translate([0, 0, axle_z]) rotate([spin, 0, 0]) translate([0, 0, -axle_z]) children(); }

if (part == "stand") stand();
else if (part == "axle") axle();
else if (part == "rim") rim();
else if (part == "tyre") tyre();
else if (part == "assembly") {
    color("#c9ced6") stand();
    turned() { color("#9a9ea6") axle(); color("#e8c468") rim(); color("#2b2b2e") tyre(); }
}
else assert(false, str("unknown part: ", part));
