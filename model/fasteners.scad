// Holes and pockets for fasteners: screws, heat-set threaded inserts, nuts, magnets.
//
//     use <fasteners.scad>
//
// Every module here is a CUTTER: put it inside the difference() of the part. pos is a point on the surface the
// fastener goes in through; face says which way that surface looks, as in art.scad: "top" (+Z), "bottom" (-Z),
// "front" (-Y), "back" (+Y), "right" (+X), "left" (-X), or a [rx, ry, rz] rotation. The hole runs into the part.
//
//     screw_hole(pos, face, "M3", length = 12)                         plain clearance hole
//     screw_hole(pos, face, "M3", length = 12, head = "socket")        with a counterbore that sinks a cap head
//     screw_hole(pos, face, "M3", length = 12, head = "countersunk")   with a 90 degree countersink
//     screw_hole(pos, face, "M3", length = 8, kind = "thread")         small hole a screw cuts its own thread in
//     insert_hole(pos, face, "M3")                                     pocket for a heat-set threaded insert
//     insert_hole(pos, face, "M3", screw_past = 4)                     ...with room below for a longer screw
//     nut_trap(pos, face, "M3")                                        hexagonal pocket that holds a nut
//     nut_trap(pos, face, "M3", slot = 10, spin = 90)                  ...slid in from the side along a slot
//     magnet_pocket(pos, face, d = 6, h = 2)                           press-fit pocket for a disc magnet
//
// Sizes: "M2", "M2.5", "M3", "M4", "M5", "M6". Numbers for your own use in spec.scad:
//     screw_clear("M3")  screw_head_d("M3")  screw_head_h("M3")  nut_af("M3")  nut_h("M3")
//     insert_d("M3")  insert_l("M3")  insert_boss_d("M3")        (boss = the post an insert sits in)
//
// fit (every module) is added to the diameter. Printed holes come out a little small, more so when printed
// lying on their side: 0 to 0.2 is usual. Print a test piece before a long print.
//
// THE INSERT SIZES ARE TYPICAL, NOT UNIVERSAL. Heat-set inserts differ between makers. Measure yours or read
// the maker's sheet, and pass d = (hole diameter) and l = (insert length) when they differ. See
// docs/patterns/fasteners.md for the design rules (wall round an insert, depth, which face, how to fit them).

//        size    close  clear  thread  head_d  head_h  csk_d  nut_af  nut_h  insert_d  insert_l
FASTENER_TABLE = [
        ["M2",    2.2,   2.4,   1.7,    3.8,    2.0,    4.0,   4.0,    1.6,   3.2,      4.0],
        ["M2.5",  2.7,   2.9,   2.1,    4.5,    2.5,    5.0,   5.0,    2.0,   4.0,      5.7],
        ["M3",    3.2,   3.4,   2.6,    5.5,    3.0,    6.0,   5.5,    2.4,   4.0,      5.7],
        ["M4",    4.3,   4.5,   3.4,    7.0,    4.0,    8.0,   7.0,    3.2,   5.6,      8.1],
        ["M5",    5.3,   5.5,   4.3,    8.5,    5.0,    10.0,  8.0,    4.7,   6.4,      9.5],
        ["M6",    6.4,   6.6,   5.2,    10.0,   6.0,    12.0,  10.0,   5.2,   8.0,      12.7],
];
// close / clear: clearance holes (tight / normal).  thread: hole for a screw driven straight into the plastic.
// head_d / head_h: socket cap head.  csk_d: countersunk head.  nut_af / nut_h: hex nut across flats / thickness.
// insert_d / insert_l: hole diameter and length of a typical tapered brass heat-set insert.

function fastener_row(size) =
    let (i = search([size], FASTENER_TABLE)[0])
    assert(is_num(i), str("fasteners: unknown size ", size, " (use M2, M2.5, M3, M4, M5, M6)"))
    FASTENER_TABLE[i];

function screw_close(size)  = fastener_row(size)[1];
function screw_clear(size)  = fastener_row(size)[2];
function screw_thread(size) = fastener_row(size)[3];
function screw_head_d(size) = fastener_row(size)[4];
function screw_head_h(size) = fastener_row(size)[5];
function screw_csk_d(size)  = fastener_row(size)[6];
function nut_af(size)       = fastener_row(size)[7];
function nut_h(size)        = fastener_row(size)[8];
function insert_d(size)     = fastener_row(size)[9];
function insert_l(size)     = fastener_row(size)[10];
function insert_boss_d(size, wall = 2) = insert_d(size) + 2 * wall;     // outer diameter of the post round an insert

function fastener_rotation(face) =
    face == "top"    ? [0, 0, 0] :
    face == "bottom" ? [180, 0, 0] :
    face == "front"  ? [90, 0, 0] :
    face == "back"   ? [90, 0, 180] :
    face == "right"  ? [90, 0, 90] :
    face == "left"   ? [90, 0, -90] :
    is_list(face)    ? face :
    assert(false, str("fasteners: unknown face ", face));

// Children are drawn with +Z pointing out of the surface at pos, so a hole runs toward -Z.
module fastener_place(pos, face = "top", spin = 0) {
    translate(pos) rotate(fastener_rotation(face)) rotate(spin) children();
}

FASTENER_ABOVE = 1;     // cutters reach this far out of the surface, so the opening is cut clean

// A hole for a screw. length: how deep the hole goes below the surface.
//   kind: "clear" (normal clearance), "close" (tight clearance), "thread" (the screw cuts its own thread)
//   head: "none", "socket" (counterbore), "countersunk" (90 degree cone), "hex" (hexagonal recess for a bolt head)
//   head_depth: how deep the head sits (default: flush)
module screw_hole(pos, face = "top", size = "M3", length = 10, kind = "clear", head = "none", head_depth = undef, fit = 0) {
    d = (kind == "close" ? screw_close(size) : kind == "thread" ? screw_thread(size) : screw_clear(size)) + fit;
    assert(kind == "clear" || kind == "close" || kind == "thread", str("screw_hole: unknown kind ", kind));
    fastener_place(pos, face) {
        translate([0, 0, -length]) cylinder(d = d, h = length + FASTENER_ABOVE);
        if (head == "socket") {
            hd = is_undef(head_depth) ? screw_head_h(size) + 0.2 : head_depth;
            translate([0, 0, -hd]) cylinder(d = screw_head_d(size) + 0.6 + fit, h = hd + FASTENER_ABOVE);
        } else if (head == "countersunk") {
            top = screw_csk_d(size) + 0.4 + fit;
            sink = is_undef(head_depth) ? 0 : head_depth;                   // extra depth below flush
            translate([0, 0, -sink - (top - d) / 2]) cylinder(d1 = d, d2 = top, h = (top - d) / 2);
            translate([0, 0, -sink - 0.01]) cylinder(d = top, h = sink + FASTENER_ABOVE);
        } else if (head == "hex") {
            hd = is_undef(head_depth) ? nut_h(size) + 0.3 : head_depth;
            translate([0, 0, -hd]) cylinder(d = (nut_af(size) + 0.3 + fit) / cos(30), h = hd + FASTENER_ABOVE, $fn = 6);
        } else assert(head == "none", str("screw_hole: unknown head ", head));
    }
}

// A pocket for a heat-set threaded insert, pressed in from this face with a hot iron.
//   extra: depth beyond the insert, where the displaced plastic goes (keep at least 1)
//   screw_past: more depth, at screw clearance, for a screw longer than the insert
//   d, l: your insert's hole diameter and length, when they differ from the table
module insert_hole(pos, face = "top", size = "M3", extra = 1, screw_past = 0, d = undef, l = undef, fit = 0) {
    hole = (is_undef(d) ? insert_d(size) : d) + fit;
    len = is_undef(l) ? insert_l(size) : l;
    lead = 0.5;                                                              // a small funnel that centres the insert
    fastener_place(pos, face) {
        translate([0, 0, -len - extra]) cylinder(d = hole, h = len + extra + FASTENER_ABOVE);
        translate([0, 0, -lead]) cylinder(d1 = hole, d2 = hole + 2 * lead, h = lead);
        translate([0, 0, -0.01]) cylinder(d = hole + 2 * lead, h = FASTENER_ABOVE);
        if (screw_past > 0)
            translate([0, 0, -len - extra - screw_past]) cylinder(d = screw_clear(size), h = screw_past + 0.01);
    }
}

// A hexagonal pocket that stops a nut turning. depth: default the nut's thickness plus a little.
//   slot > 0: the pocket is stretched this far sideways (direction set by spin), to slide the nut in from an edge
module nut_trap(pos, face = "top", size = "M3", depth = undef, slot = 0, spin = 0, fit = 0.3) {
    dp = is_undef(depth) ? nut_h(size) + 0.3 : depth;
    across = (nut_af(size) + fit) / cos(30);
    fastener_place(pos, face, spin) translate([0, 0, -dp]) hull() {
        cylinder(d = across, h = dp + FASTENER_ABOVE, $fn = 6);
        if (slot > 0) translate([slot, 0, 0]) cylinder(d = across, h = dp + FASTENER_ABOVE, $fn = 6);
    }
}

// A pocket for a disc magnet. fit 0.1-0.2 gives a press fit in most prints; add a drop of glue for anything loose.
module magnet_pocket(pos, face = "top", d = 6, h = 2, fit = 0.15, extra = 0.1) {
    fastener_place(pos, face) translate([0, 0, -h - extra]) cylinder(d = d + fit, h = h + extra + FASTENER_ABOVE);
}

// The post an insert sits in (a solid, not a cutter): union() it, then cut insert_hole at its top.
// pos is the centre of its base; it rises along the face's direction by height.
module insert_boss(pos, face = "top", size = "M3", height = 8, wall = 2) {
    fastener_place(pos, face) cylinder(d = insert_boss_d(size, wall), h = height);
}
