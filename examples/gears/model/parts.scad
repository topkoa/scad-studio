// Gears: a pinion driving a gear and a rack, and a worm driving a wheel, on one plate. Shows gears.scad.
// Units mm. Front faces -Y, top is +Z. The plate lies flat; the axles stand up from it.

use <../../../model/gears.scad>           // in your own project: use <gears.scad>

part = "assembly";      // assembly | plate | pinion | gear | rack | worm | wheel

mod        = 1.5;       // the module all the gears share: pitch diameter / teeth
gear_h     = 6;
pinion_n   = 14;
gear_n     = 28;
rack_n     = 16;
rack_back  = 4;         // solid strip behind the rack's teeth
wheel_n    = 20;
worm_d     = 12;        // pitch diameter of the worm
worm_len   = 22;
shaft_d    = 5;         // the worm's plain ends
shaft_len  = 9;
axle_d     = 5;         // posts the gears turn on
bore_fit   = 0.6;       // bore is this much bigger than the axle
fit        = 0.4;       // sliding clearance: the rack on its fence, the worm in its cradles
plate_t    = 3;
wheel_lift = 6;         // the wheel stands on a boss, so the worm clears the plate
fence_w    = 3;
cradle_w   = 5;

pinion_at = [-25, 10];                                                 // the driver's axle
gear_at   = [pinion_at.x, pinion_at.y + gear_centres(mod, pinion_n, gear_n)];
rack_y    = pinion_at.y - rack_offset(mod, pinion_n);                  // the rack's pitch line
wheel_at  = [54, 26];
worm_y    = wheel_at.y - worm_centres(mod, wheel_n, worm_d);
worm_z    = wheel_lift + gear_h / 2;                                   // the worm's axis: level with the middle of the wheel
worm_at   = [wheel_at.x, worm_y, worm_z];

rack_low  = rack_y - 1.25 * mod - rack_back;                           // the rack's back edge
ends      = rack_ends(mod, rack_n);
crank_max = 100;                                                       // degrees the pinion turns each way
rack_run  = rack_ratio(mod, pinion_n) * crank_max;                     // so the rack goes this far each way

plate_x = [pinion_at.x + ends[0] - rack_run - 3, wheel_at.x + worm_len / 2 + shaft_len + 4];
plate_y = [rack_low - fit - fence_w - 2, gear_at.y + gear_outer_d(mod, gear_n) / 2 + 3];

// joint variables (the manifest's joints), so the assembly preview and studio.render --set can pose the model
crank = 0;
worm_turn = 0;

studio_values = [["pinion_axle", [pinion_at.x, pinion_at.y, 0]], ["gear_axle", [gear_at.x, gear_at.y, 0]],
                 ["wheel_axle", [wheel_at.x, wheel_at.y, 0]], ["worm_axis", worm_at],
                 ["gear_ratio", gear_ratio(pinion_n, gear_n)], ["rack_ratio", rack_ratio(mod, pinion_n)],
                 ["worm_ratio", worm_ratio(wheel_n)], ["crank_max", crank_max]];
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

$fa = 4;
$fs = 0.4;

module post(at, h) { translate([at.x, at.y, 0]) cylinder(d = axle_d, h = h); }

module plate() {
    translate([plate_x[0], plate_y[0], -plate_t]) cube([plate_x[1] - plate_x[0], plate_y[1] - plate_y[0], plate_t]);
    post(pinion_at, gear_h);
    post(gear_at, gear_h);
    post(wheel_at, wheel_lift + gear_h);
    translate([wheel_at.x, wheel_at.y, 0]) cylinder(d = gear_root_d(mod, wheel_n) - 4, h = wheel_lift);       // the boss under the wheel
    // the fence the rack's back slides along
    translate([plate_x[0], rack_low - fit - fence_w, 0]) cube([pinion_at.x + ends[1] + rack_run + 3 - plate_x[0], fence_w, gear_h]);
    // two cradles, open at the top: the worm's plain ends drop in
    for (s = [-1, 1]) translate([worm_at.x + s * (worm_len / 2 + fit + cradle_w / 2), worm_y, 0]) difference() {
        translate([-cradle_w / 2, -shaft_d / 2 - 3, 0]) cube([cradle_w, shaft_d + 6, worm_z + shaft_d / 2]);
        translate([-cradle_w / 2 - 1, 0, worm_z]) rotate([0, 90, 0]) cylinder(d = shaft_d + bore_fit, h = cradle_w + 2);
        translate([-cradle_w / 2 - 1, -(shaft_d + bore_fit) / 2, worm_z]) cube([cradle_w + 2, shaft_d + bore_fit, shaft_d]);
    }
}

module pinion() {
    translate([pinion_at.x, pinion_at.y, 0]) {
        gear_spur(mod, pinion_n, gear_h, bore = axle_d + bore_fit, turn = gear_tooth_turn(pinion_n, -90));   // a tooth toward the rack
        translate([0, 0, gear_h]) difference() {                                                           // a knob to turn it by
            cylinder(d = gear_root_d(mod, pinion_n) - 1, h = 8, $fn = 6);
            translate([0, 0, -1]) cylinder(d = axle_d + bore_fit, h = 2);
        }
    }
}

module gear() {
    translate([gear_at.x, gear_at.y, 0])
        gear_spur(mod, gear_n, gear_h, bore = axle_d + bore_fit, turn = gear_gap_turn(gear_n, -90));       // a gap toward the pinion
}

module rack() {
    translate([pinion_at.x, rack_y, 0]) gear_rack(mod, rack_n, gear_h, back = rack_back);
}

module worm() {
    translate(worm_at) gear_worm(mod, worm_d, worm_len, ends = [shaft_len, shaft_d]);
}

module wheel() {
    translate([wheel_at.x, wheel_at.y, worm_z])
        gear_worm_wheel(mod, wheel_n, gear_h, worm_d, bore = axle_d + bore_fit, turn = gear_gap_turn(wheel_n, -90));
}

module about_z(at, a) { translate([at.x, at.y, 0]) rotate([0, 0, a]) translate([-at.x, -at.y, 0]) children(); }

if (part == "plate") plate();
else if (part == "pinion") pinion();
else if (part == "gear") gear();
else if (part == "rack") rack();
else if (part == "worm") worm();
else if (part == "wheel") wheel();
else if (part == "assembly") {
    color("#c9ced6") plate();
    about_z(pinion_at, crank) color("#d86e6e") pinion();
    about_z(gear_at, crank * gear_ratio(pinion_n, gear_n)) color("#6ea8d8") gear();
    translate([crank * rack_ratio(mod, pinion_n), 0, 0]) color("#d8b26e") rack();
    translate(worm_at) rotate([worm_turn, 0, 0]) translate(-worm_at) color("#7fb685") worm();
    about_z(wheel_at, worm_turn * worm_ratio(wheel_n)) color("#b58fd0") wheel();
}
else assert(false, str("unknown part: ", part));
