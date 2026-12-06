// Printed electrics: conductors in conductive filament, and the ways to join real wires, pins and parts to them.
// Low voltage only (batteries, USB, logic). Conductive filament is a resistor, not a wire: `python -m studio.circuits`
// works out what each trace will really do. Design rules: docs/patterns/printed-circuits.md. Skill: `circuits`.
//
//     use <electrics.scad>
//
// CONDUCTORS are solids. Draw all of them in one module, make that module a part of its own printed in a
// conductive filament ("print_with" its host), and subtract the same module from the host so they fit exactly:
//
//     module conductors() { trace([a, b, c], w = 3, h = 2); pad(c, d = 6, h = 4); touch_pad(p, "top", d = 14); }
//     module body()   { difference() { shell(); conductors(); cutters(); } }
//     module traces() { difference() { conductors(); cutters(); } }
//
//     trace(points, w, h)                 a flat strip along a list of points (its centre line), w wide, h high
//     pad(pos, d, h)                      a round island: for a terminal, a pin, an LED leg
//     terminal_pad(pos, face, "M3")       the island a heat-set insert sits in (a screw terminal)
//     touch_pad(pos, face, d, cover)      a disc just under the surface, for capacitive touch
//
// CONNECTIONS are cutters (subtract them from the host AND from the conductors). pos is a point on the surface,
// face the way that surface looks, as in art.scad and fasteners.scad:
//
//     terminal_hole(pos, face, "M3")      heat-set insert as a screw terminal (ring crimp or bare wire under a screw)
//     clamp_hole(pos, face, "M3")         screw straight into the conductor, clamping a wire under a washer
//     pin_well(pos, face)                 a header pin pushed in hot ("heat-staked")
//     pin_row(pos, face, n, pitch)        a row of them: a pin header for Dupont, JST or Molex plugs
//     wire_well(pos, face, wire_d)        a stripped, tinned wire end pushed in hot
//     led_seat(pos, face, d, leg_span)    a through-hole LED: body recess and a well per leg
//     header_pocket(pos, face, n, type)   recess for a bought pin header's plastic body (its tails go on into pin wells)
//
// HOUSINGS AND REAL WIRE:
//     plug_shroud(pos, face, n, type)     solid: a wall round a pin row that guides a standard plug on
//     wire_channel(points, d)             cutter: a tunnel or groove for real wire (anything that carries real current)
//     tie_slot(pos, face, spin)           cutter: two slots for a cable tie across a wire, as strain relief
//
// Where things are, for pads and for the manifest's nets (all in model coordinates):
//     pin_points(pos, face, n, pitch, spin, depth)      the centre of each pin's well
//     led_leg_points(pos, face, leg_span, spin, depth)  the two leg wells: [anode side, cathode side] by your choice
//     electric_point(pos, face, [x, y, z], spin)        any point given in the face's own frame (z out of the surface)
//
// Connector types: "DUPONT" (2.54 mm pin header), "JST-XH" (2.5), "JST-PH" (2.0), "MOLEX-KK" (2.54).
// THEIR SIZES HERE ARE TYPICAL VALUES, NOT TAKEN FROM A DATA SHEET: measure your connector, and pass your own
// numbers (pitch =, size =) where they differ. Fine pitches leave very little plain plastic between two
// conductors: start with 2.54 mm.
use <fasteners.scad>

//                 type        pitch  header body: + length, depth   plug body: + length, depth
CONNECTOR_TABLE = [["DUPONT",   2.54,  2.54, 2.54,                     2.54, 2.54],
                   ["JST-XH",   2.5,   4.9,  5.75,                     4.9,  5.75],
                   ["JST-PH",   2.0,   3.9,  4.5,                      3.9,  4.5],
                   ["MOLEX-KK", 2.54,  2.54, 5.8,                      2.54, 5.8]];
// length of a body = (n - 1) * pitch + the "+ length" figure.

function connector_row(type) =
    let (i = search([type], CONNECTOR_TABLE)[0])
    assert(is_num(i), str("electrics: unknown connector ", type, " (use DUPONT, JST-XH, JST-PH, MOLEX-KK)"))
    CONNECTOR_TABLE[i];
function connector_pitch(type) = connector_row(type)[1];
function header_body(type, n) = [(n - 1) * connector_row(type)[1] + connector_row(type)[2], connector_row(type)[3]];
function plug_body(type, n)   = [(n - 1) * connector_row(type)[1] + connector_row(type)[4], connector_row(type)[5]];

function _rx(a) = [[1, 0, 0], [0, cos(a), -sin(a)], [0, sin(a), cos(a)]];
function _ry(a) = [[cos(a), 0, sin(a)], [0, 1, 0], [-sin(a), 0, cos(a)]];
function _rz(a) = [[cos(a), -sin(a), 0], [sin(a), cos(a), 0], [0, 0, 1]];

// A point given in a face's own frame (x, y in the surface, z out of it), as a model coordinate.
function electric_point(pos, face = "top", local = [0, 0, 0], spin = 0) =
    let (r = fastener_rotation(face)) pos + _rz(r.z) * _ry(r.y) * _rx(r.x) * _rz(spin) * local;

function pin_points(pos, face = "top", n = 2, pitch = 2.54, spin = 0, depth = 2.5) =
    [for (i = [0 : n - 1]) electric_point(pos, face, [(i - (n - 1) / 2) * pitch, 0, -depth], spin)];

function led_leg_points(pos, face = "top", leg_span = 2.54, spin = 0, depth = 5) =
    [for (s = [-1, 1]) electric_point(pos, face, [s * leg_span / 2, 0, -depth], spin)];

// ---------------------------------------------------------------- conductors (solids)

// A flat conductor along `points` (its centre line): w wide, h high, lying in the print's layers.
// Resistance falls with width and height and rises with length: keep it short and fat where current matters.
module trace(points, w = 3, h = 2) {
    for (i = [0 : len(points) - 2]) hull() {
        translate(points[i]) cylinder(d = w, h = h, center = true);
        translate(points[i + 1]) cylinder(d = w, h = h, center = true);
    }
}

// A round island of conductor centred on pos.
module pad(pos, d = 6, h = 2) {
    translate(pos) cylinder(d = d, h = h, center = true);
}

// The island a heat-set insert is pressed into, reaching `depth` in from the surface. Cut terminal_hole in it.
module terminal_pad(pos, face = "top", size = "M3", depth = undef, wall = 2.5) {
    dp = is_undef(depth) ? insert_l(size) + 1 : depth;
    fastener_place(pos, face) translate([0, 0, -dp]) cylinder(d = insert_d(size) + 2 * wall, h = dp);
}

// A disc for capacitive touch, `cover` below the surface (plain plastic over it: 0.6 to 2 mm), h thick.
module touch_pad(pos, face = "top", d = 14, cover = 1, h = 1.2) {
    fastener_place(pos, face) translate([0, 0, -cover - h]) cylinder(d = d, h = h);
}

// ---------------------------------------------------------------- connections (cutters)

// A heat-set insert in a conductor: the metal is melted into the conductive plastic, and a screw holds the wire.
module terminal_hole(pos, face = "top", size = "M3", extra = 1, d = undef, l = undef) {
    insert_hole(pos, face, size, extra = extra, d = d, l = l);
}

// A screw driven straight into the conductor, squeezing a wire or ring terminal against it.
module clamp_hole(pos, face = "top", size = "M3", depth = 6) {
    screw_hole(pos, face, size, length = depth, kind = "thread");
}

// A well for a pin pushed in with a hot iron. d is a little under the pin (0.64 mm square header pin: 0.8).
module pin_well(pos, face = "top", d = 0.8, depth = 5) {
    fastener_place(pos, face) translate([0, 0, -depth]) cylinder(d = d, h = depth + 1, $fn = 12);
}

// A row of pin wells, centred on pos, running along the face's x direction (turn it with spin).
module pin_row(pos, face = "top", n = 2, pitch = 2.54, spin = 0, d = 0.8, depth = 5) {
    for (i = [0 : n - 1]) pin_well(electric_point(pos, face, [(i - (n - 1) / 2) * pitch, 0, 0], spin), face, d, depth);
}

// A well for a stripped wire end pushed in hot: slightly smaller than the wire, so the plastic grips it.
module wire_well(pos, face = "top", wire_d = 1.0, depth = 6) {
    fastener_place(pos, face) translate([0, 0, -depth]) cylinder(d = max(0.5, wire_d - 0.1), h = depth + 1, $fn = 12);
}

// A through-hole LED: a recess its body sits in and a well for each leg. Spread the legs (leg_span) so the
// two conductors they enter can be kept well apart; 2.54 is the spacing they come with.
module led_seat(pos, face = "top", d = 5, depth = 3, leg_span = 2.54, leg_d = 0.8, leg_depth = 9, spin = 0) {
    fastener_place(pos, face, spin) {
        translate([0, 0, -depth]) cylinder(d = d + 0.3, h = depth + 1);
        for (s = [-1, 1]) translate([s * leg_span / 2, 0, -leg_depth]) cylinder(d = leg_d, h = leg_depth, $fn = 12);
        // a groove from the body to each leg well, for legs bent outward
        if (leg_span > d) translate([-leg_span / 2, -leg_d / 2, -depth - leg_d]) cube([leg_span, leg_d, leg_d + 0.01]);
    }
}

// The recess a bought pin header's plastic body drops into (its pin tails go on down into pin_row wells).
module header_pocket(pos, face = "top", n = 2, type = "DUPONT", spin = 0, depth = 2, size = undef, fit = 0.3) {
    b = is_undef(size) ? header_body(type, n) : size;
    fastener_place(pos, face, spin) translate([-(b.x + fit) / 2, -(b.y + fit) / 2, -depth]) cube([b.x + fit, b.y + fit, depth + 1]);
}

// ---------------------------------------------------------------- housings and real wire

// A wall standing on the surface round a pin row, shaped to guide a standard plug onto the pins (a solid).
module plug_shroud(pos, face = "top", n = 2, type = "DUPONT", spin = 0, height = 6, wall = 1.2, size = undef, fit = 0.4) {
    b = is_undef(size) ? plug_body(type, n) : size;
    fastener_place(pos, face, spin) difference() {
        translate([-(b.x + fit) / 2 - wall, -(b.y + fit) / 2 - wall, 0]) cube([b.x + fit + 2 * wall, b.y + fit + 2 * wall, height]);
        translate([-(b.x + fit) / 2, -(b.y + fit) / 2, -0.01]) cube([b.x + fit, b.y + fit, height + 1]);
    }
}

// A round tunnel (or, along a surface, a groove) for real wire, through a list of points. d: wire plus 0.5 or more.
module wire_channel(points, d = 2) {
    for (i = [0 : len(points) - 2]) hull() {
        translate(points[i]) sphere(d = d, $fn = 16);
        translate(points[i + 1]) sphere(d = d, $fn = 16);
    }
}

// Two slots joined underneath, for a cable tie that holds a wire down: the wire runs through pos along the
// face's y direction (turn with spin); the tie crosses it. tie = [width, thickness] of the tie.
module tie_slot(pos, face = "top", spin = 0, tie = [3.5, 1.6], span = 6, depth = 3.5) {
    fastener_place(pos, face, spin) {
        for (s = [-1, 1]) translate([s * span / 2 - tie.y / 2, -tie.x / 2, -depth]) cube([tie.y, tie.x, depth + 1]);
        translate([-span / 2 - tie.y / 2, -tie.x / 2, -depth]) cube([span + tie.y, tie.x, tie.y]);
    }
}
