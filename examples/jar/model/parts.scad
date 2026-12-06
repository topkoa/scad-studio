// Jar: a pot and a screw cap. Shows printed threads (threads.scad): a threaded neck and the cap that fits it.
// Units mm. Front faces -Y, top is +Z. The cap is modelled screwed home; a screw joint unscrews it.

use <../../../model/threads.scad>         // in your own project: use <threads.scad>

part = "assembly";      // assembly | jar | cap

body_d    = 46;         // outside of the pot
body_h    = 34;         // floor to the top of the neck
wall      = 2.4;
floor_t   = 2;
neck_d    = 40;         // outside (major) diameter of the thread
neck_h    = 10;         // threaded length
pitch     = 3;          // coarse: prints cleanly and closes in a few turns
bore_d    = thread_minor_d(neck_d, pitch) - 2 * wall;      // the opening: the neck keeps a full wall under the thread
thread_fit = 0.35;      // gap between neck and cap, on the radius. From a fit test of your printer
cap_d     = 49;
cap_top   = 2.4;
cap_gap   = 0.4;        // between the cap's skirt and the pot's shoulder, and between the cap's top and the rim
grip_n    = 24;         // flutes round the cap
grip_d    = 3;

neck_z = body_h - neck_h;                                   // the shoulder the thread starts from
cap_z  = neck_z + cap_gap;                                  // underside of the cap's skirt
cap_h  = body_h + cap_gap + cap_top - cap_z;

cap_turn = 0;                                               // joint: degrees unscrewed (anticlockwise seen from above)
studio_values = [["thread_axis", [0, 0, neck_z]], ["thread_lead", pitch]];      // for the manifest's screw joint
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

$fa = 4;
$fs = 0.4;

module jar() {
    difference() {
        union() {
            cylinder(d = body_d, h = neck_z);
            translate([0, 0, neck_z]) thread_rod(d = neck_d, pitch = pitch, h = neck_h);
        }
        translate([0, 0, floor_t]) cylinder(d = bore_d, h = body_h);
    }
}

module cap() {
    difference() {
        translate([0, 0, cap_z]) cylinder(d = cap_d, h = cap_h);
        // the same thread as the neck, from the same height, so the two are in step; a lead-in at the mouth
        translate([0, 0, neck_z]) thread_cut(d = neck_d, pitch = pitch, h = neck_h + cap_gap, fit = thread_fit, taper = 1);
        for (i = [0 : grip_n - 1]) rotate([0, 0, 360 * i / grip_n])
            translate([cap_d / 2 + grip_d * 0.2, 0, cap_z - 1]) cylinder(d = grip_d, h = cap_h + 2);
    }
}

if (part == "jar") jar();
else if (part == "cap") cap();
else if (part == "assembly") {
    color("#d8b26e") jar();
    translate([0, 0, pitch * cap_turn / 360]) rotate([0, 0, cap_turn]) color("#6ea8d8") cap();
}
else assert(false, str("unknown part: ", part));
