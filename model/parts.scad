// Hinged box: the example model. One module per part, a `part` selector at the top, a dispatch at the bottom.
// Open this file in OpenSCAD to see the whole assembly; the tools export one part at a time with -D part="name".
include <spec.scad>
use <art.scad>            // text and SVG artwork on faces: art_text2d, art_svg2d, art_cut, art_fill, art_raised

part = "assembly";      // assembly | base | feet | lid | lid_mark | pin
lid_open = 0;           // joint (degrees): poses the assembly preview, same name as the joint id in studio.json

$fa = 4;
$fs = 0.3;

// Values the manifest refers to as "$name" (model/studio.json). Printed on every run; read by studio.export.
pin_len = 3 * knuckle_w + 2 * knuckle_gap;
studio_values = [["hinge_pos", hinge_pos], ["pin_travel", pin_len + 5]];     // pin_travel: how far the pin slides to come out
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

module at_hinge() { translate(hinge_pos) rotate([0, 90, 0]) children(); }     // children drawn along the hinge axis

module knuckle(w, hole) {
    at_hinge() difference() {
        cylinder(d = hinge_d, h = w, center = true);
        cylinder(d = hole, h = w + 1, center = true);
    }
}

module base() {
    side_x = knuckle_w + knuckle_gap;                       // centre of each outer knuckle
    difference() {
        union() {
            translate([-box.x / 2, -box.y / 2, 0]) cube(box);
            for (s = [-1, 1]) hull() {                      // outer knuckles, each on a gusset that prints without support
                translate([s * side_x, 0, 0]) at_hinge() cylinder(d = hinge_d, h = knuckle_w, center = true);
                translate([s * side_x - knuckle_w / 2, box.y / 2 - 0.01, hinge_pos.z - hinge_d / 2 - 8]) cube([knuckle_w, 0.01, 8]);
            }
        }
        translate([-box.x / 2 + wall, -box.y / 2 + wall, floor_t]) cube([box.x - 2 * wall, box.y - 2 * wall, box.z]);
        at_hinge() cylinder(d = pin_d + pin_fit, h = box.x, center = true);
        feet();                                             // pockets the pads are printed into
        art_cut([0, -box.y / 2, label_z], "front", label.y) art_text2d(label_text, size = label.x);     // engraved on the front
    }
}

// Four grip pads, flush with the underside: one part (four islands), printed fused into the base in a flexible
// filament. Flush, so the base still sits flat on the bed and needs no support.
module feet() {
    for (sx = [-1, 1], sy = [-1, 1])
        translate([sx * (box.x / 2 - foot_in), sy * (box.y / 2 - foot_in), 0]) cylinder(d = foot.x, h = foot.y);
}

module lid() {
    difference() {
        union() {
            translate([-box.x / 2, -box.y / 2, box.z]) cube([box.x, box.y, lid_t]);
            translate([-tab.x / 2, -box.y / 2 - tab.y, box.z]) cube([tab.x, tab.y + 1, lid_t]);          // thumb tab
            hull() {                                                                                       // centre knuckle and its arm
                at_hinge() cylinder(d = hinge_d, h = knuckle_w - knuckle_gap, center = true);
                // the arm starts at the lid's back face: started any further forward, its sloping underside dips into the back wall
                translate([-(knuckle_w - knuckle_gap) / 2, box.y / 2 - 0.01, box.z]) cube([knuckle_w - knuckle_gap, 0.01, lid_t]);
            }
        }
        at_hinge() cylinder(d = pin_d + pin_free, h = box.x, center = true);
        art_cut(mark_at, "top", mark.y) mark_art();                                                    // pocket for the inlay
    }
}

// The inlay: an SVG star, its own part, printed with the lid in another filament. The pocket (art_cut, above)
// and the inlay (art_fill) are made from the same 2D module, so one always fills the other exactly.
mark_at = [mark_pos.x, mark_pos.y, box.z + lid_t];          // a point on the lid's top face
module mark_art() { art_svg2d("art/star.svg", width = mark.x); }
module lid_mark() { art_fill(mark_at, "top", mark.y) mark_art(); }

module pin() {
    at_hinge() {
        cylinder(d = pin_d, h = pin_len, center = true);
        translate([0, 0, pin_len / 2]) cylinder(d = pin_d + 2, h = 1.2);                                       // head
    }
}

module lid_pose() { translate(hinge_pos) rotate([-lid_open, 0, 0]) translate(-hinge_pos) children(); }

if (part == "base") base();
else if (part == "feet") feet();
else if (part == "lid") lid();
else if (part == "lid_mark") lid_mark();
else if (part == "pin") pin();
else if (part == "assembly") {
    color("#d8b26e") base();
    color("#2b2b2e") feet();
    color("#6ea8d8") lid_pose() lid();
    color("#f2f2ee") lid_pose() lid_mark();
    color("#9a9ea6") pin();
}
else assert(false, str("unknown part: ", part));
