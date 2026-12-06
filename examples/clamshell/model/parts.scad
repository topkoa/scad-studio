// Clamshell: two shallow trays joined by a living hinge, printed flat in one piece, that fold shut into a box.
// Shows flexures.scad. Units mm. Front faces -Y, top is +Z. Modelled as printed: open and flat on the bed.

use <../../../model/flexures.scad>        // in your own project: use <flexures.scad>

part = "assembly";      // assembly | half_a | strip | half_b

tray     = [40, 30];    // outside of each tray, x by y
depth    = 6;           // how deep each tray is: the closed box is twice this
wall     = 1.6;
floor_t  = 1.2;
strip_t  = 0.4;         // two layers. The strip lies on the bed
gap      = living_hinge_gap(depth, strip_t);       // between the trays: wide enough to fold flat shut
hinge_len = tray.y - 8;                             // the strip stops short of the corners

// joint variables (the manifest's joints), so the assembly preview and studio.render --set can pose the model
fold = 0;
fold_a = fold / 2;
fold_b = fold / 2;

hinge_at = [0, 0, 0];                               // middle of the gap, on the bed
pivots = living_hinge_pivots(hinge_at, gap, strip_t);
studio_values = [["pivot_a", pivots[0]], ["pivot_b", pivots[1]]];
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

module tray_at(x0) {                                // one tray, its inner edge at x0, growing away from the hinge
    sx = x0 < 0 ? -1 : 1;
    translate([sx > 0 ? x0 : x0 - tray.x, -tray.y / 2, 0]) difference() {
        cube([tray.x, tray.y, depth]);
        translate([wall, wall, floor_t]) cube([tray.x - 2 * wall, tray.y - 2 * wall, depth]);
    }
}

module half_a() { tray_at(-gap / 2); }
module half_b() { tray_at(gap / 2); }
module strip()  { living_hinge(hinge_at, length = hinge_len, gap = gap, t = strip_t); }

module about(p, a) { translate(p) rotate(a = a, v = [0, -1, 0]) translate(-p) children(); }

if (part == "half_a") half_a();
else if (part == "strip") strip();
else if (part == "half_b") half_b();
else if (part == "assembly") {
    color("#6ea8d8") half_a();
    about(pivots[0], fold_a) { color("#33363b") strip(); about(pivots[1], fold_b) color("#6ea8d8") half_b(); }
}
else assert(false, str("unknown part: ", part));
