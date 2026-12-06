// Coupons for conductive filament: print these once per filament, measure them with a multimeter, and feed the
// readings to `python -m studio.circuits --project examples/coupons --measured ...`. Everything here prints in
// the conductive filament alone (no multi-filament printer needed).
//   strip_30 / 60 / 120   flat strips of three lengths: resistivity along the layers, with the probe contact removed
//   bar_z_15 / 30         upright bars of two heights: resistivity across the layers (always worse)
//   contact_*             the same bar with a different connection at each end pair: insert, pin, wire, screw, bare
// Units mm. Front faces -Y, top is +Z.
use <../../../model/electrics.scad>       // in your own project: use <electrics.scad>

part = "assembly";

strip     = [4, 2];             // strip section: width, height
strip_pad = 8;                  // square probe pad at each end
strips    = [30, 60, 120];      // pad centre to pad centre
bar_z     = [6, 6];             // upright bar section
bars      = [15, 30];           // their heights
contact   = [40, 10, 8];        // contact bars: long enough to grip, thick enough for an insert
term_x    = 14;                 // terminals, either side of the middle
row       = 14;                 // spacing of the rows along Y
screw     = "M3";

$fa = 4;
$fs = 0.3;

strip_y   = [for (i = [0 : len(strips) - 1]) i * (strip_pad + 4)];
bar_x     = [-10, 10];
bar_y     = strip_y[len(strips) - 1] + 16;
kinds     = ["insert", "pin", "wire", "screw", "bare"];
contact_y = [for (i = [0 : len(kinds) - 1]) bar_y + 16 + i * row];

// Values the manifest refers to as "$name": the two probe points of every coupon.
studio_values = concat(
    [for (i = [0 : len(strips) - 1], s = [-1, 1]) [str("strip_", strips[i], s < 0 ? "_a" : "_b"), [s * strips[i] / 2, strip_y[i], strip.y]]],
    [for (i = [0 : len(bars) - 1], s = [0, 1]) [str("bar_z_", bars[i], s == 0 ? "_a" : "_b"), [bar_x[i], bar_y, s * bars[i]]]],
    [for (i = [0 : len(kinds) - 1], s = [-1, 1]) [str("contact_", kinds[i], s < 0 ? "_a" : "_b"), [s * term_x, contact_y[i], contact.z]]]);
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

module strip_coupon(i) {
    translate([0, strip_y[i], 0]) {
        translate([-strips[i] / 2, -strip.x / 2, 0]) cube([strips[i], strip.x, strip.y]);
        for (s = [-1, 1]) translate([s * strips[i] / 2 - strip_pad / 2, -strip_pad / 2, 0]) cube([strip_pad, strip_pad, strip.y]);
    }
}

module bar_coupon(i) {
    translate([bar_x[i] - bar_z.x / 2, bar_y - bar_z.y / 2, 0]) cube([bar_z.x, bar_z.y, bars[i]]);
}

module contact_coupon(i) {
    kind = kinds[i];
    difference() {
        translate([-contact.x / 2, contact_y[i] - contact.y / 2, 0]) cube(contact);
        for (s = [-1, 1]) {
            p = [s * term_x, contact_y[i], contact.z];
            if (kind == "insert") terminal_hole(p, "top", screw);
            else if (kind == "pin") pin_well(p, "top");
            else if (kind == "wire") wire_well(p, "top", wire_d = 1.0);
            else if (kind == "screw") clamp_hole(p, "top", screw);
        }
    }
}

module everything() {
    for (i = [0 : len(strips) - 1]) strip_coupon(i);
    for (i = [0 : len(bars) - 1]) bar_coupon(i);
    for (i = [0 : len(kinds) - 1]) contact_coupon(i);
}

if (part == "strip_30") strip_coupon(0);
else if (part == "strip_60") strip_coupon(1);
else if (part == "strip_120") strip_coupon(2);
else if (part == "bar_z_15") bar_coupon(0);
else if (part == "bar_z_30") bar_coupon(1);
else if (part == "contact_insert") contact_coupon(0);
else if (part == "contact_pin") contact_coupon(1);
else if (part == "contact_wire") contact_coupon(2);
else if (part == "contact_screw") contact_coupon(3);
else if (part == "contact_bare") contact_coupon(4);
else if (part == "assembly") color("#33363b") everything();
else assert(false, str("unknown part: ", part));
