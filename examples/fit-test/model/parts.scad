// Fit test: a gauge plate and a plug, to find the clearances your printer and filament really need before a
// long print. The plate has a row of round holes and a row of square slots, each a little bigger than the last;
// the plug has a round end and a square end of the nominal size. Whichever hole the plug just pushes into is
// your press fit; the one it slides and turns in is your running fit. Put those numbers in your model's
// spec.scad (pin_fit, slide_fit, and so on).
// A third row tests the holes screws and heat-set inserts go into, straight from fasteners.scad.
// Units mm. Print the plate flat, as it lies; print the plug lying down (the way most pins print).
use <../../../model/fasteners.scad>       // in your own project: use <fasteners.scad>
use <../../../model/art.scad>

part = "assembly";      // assembly | gauge | plug

nominal    = 6;                                     // size of the plug: round diameter and square side
clearances = [0, 0.1, 0.2, 0.3, 0.4, 0.5];          // added to the hole, on the diameter / across the slot
pitch      = 13;                                    // spacing of the test holes
plate_t    = 5;
margin     = 8;
label_size = 3.5;
label_deep = 0.4;
screw      = "M3";                                  // the fastener row: thread hole, clearance hole, insert hole
plug_len   = 30;
grip       = [12, 10];                              // flat grip in the middle of the plug: width, length

$fa = 4;
$fs = 0.3;

n       = len(clearances);
plate   = [(n - 1) * pitch + 2 * margin + nominal, 3 * pitch + 2 * margin, plate_t];
row_y   = [pitch, 0, -pitch];                       // round, square, fasteners
hole_x  = [for (i = [0 : n - 1]) (i - (n - 1) / 2) * pitch];

module gauge() {
    difference() {
        translate([-plate.x / 2, -plate.y / 2, 0]) cube(plate);
        for (i = [0 : n - 1]) {
            d = nominal + clearances[i];
            translate([hole_x[i], row_y[0], -1]) cylinder(d = d, h = plate_t + 2);
            translate([hole_x[i] - d / 2, row_y[1] - d / 2, -1]) cube([d, d, plate_t + 2]);
            art_cut([hole_x[i], row_y[0] + nominal / 2 + label_size / 2 + 1.2, plate_t], "top", label_deep)
                art_text2d(str(clearances[i]), size = label_size);
        }
        // fasteners: a screw driven into plastic, a clearance hole, a heat-set insert, each as the library cuts it
        screw_hole([hole_x[0], row_y[2], plate_t], "top", screw, length = plate_t + 1, kind = "thread");
        screw_hole([hole_x[1], row_y[2], plate_t], "top", screw, length = plate_t + 1, kind = "close");
        screw_hole([hole_x[2], row_y[2], plate_t], "top", screw, length = plate_t + 1);
        screw_hole([hole_x[3], row_y[2], plate_t], "top", screw, length = plate_t + 1, head = "countersunk");
        insert_hole([hole_x[4], row_y[2], plate_t], "top", screw, extra = 0);
        nut_trap([hole_x[5], row_y[2], plate_t], "top", screw);
    }
}

// The plug, shown with its round end in the loosest round hole, its grip resting on the plate.
// Round end down, square end up, a flat grip between.
module plug() {
    half = plug_len / 2;
    translate([hole_x[n - 1], row_y[0], plate_t - (half - grip.y / 2)]) {
        cylinder(d = nominal, h = half);
        translate([-nominal / 2, -nominal / 2, half]) cube([nominal, nominal, half]);
        translate([-grip.x / 2, -nominal / 2, half - grip.y / 2]) cube([grip.x, nominal, grip.y]);
    }
}

if (part == "gauge") gauge();
else if (part == "plug") plug();
else if (part == "assembly") {
    color("#c9ced6") gauge();
    color("#e0a23a") plug();
}
else assert(false, str("unknown part: ", part));
