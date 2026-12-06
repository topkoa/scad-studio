// Enclosure: a tray and a lid held by four screws into heat-set threaded inserts.
// Shows the fasteners library, a hardware list that comes from the model, and tool-access checks.
// Units mm. Front faces -Y, top is +Z.
use <../../../model/fasteners.scad>       // in your own project: use <fasteners.scad>
use <../../../model/art.scad>             // art_id: the small part IDs

part = "assembly";      // assembly | tray | lid

box      = [70, 50, 24];    // outer size of the tray
wall     = 2;
floor_t  = 2;
lid_t    = 3;
screw    = "M3";
post_in  = 5;               // screw centres, in from the outer faces
post_d   = insert_boss_d(screw);       // the corner posts the inserts sit in
screw_l  = 8;               // lid (3) + into the insert (5)
id_size  = 4;               // letter height of the engraved part IDs

$fa = 4;
$fs = 0.3;

screw_xy   = [for (sx = [-1, 1], sy = [-1, 1]) [sx * (box.x / 2 - post_in), sy * (box.y / 2 - post_in)]];
insert_pos = [for (p = screw_xy) [p.x, p.y, box.z]];                 // top of each post: the insert goes in here
screw_pos  = [for (p = screw_xy) [p.x, p.y, box.z + lid_t]];         // top of the lid: the screw head sits here

// Things to buy that are not modelled: [item, how many, what for, note]. The counts follow the model.
hardware = [
    [str(screw, " x ", screw_l, " countersunk screw"), len(screw_xy), "lid to tray"],
    [str(screw, " heat-set insert"), len(screw_xy), "tray corner posts",
     str("for a ", insert_d(screw), " mm hole, ", insert_l(screw), " mm long: check yours")],
];

// Values the manifest refers to as "$name" (model/studio.json).
studio_values = [["insert_pos", insert_pos], ["screw_pos", screw_pos], ["hardware", hardware]];
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

module tray() {
    difference() {
        union() {
            difference() {
                translate([-box.x / 2, -box.y / 2, 0]) cube(box);
                translate([-box.x / 2 + wall, -box.y / 2 + wall, floor_t]) cube([box.x - 2 * wall, box.y - 2 * wall, box.z]);
            }
            for (p = screw_xy) translate([p.x, p.y, 0]) cylinder(d = post_d, h = box.z);      // corner posts
        }
        for (p = insert_pos) insert_hole(p, "top", screw, screw_past = 1);
        art_id([0, 0, 0], "bottom", "A", size = id_size);                     // underside: out of sight
    }
}

module lid() {
    difference() {
        translate([-box.x / 2, -box.y / 2, box.z]) cube([box.x, box.y, lid_t]);
        for (p = screw_pos) screw_hole(p, "top", screw, length = lid_t + 1, head = "countersunk");
        art_id([0, 0, box.z], "bottom", "B", size = id_size);                 // inner face: hidden when closed
    }
}

if (part == "tray") tray();
else if (part == "lid") lid();
else if (part == "assembly") {
    color("#8fa3b8") tray();
    color("#e0a23a") lid();
}
else assert(false, str("unknown part: ", part));
