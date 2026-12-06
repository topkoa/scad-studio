// Bracket: the simplest kind of model. One static part, no joints, no control software.
// Units mm. Front faces -Y, top is +Z.

part = "assembly";      // assembly | bracket

leg     = [40, 30];     // length of each leg, width of the bracket
thick   = 4;
hole_d  = 4.5;          // M4 clearance
gusset  = 18;

$fa = 4;
$fs = 0.3;

module bracket() {
    difference() {
        union() {
            cube([leg.x, leg.y, thick]);                                   // foot
            cube([thick, leg.y, leg.x]);                                   // upright
            for (y = [0, leg.y - thick]) translate([0, y, 0])              // a gusset on each edge
                rotate([90, 0, 0]) translate([0, 0, -thick])
                    linear_extrude(thick) polygon([[thick, thick], [thick + gusset, thick], [thick, thick + gusset]]);
        }
        translate([leg.x * 0.65, leg.y / 2, -1]) cylinder(d = hole_d, h = thick + 2);
        translate([-1, leg.y / 2, leg.x * 0.65]) rotate([0, 90, 0]) cylinder(d = hole_d, h = thick + 2);
    }
}

if (part == "bracket") bracket();
else if (part == "assembly") color("#c9ced6") bracket();
else assert(false, str("unknown part: ", part));
