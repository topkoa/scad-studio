// Control box: an open tray that holds two circuit boards and their wiring.
// A controller board lies on four standoffs; a driver board stands on edge between card guides; a tie anchor
// holds the lead between them; the power lead leaves through a notch in the wall.
// Shows model/mounts.scad, the manifest's cables and insertion paths, python -m studio.wiring and studio.space.
// Units mm. Front faces -Y, top is +Z.
use <../../../model/mounts.scad>          // in your own project: use <mounts.scad>
use <../../../model/fasteners.scad>

part = "assembly";      // assembly | tray | controller | driver

box       = [100, 60, 30];      // outer size of the tray
wall      = 2;
floor_t   = 2;
board     = "PICO";             // the controller: a board mounts.scad knows
board_at  = [-20, 0];           // its centre
board_h   = 5;                  // standoff height
board_parts = 2;                // height of the components on it
board_inset = 6;                // the components keep this far from the board's edge, clear of the screws
driver    = [1.6, 44, 22];      // the driver board, standing on edge: thickness, width, height
driver_x  = 28;                 // where it stands
guide_len = 16;                 // card guides: how tall
guide_out = 3;                  // how far they stand out of the wall
guide_fit = 0.4;
lead_d    = 3;                  // signal lead between the boards
power_d   = 4;                  // power lead out of the box
notch     = [power_d + 1, 12];  // the notch it leaves through: width, depth down from the rim
notch_y   = 10;
tie_at    = [8, -14];           // tie anchor under the signal lead
tie       = [3.5, 1.6];         // cable tie: width, thickness
tie_wall  = 1.6;
driver_out = 30;                // how far the driver board is lifted to take it out

$fa = 4;
$fs = 0.3;

inner_y   = box.y - 2 * wall;
floor_top = [board_at.x, board_at.y, floor_t];
screw     = board_screw(board);
screw_l   = 6;
hole_pts  = board_hole_points(floor_top, "top", board, h = board_h + board_size(board).z);     // where each screw head sits
tie_top   = floor_t + tie.y + 0.8 + tie_wall;                                                   // top of the tie anchor's bridge
driver_z  = floor_t;                                                                            // it stands on the floor

// Cable routes: points along each cable's centre line.
lead_path  = [[board_at.x + board_size(board).x / 2 + 2, 0, floor_t + board_h + 3],
              [tie_at.x, tie_at.y, tie_top + lead_d / 2 + 0.3],
              [driver_x - driver.x / 2 - lead_d, tie_at.y, floor_t + 10]];
power_path = [[driver_x + driver.x / 2 + power_d, notch_y, floor_t + 10],
              [box.x / 2 - 8, notch_y, box.z - notch.y + power_d / 2 + 0.5],
              [box.x / 2 + 15, notch_y, box.z - notch.y + power_d / 2 + 0.5]];

// Things to buy that are not modelled: [item, how many, what for, note].
hardware = [
    [str(screw, " x ", screw_l, " self-tapping screw"), 4, "controller board to its standoffs"],
    ["cable tie, 100 mm", 1, "signal lead to the tie anchor"],
];

// Values the manifest refers to as "$name" (model/studio.json).
studio_values = [["board_screws", hole_pts], ["lead_path", lead_path], ["power_path", power_path],
                 ["driver_out", driver_out], ["hardware", hardware]];
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

module tray() {
    difference() {
        union() {
            difference() {
                translate([-box.x / 2, -box.y / 2, 0]) cube(box);
                translate([-box.x / 2 + wall, -box.y / 2 + wall, floor_t]) cube([box.x - 2 * wall, inner_y, box.z]);
            }
            board_standoffs(floor_top, "top", board, h = board_h);
            // card guides on the inner faces of the back and front walls, slots running up and down
            card_guide([driver_x, inner_y / 2, floor_t + guide_len / 2], "front", guide_len, driver.x, guide_out, fit = guide_fit, spin = 90);
            card_guide([driver_x, -inner_y / 2, floor_t + guide_len / 2], "back", guide_len, driver.x, guide_out, fit = guide_fit, spin = 90);
            tie_anchor([tie_at.x, tie_at.y, floor_t], "top", tie, tie_wall);
        }
        board_standoff_holes(floor_top, "top", board, h = board_h);
        translate([box.x / 2 - wall - 1, notch_y - notch.x / 2, box.z - notch.y]) cube([wall + 2, notch.x, notch.y + 1]);      // power lead notch
    }
}

module controller() { board_blank(floor_top, "top", board, h = board_h, parts = board_parts, inset = board_inset); }

module driver() {
    translate([driver_x - driver.x / 2, -inner_y / 2 + guide_fit, driver_z]) cube([driver.x, inner_y - 2 * guide_fit, driver.z]);
}

if (part == "tray") tray();
else if (part == "controller") controller();
else if (part == "driver") driver();
else if (part == "assembly") {
    color("#8fa3b8") tray();
    color("#2e8b57") controller();
    color("#3b5fc0") driver();
    color("#e0a23a") for (c = [[lead_path, lead_d], [power_path, power_d]])        // the cables, for the preview only
        for (i = [0 : len(c[0]) - 2]) hull() { translate(c[0][i]) sphere(d = c[1]); translate(c[0][i + 1]) sphere(d = c[1]); }
}
else assert(false, str("unknown part: ", part));
