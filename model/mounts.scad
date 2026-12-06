// Mounts for the things that go inside a print: circuit boards on standoffs, boards slid into rails, snap
// latches, anchors for cable ties.
//
//     use <mounts.scad>
//
// As in fasteners.scad: pos is a point on the surface the mount stands on, face says which way that surface
// looks ("top" (+Z), "bottom", "front" (-Y), "back", "right" (+X), "left", or [rx, ry, rz]), and the mount
// grows out of the surface. spin turns it about that direction. SOLIDS go in the part's union(); CUTTERS (named
// ..._holes) go in its difference().
//
//     board_standoffs(pos, face, "RPI-ZERO", h = 5)                 SOLID   four posts under a known board
//     board_standoff_holes(pos, face, "RPI-ZERO", h = 5)            CUTTER  their screw / insert holes
//     standoff(pos, face, h = 5, size = "M2.5")                     SOLID   one post
//     standoff_hole(pos, face, h = 5, size = "M2.5", kind = "thread")   CUTTER  kind: "thread" (screw straight
//                                                                   into the plastic), "insert" (heat-set)
//     standoff(..., kind = "pin")                                   SOLID   a post with a locating peg, no screw
//     card_rail(pos, face, length = 30, board_t = 1.6)              SOLID   a slotted rail the edge of a board lying flat slides in
//     card_guide(pos, face, length = 20, board_t = 1.6)             SOLID   two ribs a board standing on edge slides between
//     snap_latch(pos, face, h = 6.6, hook = 1.2)                    SOLID   a springy hook that clips over an edge
//     tie_anchor(pos, face, tie = [3.5, 1.6])                       SOLID   a small bridge a cable tie goes under
//
// Points for your own use (model coordinates):
//     board_hole_points(pos, face, "RPI-ZERO", spin, h)     the four hole centres, h above the surface
//     board_size("RPI-ZERO")   board_screw("RPI-ZERO")      [width, depth, thickness] / screw size
//     mount_point(pos, face, [x, y, z], spin)               any point given in the mount's own frame
// A board not in the table: pass holes = [[x, y], ...] (from the board's centre) and size = "M3" instead of a name.
//
// THE BOARD SIZES ARE TYPICAL VALUES. Boards differ between makers and revisions: measure yours, or check the
// maker's drawing. Print the standoff pattern alone as a 1 mm plate first.
use <fasteners.scad>

//       name          width  depth  holes_x  holes_y  off_x  off_y  screw    board_t
BOARD_TABLE = [
        ["RPI-ZERO",   65,    30,    58,      23,      0,     0,     "M2.5",  1.6],
        ["RPI-B",      85,    56,    58,      49,      -10,   0,     "M2.5",  1.6],     // the full-size Raspberry Pi pattern
        ["PICO",       51,    21,    47,      11.4,    0,     0,     "M2",    1.0],
        ["PCA9685",    62.5,  25.4,  56,      19,      0,     0,     "M2.5",  1.6],     // 16-channel servo driver breakout
        ["PERF-5x7",   70,    50,    66,      46,      0,     0,     "M2",    1.6],     // 5 x 7 cm prototyping board
];
// holes_x / holes_y: spacing of the four mounting holes.  off_x / off_y: centre of the hole pattern, from the
// centre of the board.

function board_row(name) =
    let (i = search([name], BOARD_TABLE)[0])
    assert(is_num(i), str("mounts: unknown board ", name, " (pass holes = [[x, y], ...] and size instead)"))
    BOARD_TABLE[i];
function board_size(name)  = [board_row(name)[1], board_row(name)[2], board_row(name)[8]];
function board_screw(name) = board_row(name)[7];
function board_holes(name) =
    let (r = board_row(name)) [for (sx = [-1, 1], sy = [-1, 1]) [r[5] + sx * r[3] / 2, r[6] + sy * r[4] / 2]];

function _mrx(a) = [[1, 0, 0], [0, cos(a), -sin(a)], [0, sin(a), cos(a)]];
function _mry(a) = [[cos(a), 0, sin(a)], [0, 1, 0], [-sin(a), 0, cos(a)]];
function _mrz(a) = [[cos(a), -sin(a), 0], [sin(a), cos(a), 0], [0, 0, 1]];
function mount_point(pos, face = "top", local = [0, 0, 0], spin = 0) =
    let (r = fastener_rotation(face)) pos + _mrz(r.z) * _mry(r.y) * _mrx(r.x) * _mrz(spin) * local;
function board_hole_points(pos, face = "top", board = undef, spin = 0, h = 0, holes = undef) =
    [for (p = is_undef(holes) ? board_holes(board) : holes) mount_point(pos, face, [p.x, p.y, h], spin)];

function standoff_d(size, kind = "thread", wall = 1.6) =
    (kind == "insert" ? insert_d(size) : kind == "pin" ? screw_clear(size) : screw_thread(size)) + 2 * wall;

// ---------------------------------------------------------------- standoffs

// One post, h high. kind "thread" or "insert": plain top, cut its hole with standoff_hole. kind "pin": a peg on
// top that goes through the board's hole (the board is then held down by something else: a latch, a lid).
// base adds a wider foot (a fillet of sorts) so the post does not snap off.
module standoff(pos, face = "top", h = 5, size = "M2.5", kind = "thread", wall = 1.6, base = 1.2, peg = 2.5, spin = 0) {
    d = standoff_d(size, kind, wall);
    fastener_place(pos, face, spin) {
        cylinder(d = d, h = h);
        if (base > 0) cylinder(d1 = d + 2 * base, d2 = d, h = min(base, h));
        if (kind == "pin") translate([0, 0, h]) cylinder(d1 = screw_thread(size) + 0.3, d2 = screw_thread(size) - 0.2, h = peg);
    }
}

// The hole in a standoff's top. depth: how far down it goes (default: the whole post, less 0.6).
module standoff_hole(pos, face = "top", h = 5, size = "M2.5", kind = "thread", depth = undef, fit = 0) {
    top = mount_point(pos, face, [0, 0, h]);
    if (kind == "insert") insert_hole(top, face, size, fit = fit);
    else if (kind == "thread") screw_hole(top, face, size, length = is_undef(depth) ? max(h - 0.6, 2) : depth, kind = "thread", fit = fit);
}

// The posts under a board: its centre is over pos, its long side along the face's x (turn with spin).
module board_standoffs(pos, face = "top", board = undef, h = 5, kind = "thread", spin = 0, holes = undef, size = undef, wall = 1.6, base = 1.2) {
    s = is_undef(size) ? board_screw(board) : size;
    for (p = is_undef(holes) ? board_holes(board) : holes)
        standoff(mount_point(pos, face, [p.x, p.y, 0], spin), face, h, s, kind, wall, base);
}
module board_standoff_holes(pos, face = "top", board = undef, h = 5, kind = "thread", spin = 0, holes = undef, size = undef, fit = 0) {
    s = is_undef(size) ? board_screw(board) : size;
    for (p = is_undef(holes) ? board_holes(board) : holes)
        standoff_hole(mount_point(pos, face, [p.x, p.y, 0], spin), face, h, s, kind, fit = fit);
}

// The board itself as a plain slab, for a "kind": "bought" part that shows where it sits and what it needs
// kept clear. parts: extra height above the board for its components (drawn as a block inset by `inset`).
module board_blank(pos, face = "top", board = undef, h = 5, spin = 0, size = undef, parts = 0, inset = 2) {
    b = is_undef(size) ? board_size(board) : size;
    r = is_undef(size) ? board_row(board) : undef;
    hole_d = is_undef(size) ? screw_clear(board_screw(board)) : 0;
    translate(mount_point(pos, face, [0, 0, h], spin)) rotate(fastener_rotation(face)) rotate(spin) {
        difference() {
            translate([-b.x / 2, -b.y / 2, 0]) cube([b.x, b.y, b.z]);
            if (!is_undef(r)) for (p = board_holes(board)) translate([p.x, p.y, -1]) cylinder(d = hole_d, h = b.z + 2, $fn = 16);
        }
        if (parts > 0) translate([-b.x / 2 + inset, -b.y / 2 + inset, b.z]) cube([b.x - 2 * inset, b.y - 2 * inset, parts]);
    }
}

// ---------------------------------------------------------------- rails and latches

// Two ribs standing out of the surface with a slot between them, running along the face's x: a board standing
// on its edge slides down the slot. Use one on each of two facing walls. depth: how far the ribs stand out
// (how much of the board's edge they hold).
module card_guide(pos, face = "top", length = 20, board_t = 1.6, depth = 3, wall = 1.6, fit = 0.4, spin = 0) {
    slot = board_t + fit;
    fastener_place(pos, face, spin) for (s = [-1, 1])
        translate([-length / 2, s * (slot + wall) / 2 - wall / 2, 0]) cube([length, wall, depth]);
}

// A rail with a slot along the face's x: a board's edge slides into it. Use two, facing each other, the board's
// width apart (pos is on the slot's centre line at the board's edge; the slot opens toward the face's +y).
//   lift: height of the slot's lower lip above the surface.  grip: how far the board's edge goes in.
module card_rail(pos, face = "top", length = 30, board_t = 1.6, lift = 3, grip = 1.5, wall = 1.6, fit = 0.3, spin = 0) {
    slot = board_t + fit;
    fastener_place(pos, face, spin) difference() {
        translate([-length / 2, -wall, 0]) cube([length, wall + grip, lift + slot + wall]);
        translate([-length / 2 - 1, -fit / 2, lift]) cube([length + 2, grip + 1, slot]);
        // a lead-in at each end of the slot so the board finds its way
        for (s = [-1, 1]) translate([s * length / 2, 0, lift + slot / 2]) rotate([0, 45, 0]) cube([slot * 1.2, 2 * (grip + 1), slot * 1.2], center = true);
    }
}

// A springy upright with a hook at the top that snaps over the edge of a board or a lid. pos is where the
// upright's inner face meets the surface; the hook points toward the face's +y; h is the height of the hook's
// underside (board top above the surface, plus a little). Prints upright; the arm bends along its thin side.
//   arm = [width, thickness].  hook: how far the hook reaches over the edge.
module snap_latch(pos, face = "top", h = 6.6, hook = 1.2, arm = [6, 1.6], spin = 0) {
    fastener_place(pos, face, spin) translate([-arm.x / 2, 0, 0]) rotate([90, 0, 90]) linear_extrude(arm.x)
        polygon([[-arm.y, 0], [0, 0], [0, h], [hook, h], [0, h + 1.5 * hook + 0.6], [-arm.y, h + 1.5 * hook + 0.6]]);
}

// A low bridge to tie a wire bundle to: the wires lie across the top of the bridge (along the face's x), the
// cable tie goes under it and round them. tie = [width, thickness] of the tie.
module tie_anchor(pos, face = "top", tie = [3.5, 1.6], wall = 1.6, spin = 0) {
    gap = [tie.x + 1, tie.y + 0.8];                          // opening under the bridge: along y, and up
    fastener_place(pos, face, spin) difference() {
        translate([-wall * 1.5, -gap.x / 2 - wall, 0]) cube([wall * 3, gap.x + 2 * wall, gap.y + wall]);
        translate([-wall * 1.5 - 1, -gap.x / 2, -0.01]) cube([wall * 3 + 2, gap.x, gap.y + 0.01]);
    }
}
