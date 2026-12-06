// Sealed box: a lid screwed down onto a seal. The seal is a bead of flexible filament printed into the lid; a
// ridge round the box's rim presses into it. A flexible grommet takes a cable through the wall.
// Shows the seals library: the squeeze set by faces that meet, the screws outside the seal line.
// Units mm. Front faces -Y, top is +Z.
use <../../../model/seals.scad>           // in your own project: use <seals.scad>
use <../../../model/fasteners.scad>

part = "assembly";      // assembly | box | lid | seal | grommet

size     = [80, 60, 30];    // outside of the box, without the screw posts
corner   = 6;               // outside corner radius
wall     = 3.6;
floor_t  = 2.4;
lid_t    = 4;
screw    = "M3";
screw_l  = 10;
screw_x  = 25;              // screw posts: this far each side of the middle, on the long sides
seal_in  = 1.4;             // the seal's centreline, in from the wall's inside face: leaves a sound lip of lid outside it
bead_w   = 2.4;             // the seal: a bead this wide and deep in the lid
bead_depth = 2;
tongue_w = 1.2;             // the ridge on the rim that presses into it
tongue_h = 0.5;
cable_d  = 4;
cable_z  = 14;              // height of the cable's hole

$fa = 4;
$fs = 0.3;

post_d    = insert_boss_d(screw);
post_y    = size.y / 2 + post_d / 2 - 1;                          // posts stand outside the wall: outside the seal
seal_line = [size.x - 2 * wall + 2 * seal_in, size.y - 2 * wall + 2 * seal_in];     // the seal runs along the wall's top
seal_r    = corner - wall + seal_in;
assert(wall - seal_in - bead_w / 2 >= 0.8, "the lid's lip outside the seal groove is too thin to print");
squeeze   = seal_squeeze(bead_depth, tongue = tongue_h);          // rim and lid meet face to face: that sets it
seal_check("lid seal", squeeze);

screw_xy   = [for (sx = [-1, 1], sy = [-1, 1]) [sx * screw_x, sy * post_y]];
insert_pos = [for (p = screw_xy) [p.x, p.y, size.z]];
screw_pos  = [for (p = screw_xy) [p.x, p.y, size.z + lid_t]];
grommet_at = [0, -size.y / 2 + wall / 2, cable_z];

hardware = [
    [str(screw, " x ", screw_l, " countersunk screw"), len(screw_xy), "lid to box"],
    [str(screw, " heat-set insert"), len(screw_xy), "box screw posts",
     str("for a ", insert_d(screw), " mm hole, ", insert_l(screw), " mm long: check yours")],
];

studio_values = [["insert_pos", insert_pos], ["screw_pos", screw_pos], ["hardware", hardware],
                 ["squeeze_percent", round(squeeze * 100)], ["seal_length", seal_length(seal_line, seal_r)]];
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

module outline(grow = 0) {                                        // the box seen from above
    hull() for (sx = [-1, 1], sy = [-1, 1]) translate([sx * (size.x / 2 - corner), sy * (size.y / 2 - corner)]) circle(r = corner + grow);
}
module posts() { for (p = screw_xy) translate(p) circle(d = post_d); }

module box() {
    difference() {
        union() {
            linear_extrude(size.z) { outline(); posts(); }
            translate([0, 0, size.z]) seal_tongue(seal_line, seal_r, tongue_w, tongue_h);
        }
        translate([0, 0, floor_t]) linear_extrude(size.z) outline(-wall);
        for (p = insert_pos) insert_hole(p, "top", screw, screw_past = 1);
        translate(grommet_at) rotate([90, 0, 0]) cylinder(d = grommet_hole_d(cable_d), h = wall + 2, center = true);
    }
}

module lid() {
    difference() {
        translate([0, 0, size.z]) linear_extrude(lid_t) { outline(); hull() posts(); }
        translate([0, 0, size.z]) mirror([0, 0, 1]) seal_groove(seal_line, seal_r, bead_w, bead_depth);
        for (p = screw_pos) screw_hole(p, "top", screw, length = lid_t + 1, head = "countersunk");
    }
}

module seal() { translate([0, 0, size.z]) mirror([0, 0, 1]) seal_bead(seal_line, seal_r, bead_w, bead_depth); }

module grommet_part() { translate(grommet_at) rotate([-90, 0, 0]) grommet(cable_d, wall);  }

if (part == "box") box();
else if (part == "lid") lid();
else if (part == "seal") seal();
else if (part == "grommet") grommet_part();
else if (part == "assembly") {
    color("#8fa3b8") box();
    color("#e0a23a") lid();
    color("#2b2b2e") { seal(); grommet_part(); }
}
else assert(false, str("unknown part: ", part));
