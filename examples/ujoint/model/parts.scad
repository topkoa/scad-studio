// Universal joint: two shafts out of line by 25 degrees, joined by two yokes and a cross, in a frame that holds
// both shafts. Shows the universal joint in drive.scad and a joint that follows another by a table.
// Units mm. Front faces -Y, top is +Z. The first shaft runs along X; the second leans toward +Y.

use <../../../model/drive.scad>           // in your own project: use <drive.scad>
use <../../../model/flexures.scad>

part = "assembly";      // assembly | frame | yoke_in | cross | yoke_out

joint_d   = 20;         // over the yokes
bend      = 25;         // degrees the second shaft is out of line with the first
shaft     = [6, "round", 0];
stub      = 22;         // length of each yoke's shaft
axis_z    = 18;         // height of the shafts over the base
bearing_t = 6;          // thickness of each bearing block
bearing_w = 16;
bearing_fit = 0.5;      // the shafts spin in the blocks
bearing_gap = 0.6;      // between a yoke's base and its block
base_t    = 3;
material  = "PETG";

centre     = [0, 0, axis_z];                                          // the middle of the joint
bearing_at = ujoint_length(joint_d, bend) + bearing_gap;              // from the centre to the near face of a block
flex_check("yoke ears, sprung over the cross", ujoint_snap_strain(joint_d, bend), material);

spin = 0;                                                             // joint: degrees the first shaft has turned
studio_values = [["centre", centre], ["cross_table", ujoint_cross_table(bend)], ["out_table", ujoint_out_table(bend)]];
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

$fa = 4;
$fs = 0.4;

// The library draws the joint about Z with the second shaft leaning toward +X. Here: about X, leaning toward +Y.
module laid() { translate(centre) rotate([90, 0, 90]) children(); }

module block() {                                                      // one bearing block, its shaft along +X from the centre
    translate([bearing_at, -bearing_w / 2, -axis_z]) cube([bearing_t, bearing_w, axis_z + shaft[0] / 2 + 4]);
}
module block_hole() {
    translate([bearing_at - 1, 0, 0]) rotate([0, 90, 0]) cylinder(d = shaft[0] + bearing_fit, h = bearing_t + 2);
}

module frame() {
    difference() {
        union() {
            translate(centre) { rotate([0, 0, 180]) block(); rotate([0, 0, bend]) block(); }
            hull() translate([0, 0, axis_z]) {                        // the base under both blocks
                rotate([0, 0, 180]) translate([bearing_at, -bearing_w / 2, -axis_z - base_t]) cube([bearing_t, bearing_w, base_t]);
                rotate([0, 0, bend]) translate([bearing_at, -bearing_w / 2, -axis_z - base_t]) cube([bearing_t, bearing_w, base_t]);
            }
        }
        translate(centre) { rotate([0, 0, 180]) block_hole(); rotate([0, 0, bend]) block_hole(); }
    }
}

module yoke_in()  { laid() rotate([0, 0, 0]) ujoint_yoke(joint_d, bend, shaft, stub); }
module cross()    { laid() ujoint_cross(joint_d); }
module yoke_out() { laid() rotate([180, 0, 90]) ujoint_yoke(joint_d, bend, shaft, stub); }

angles = ujoint_angles(spin, bend);
module about(axis, a) { translate(centre) rotate(a = a, v = axis) translate(-centre) children(); }

if (part == "frame") frame();
else if (part == "yoke_in") yoke_in();
else if (part == "cross") cross();
else if (part == "yoke_out") yoke_out();
else if (part == "assembly") {
    color("#c9ced6") frame();
    about([1, 0, 0], spin) {
        color("#d86e6e") yoke_in();
        about([0, 1, 0], angles[0]) {
            color("#33363b") cross();
            about([0, 0, 1], angles[1]) color("#6ea8d8") yoke_out();
        }
    }
}
else assert(false, str("unknown part: ", part));
