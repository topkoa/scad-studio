// Seals: keeping water and dust out of a joint between two printed parts.
// Template-owned library: `use <seals.scad>` from your parts file. Recipe and reasons: docs/patterns/seals.md.
// Units mm. Typical values throughout: print a short test before a long print (fit-test skill).
//
// A seal is a soft thing squeezed between two hard faces by a known amount. Three kinds here:
//
//   an O-ring or O-ring cord, bought, lying in a groove (a "gland")
//   a bead of flexible filament (TPU) printed into a groove in one part, pressed on by the other
//   a flat gasket, printed in flexible filament or cut from sheet
//
// and a grommet for a cable through a wall.
//
// THE SEAL LINE. Every seal that runs round an opening is described by its centreline: a rectangle `size` = [x, y]
// with corners rounded to radius `r`, centred on the origin, in the plane Z = 0. A circle of diameter d is
// size = [d, d], r = d / 2. The sealing face is Z = 0 and the part that holds the seal is below it. For the
// underside of a lid, wrap the call in mirror([0, 0, 1]) and translate it to the face.
//
//     seal_band(size, r, w, h)                     SOLID  a band w wide and h high along the line, from Z = 0 up
//     seal_length(size, r)                         the line's length: what to cut a cord to
//
// O-RINGS. cs is the cord's thickness (cross-section).
//
//     oring_groove(size, r, cs, squeeze = 0.2)     CUTTER the groove, down from Z = 0. In difference()
//     oring_cord(size, r, cs, squeeze = 0.2)       SOLID  the ring lying in that groove, round, not yet squeezed:
//                                                  a bought part. It stands proud of Z = 0 by cs x squeeze
//     oring_groove_radial(d, cs, squeeze = 0.15, inside = false)
//                                                  CUTTER a groove round a plug of diameter d (or, inside = true, in
//                                                  the wall of a bore of diameter d), centred on Z = 0, axis Z
//     oring_gland_depth(cs, squeeze)               the groove's depth: cs x (1 - squeeze)
//     oring_gland_width(cs, squeeze, fill = 0.8)   its width: room for the squeezed ring, 80 % full
//     oring_id(size, r, cs)                        inside diameter of the stock ring that lies along the line
//
// A BEAD OF FLEXIBLE FILAMENT, printed into the part ("print_with" in the manifest, its own filament).
//
//     seal_groove(size, r, w = 3, depth = 2)       CUTTER the groove the bead fills, down from Z = 0
//     seal_bead(size, r, w = 3, depth = 2, proud = 0)   SOLID the bead: fills the groove and stands proud by `proud`
//     seal_tongue(size, r, w = 1.2, h = 0.5)       SOLID  a ridge on the OTHER part's face (its face at Z = 0, the
//                                                  ridge standing up from it) that presses into the bead
//     seal_squeeze(depth, proud = 0, tongue = 0, gap = 0)   how much the bead is squeezed, as a fraction, when the
//                                                  two hard faces are `gap` apart
//
// A FLAT GASKET, a part of its own in flexible filament.
//
//     gasket_flat(size, r, w, t)                   SOLID  a band w wide and t thick, from Z = 0 up. Cut screw holes
//                                                  in it with difference()
//
//     seal_check(what, squeeze, lo = 0.1, hi = 0.3)   stops the build when the squeeze is outside what seals
//
// A CABLE THROUGH A WALL.
//
//     grommet(cable_d, panel, wall = 1.6, flange = 2, lip = 1.6, grip = 0.1)
//                                                  SOLID  a flexible bush, axis Z, the panel's middle at Z = 0. Its
//                                                  hole is smaller than the cable by `grip`, as a fraction
//     grommet_hole_d(cable_d, wall = 1.6)          the hole to make in the panel for it
//
// What a seal needs that this file cannot give: hard stops that set the squeeze (faces that meet, not screw
// torque), screws OUTSIDE the seal line and close enough together that the lid does not bow, and walls that do
// not leak themselves. See the pattern card.

function seal_length(size, r) = 2 * (size.x - 2 * r) + 2 * (size.y - 2 * r) + 2 * PI * r;

module _seal_outline(size, r, grow) {
    assert(r + grow > 0, str("seals: a corner radius of ", r, " mm is too tight for a band ", -2 * grow, " mm wide"));
    assert(size.x >= 2 * r - 0.001 && size.y >= 2 * r - 0.001, str("seals: size ", size, " is smaller than its own corners (r = ", r, ")"));
    hull() for (sx = [-1, 1], sy = [-1, 1]) translate([sx * (size.x / 2 - r), sy * (size.y / 2 - r)]) circle(r = r + grow, $fn = 64);
}

module seal_band(size, r, w, h) {
    linear_extrude(h) difference() {
        _seal_outline(size, r, w / 2);
        _seal_outline(size, r, -w / 2);
    }
}

// ---------------------------------------------------------------- O-rings

function oring_gland_depth(cs, squeeze = 0.2) = cs * (1 - squeeze);
function oring_gland_width(cs, squeeze = 0.2, fill = 0.8) = PI * cs * cs / 4 / (oring_gland_depth(cs, squeeze) * fill);
function oring_id(size, r, cs) = seal_length(size, r) / PI - cs;

module oring_groove(size, r, cs, squeeze = 0.2, fill = 0.8) {
    depth = oring_gland_depth(cs, squeeze);
    translate([0, 0, -depth]) seal_band(size, r, oring_gland_width(cs, squeeze, fill), depth + 0.01);
}

module oring_cord(size, r, cs, squeeze = 0.2) {
    assert(r > cs / 2, str("oring_cord: a ", cs, " mm cord cannot turn a corner of radius ", r, " mm"));
    lx = size.x - 2 * r;
    ly = size.y - 2 * r;
    translate([0, 0, cs / 2 - oring_gland_depth(cs, squeeze)]) {
        for (sx = [-1, 1], sy = [-1, 1]) translate([sx * lx / 2, sy * ly / 2])
            rotate([0, 0, sx > 0 ? (sy > 0 ? 0 : 270) : (sy > 0 ? 90 : 180)])
            rotate_extrude(angle = 90, $fn = 64) translate([r, 0]) circle(d = cs, $fn = 24);
        // straight runs with the very same section as the corners, so the pieces meet point for point
        if (lx > 0) for (sy = [-1, 1]) translate([0, sy * size.y / 2, 0]) rotate([90, 0, 90]) linear_extrude(lx, center = true) circle(d = cs, $fn = 24);
        if (ly > 0) for (sx = [-1, 1]) translate([sx * size.x / 2, 0, 0]) rotate([90, 0, 0]) linear_extrude(ly, center = true) circle(d = cs, $fn = 24);
    }
}

module oring_groove_radial(d, cs, squeeze = 0.15, inside = false, fill = 0.8) {
    depth = oring_gland_depth(cs, squeeze);
    width = oring_gland_width(cs, squeeze, fill);
    rotate_extrude($fn = 96) translate([inside ? d / 2 - 0.01 : d / 2 - depth, -width / 2]) square([depth + 0.01, width]);
}

// ---------------------------------------------------------------- a printed bead, and the ridge that presses on it

function seal_squeeze(depth, proud = 0, tongue = 0, gap = 0) = (proud + tongue - gap) / (depth + proud);

module seal_groove(size, r, w = 3, depth = 2) {
    translate([0, 0, -depth]) seal_band(size, r, w, depth + 0.01);
}

module seal_bead(size, r, w = 3, depth = 2, proud = 0) {
    translate([0, 0, -depth]) seal_band(size, r, w, depth + proud);
}

module seal_tongue(size, r, w = 1.2, h = 0.5) {
    translate([0, 0, -0.01]) seal_band(size, r, w, h + 0.01);
}

module gasket_flat(size, r, w, t) {
    seal_band(size, r, w, t);
}

module seal_check(what, squeeze, lo = 0.1, hi = 0.3) {
    assert(squeeze >= lo, str(what, ": squeezed ", round(squeeze * 100), " %, under ", round(lo * 100), " %: it will not seal. More squeeze: a taller ridge, a shallower groove, a thicker cord"));
    assert(squeeze <= hi, str(what, ": squeezed ", round(squeeze * 100), " %, over ", round(hi * 100), " %: the screws will not close it, or the lid will bow. Less squeeze"));
}

// ---------------------------------------------------------------- a cable through a wall

function grommet_hole_d(cable_d, wall = 1.6) = cable_d + 2 * wall;

module grommet(cable_d, panel, wall = 1.6, flange = 2, lip = 1.6, grip = 0.1) {
    hole = grommet_hole_d(cable_d, wall);
    difference() {
        union() {
            translate([0, 0, -panel / 2 - lip]) cylinder(d = hole + 2 * flange, h = lip, $fn = 64);       // the flange that stays outside
            translate([0, 0, -panel / 2 - 0.01]) cylinder(d = hole, h = panel + 0.02, $fn = 64);          // the neck, in the panel
            translate([0, 0, panel / 2]) cylinder(d1 = hole, d2 = hole + 2 * flange, h = flange, $fn = 64);   // the barb pushed through:
            translate([0, 0, panel / 2 + flange - 0.01]) cylinder(d = hole + 2 * flange, h = lip, $fn = 64);  // sloped underneath, so it prints
        }
        cylinder(d = cable_d * (1 - grip), h = 2 * (panel + flange + lip) + 2, center = true, $fn = 48);
    }
}
