// Drive parts: shafts and the holes that grip them, wheels with a separate tyre.
//
//     use <drive.scad>
//
// Shafts. Everything is drawn about the Z axis, from Z = 0 upward; turn it to lie where you need it.
//     shaft_rod(d = 5, length = 30, kind = "d", flat = 4.2)          SOLID   a shaft of that section
//     shaft_hole(d = 5, h = 8, kind = "d", flat = 4.2, fit = 0.15)   CUTTER  the hole that takes it, `fit` bigger all round
//     shaft_of("N20")                                                [d, kind, flat] of a common motor's shaft
// kind: "round"; "d" (one flat: `flat` is the measure from the flat across to the far side); "dd" (two flats
// opposite each other: `flat` is the distance between them); "hex" (d is across the flats).
// A wheel or gear that must turn WITH its shaft needs a section that is not round, or a screw. One that spins
// ON a fixed axle needs a round hole with 0.5 mm or so to spare.
//
// Wheels. Axis Z, standing on Z = 0, `w` wide. d is the diameter over the tyre.
//     wheel_rim(d = 60, w = 16, tyre = 4, shaft = [5, "d", 4.2])     SOLID   the hard part: hub, spokes and a rim with a
//                                                                    raised key round its middle
//     wheel_tyre(d = 60, w = 16, tyre = 4, tread = "blocks")         SOLID   the soft part: a ring with a groove for the
//                                                                    key and a tread. Its own part, in a flexible filament
//     wheel_rim_d(d, tyre)                                           the rim's diameter under the tyre
// tread: "blocks" (staggered lugs), "bars" (lugs straight across), "ribs" (grooves running round), "smooth".
// `tyre` is the thickness of rubber between rim and ground, tread included.
//
// Two ways to make the pair:
//   printed together  a printer with more than one filament prints rim and tyre as one object, fused:
//                     the tyre is "print_with" the rim in the manifest, and fit stays 0.
//   printed apart     the tyre is printed alone and stretched over the rim: give wheel_tyre fit = -0.3 or so
//                     (it is made that much smaller than the rim). studio.check reports a flexible part
//                     squeezed against a hard one as a note, not a clash; leave "print_with" out.
//
// THE MOTOR SHAFT SIZES ARE TYPICAL VALUES. Measure yours. See docs/patterns/wheels.md.

//               name      d     kind     flat
_shaft_table = [["N20",    3.0,  "d",     2.5],      // small geared motor
                ["TT",     5.4,  "dd",    3.7],      // yellow gearbox motor
                ["28BYJ",  5.0,  "dd",    3.0],      // small geared stepper
                ["NEMA17", 5.0,  "d",     4.5],
                ["130",    2.0,  "round", 0]];       // bare toy motor
function shaft_of(name) =
    let (rows = [for (r = _shaft_table) if (r[0] == name) r])
    assert(len(rows) == 1, str("drive: no shaft called ", name, ". Known: ", [for (r = _shaft_table) r[0]]))
    [rows[0][1], rows[0][2], rows[0][3]];

module _shaft_2d(d, kind, flat, grow) {
    r = d / 2 + grow;
    if (kind == "round") circle(r = r, $fn = 48);
    else if (kind == "hex") circle(r = r / cos(30), $fn = 6);
    else if (kind == "d") intersection() {
        circle(r = r, $fn = 48);
        translate([-r, -r]) square([2 * r, flat + 2 * grow]);        // the flat faces +Y
    }
    else if (kind == "dd") intersection() {
        circle(r = r, $fn = 48);
        square([2 * r, flat + 2 * grow], center = true);
    }
    else assert(false, str("drive: unknown shaft kind ", kind, ": round, d, dd or hex"));
}

module shaft_rod(d, length, kind = "round", flat = 0) {
    assert(kind == "round" || kind == "hex" || (flat > d / 2 && flat < d), str("shaft_rod: flat = ", flat, " does not suit a ", d, " mm shaft"));
    linear_extrude(length) _shaft_2d(d, kind, flat, 0);
}

module shaft_hole(d, h, kind = "round", flat = 0, fit = 0.15) {
    assert(kind == "round" || kind == "hex" || (flat > d / 2 && flat < d), str("shaft_hole: flat = ", flat, " does not suit a ", d, " mm shaft"));
    translate([0, 0, -0.01]) linear_extrude(h + 0.02) _shaft_2d(d, kind, flat, fit);
}

// ---------------------------------------------------------------- wheel

function wheel_rim_d(d, tyre = 4) = d - 2 * tyre;
function _wheel_key_w(w) = w / 3;                               // the key is a third of the width at its foot

// [radius, height] of the rim's outside from bottom to top: straight, with the key standing out in the middle.
// Its sides slope at 45 degrees, so it prints without support with the wheel lying flat.
function _wheel_key_line(r, w, key) =
    let (kw = _wheel_key_w(w))
    [[r, 0], [r, w / 2 - kw / 2], [r + key, w / 2 - kw / 2 + key], [r + key, w / 2 + kw / 2 - key], [r, w / 2 + kw / 2], [r, w]];

module wheel_rim(d, w, tyre = 4, shaft = [5, "round", 0], shaft_fit = 0.15, hub_d = undef, spokes = 5, wall = 2, key = 1.2) {
    r = wheel_rim_d(d, tyre) / 2;
    hub = is_undef(hub_d) ? shaft[0] + 7 : hub_d;
    assert(r - wall > hub / 2, str("wheel_rim: no room between a ", hub, " mm hub and a rim of ", 2 * r, " mm: a bigger wheel or a thinner tyre"));
    assert(_wheel_key_w(w) > 2 * key + 0.8, str("wheel_rim: a key ", key, " mm high needs a wheel wider than ", 3 * (2 * key + 0.8), " mm"));
    difference() {
        union() {
            rotate_extrude($fn = 96) polygon(concat([[r - wall, 0]], _wheel_key_line(r, w, key), [[r - wall, w]]));
            cylinder(d = hub, h = w, $fn = 48);
            for (i = [0 : spokes - 1]) rotate([0, 0, 360 * i / spokes])
                translate([hub / 2 - 0.5, -wall * 0.6, 0]) cube([r - wall - hub / 2 + 1, wall * 1.2, w]);
        }
        shaft_hole(shaft[0], w, shaft[1], shaft[2], shaft_fit);
    }
}

module wheel_tyre(d, w, tyre = 4, tread = "blocks", lugs = 24, depth = 1.5, key = 1.2, fit = 0) {
    r = wheel_rim_d(d, tyre) / 2 + fit;                         // the tyre's inside: fit < 0 makes it grip a rim printed apart
    cut = tread == "smooth" ? 0 : depth;
    body = d / 2 - cut;                                         // the solid ring, under the tread
    assert(body - (r + key) >= 0.8, str("wheel_tyre: only ", body - (r + key), " mm of tyre over the key: a thicker tyre or a shallower tread"));
    inside = [for (i = [5 : -1 : 0]) _wheel_key_line(r, w, key)[i]];           // the groove that takes the rim's key, top to bottom
    rotate_extrude($fn = 96) polygon(concat([[body, 0], [body, w]], inside));
    if (tread == "blocks" || tread == "bars") {
        across = PI * d / lugs * 0.55;                          // a little more lug than gap
        intersection() {
            cylinder(d = d, h = w, $fn = 96);                   // the lugs' tops follow the wheel's roundness
            for (i = [0 : lugs - 1]) rotate([0, 0, 360 * i / lugs])
                translate([body - 0.4, -across / 2, tread == "bars" ? 0 : (i % 2) * w * 0.45])
                    cube([cut + 1, across, tread == "bars" ? w : w * 0.55]);
        }
    }
    else if (tread == "ribs") {
        n = max(2, round(w / 5));                               // ribs running round, a groove between each
        pitch = w / n;
        rotate_extrude($fn = 96) for (i = [0 : n - 1])
            translate([body - 0.4, i * pitch + pitch * 0.2]) square([cut + 0.4, pitch * 0.6]);
    }
    else assert(tread == "smooth", str("wheel_tyre: unknown tread ", tread, ": blocks, bars, ribs or smooth"));
}

// ---------------------------------------------------------------- universal joint
//
//     ujoint_yoke(d = 20, bend = 25, shaft = [6, "round", 0], stub = 16)     SOLID  a fork with two ears and a shaft
//     ujoint_cross(d = 20)                                                  SOLID  the block between two forks, with four pins
//
// The joint's centre is the origin. A yoke's ears are on +X and -X (its pins run along X) and its shaft goes
// down -Z. The second yoke is the same part turned over and a quarter round: rotate([180, 0, 90]). The cross
// has pins along X (for the first yoke) and along Y (for the second). Model all three in a straight line; the
// manifest bends them.
//
// `bend` is the most the two shafts will ever be out of line, in degrees: the yokes are made deep enough to
// clear each other at that angle. 25 is comfortable, 35 about the most.
//
// It goes together by springing each yoke's ears over the cross's pins, which stand `grip` (0.8 mm) into the
// ears. ujoint_snap_strain(d, bend) is what that asks of the ears: check it with flex_check (flexures.scad).
//
// In the manifest it is three parts in a chain, each a child of the one before:
//     first yoke    revolute about its shaft                          the joint you turn: "spin"
//     cross         revolute about the first yoke's pins              follows spin by ujoint_cross_table(bend)
//     second yoke   revolute about the cross's other pins             follows spin by ujoint_out_table(bend)
// With the shaft axis along Z here, those axes are Z, X and Y, and the second shaft ends up leaning toward +X by
// `bend`. Print the two tables through studio_values and use them as "table" in "coupled", with "period": 360.
// The frame that holds the second shaft's bearing is what proves it: studio.check turns the joint and the shaft
// must stay in its hole.
//
//     ujoint_reach(d, bend)         from the centre to the inside of a yoke's base
//     ujoint_length(d, bend)        from the centre to the outside of its base: where the shaft starts

function _uj_ear_w(d) = d * 0.4;
function _uj_pin_d(d) = d * 0.2;
function _uj_block_h(d) = _uj_pin_d(d) + 3;
function _uj_block(d, ear, gap) = d - 2 * (ear + gap);
function ujoint_reach(d, bend = 25, ear = 2, gap = 0.4) =
    max((_uj_ear_w(d) / 2 + d / 2 * sin(bend)) / cos(bend),                       // the other yoke's ears and base, leaning over
        norm([_uj_block(d, ear, gap) / 2, _uj_block_h(d) / 2])) + 0.8;            // the cross's block, turning
function ujoint_length(d, bend = 25, ear = 2, gap = 0.4, base = 3) = ujoint_reach(d, bend, ear, gap) + base;
function ujoint_snap_strain(d, bend = 25, ear = 2, gap = 0.4, grip = 0.8) =
    1.5 * ear * grip / pow(ujoint_reach(d, bend, ear, gap), 2);

module ujoint_yoke(d, bend = 25, shaft = [6, "round", 0], stub = 16, ear = 2, gap = 0.4, base = 3, fit = 0.3) {
    assert(bend >= 0 && bend <= 40, "ujoint_yoke: bend from 0 to 40 degrees");
    reach = ujoint_reach(d, bend, ear, gap);
    ear_w = _uj_ear_w(d);
    inner = _uj_block(d, ear, gap) / 2 + gap;                                     // inside face of an ear
    difference() {
        union() {
            translate([0, 0, -reach - base]) cylinder(d = d, h = base, $fn = 64);
            intersection() {
                translate([0, 0, -reach - base]) cylinder(d = d, h = reach + base + ear_w, $fn = 64);     // ears follow the base's round
                for (s = [-1, 1]) hull() {
                    translate([s > 0 ? inner : -inner - ear, -ear_w / 2, -reach - 0.01]) cube([ear, ear_w, 0.01]);
                    translate([s > 0 ? inner : -inner - ear, 0, 0]) rotate([0, 90, 0]) cylinder(d = ear_w, h = ear, $fn = 48);
                }
            }
            translate([0, 0, -reach - base - stub]) shaft_rod(shaft[0], stub + 0.01, shaft[1], shaft[2]);
        }
        translate([-d, 0, 0]) rotate([0, 90, 0]) cylinder(d = _uj_pin_d(d) + fit, h = 2 * d, $fn = 48);   // the pin holes
    }
}

module ujoint_cross(d, ear = 2, gap = 0.4, grip = 0.8) {
    s = _uj_block(d, ear, gap);
    pin = s / 2 + gap + grip;                                                     // how far a pin reaches from the centre
    translate([-s / 2, -s / 2, -_uj_block_h(d) / 2]) cube([s, s, _uj_block_h(d)]);
    rotate([0, 90, 0]) cylinder(d = _uj_pin_d(d), h = 2 * pin, center = true, $fn = 48);
    rotate([90, 0, 0]) cylinder(d = _uj_pin_d(d), h = 2 * pin, center = true, $fn = 48);
}

// The two angles of the chain when the first shaft has turned t degrees: [the cross about the first yoke's pins,
// the second yoke about the cross's other pins]. Shafts: the first along Z, the second leaning toward +X by `bend`.
function _uj_turn(v, k, a) = v * cos(a) + cross(k, v) * sin(a) + k * (k * v) * (1 - cos(a));
function ujoint_angles(t, bend) =
    let (a = [0, 0, 1], b = [sin(bend), 0, cos(bend)],
         p1 = [cos(t), sin(t), 0],                                                // the first yoke's pins
         q0 = cross(a, p1),                                                       // where the other pins would be with no bend
         q = cross(b, p1) / norm(cross(b, p1)),                                   // where they are: square to the second shaft too
         tilt = atan2(cross(q0, q) * p1, q0 * q),
         a1 = _uj_turn(a, p1, tilt),
         out = atan2(cross(a1, b) * q, a1 * b))
    [tilt, out];
function ujoint_cross_table(bend, step = 5) = [for (t = [0 : step : 360]) [t, ujoint_angles(t, bend)[0]]];
function ujoint_out_table(bend, step = 5)   = [for (t = [0 : step : 360]) [t, ujoint_angles(t, bend)[1]]];

// ---------------------------------------------------------------- tracks (tank treads)
//
// A loop of hinged links round two sprockets. Drawn in the XY plane with the axles along Z: the first sprocket's
// axle at the origin, the second at [track_centres(...), 0]. Lay it up on edge for a vehicle.
//
//     track_link(pitch = 12, w = 20)                      SOLID  one link, from its pin at the origin to the next pin at
//                                                         [pitch, 0]; the ground side is -Y. Print as many as the loop has.
//     track_sprocket(pitch = 12, teeth = 10, w = 20, shaft = [5, "d", 4.2])
//                                                         SOLID  a toothed wheel: its teeth go into the links' windows
//     track_loop(links = 30, pitch = 12, teeth = 10, phase = 0, skip = []) children();
//                                                         puts its child (a link) at every place round the loop
//     track_place(i, links, pitch, teeth, phase) children();     ... or at one place
//
//     track_radius(pitch, teeth)           the circle the pins run on round a sprocket
//     track_centres(links, pitch, teeth)   the distance between the two axles that makes the loop come out exact
//     track_turn(which, links, teeth, phase)     the `turn` of sprocket "a" (at the origin) or "b" that puts its teeth in
//                                          the windows. phase is how far the track has run, in links: one link on is
//                                          one tooth of the sprocket, 360 / teeth degrees
//
// Both sprockets have the same number of teeth, an even number; links - teeth must be even too (the straight runs
// are (links - teeth) / 2 links long). The links hinge on pins: a length of 1.75 mm filament through each joint,
// its ends melted over, is the usual one (pin_d).
//
// In the manifest the whole loop is ONE part drawn in place, marked "flexure": true (it is drawn still while the
// sprockets turn, and left out of the collision test) and "print": false; one more part is a single link, with
// "print": {"qty": links}, sitting in a straight run where no tooth reaches it. See docs/patterns/tracks.md.

function track_radius(pitch, teeth) = pitch / (2 * sin(180 / teeth));
function track_centres(links, pitch, teeth) = (links - teeth) * pitch / 2;
function _track_ok(links, teeth) = teeth % 2 == 0 && (links - teeth) % 2 == 0 && links > teeth;

// Where pin number u is (u need not be whole): along the bottom run, up round the second sprocket, back along
// the top, down round the first. Anticlockwise.
function _track_at(u, links, pitch, teeth) =
    let (m = (links - teeth) / 2, h = teeth / 2, r = track_radius(pitch, teeth), c = track_centres(links, pitch, teeth),
         v = u - floor(u / links) * links)
    v < m          ? [v * pitch, -r] :
    v < m + h      ? [c + r * cos(-90 + (v - m) * 360 / teeth), r * sin(-90 + (v - m) * 360 / teeth)] :
    v < 2 * m + h  ? [c - (v - m - h) * pitch, r] :
                     [r * cos(90 + (v - 2 * m - h) * 360 / teeth), r * sin(90 + (v - 2 * m - h) * 360 / teeth)];
function track_pin(i, links, pitch, teeth, phase = 0) = _track_at(i + phase, links, pitch, teeth);

function track_turn(which, links, teeth, phase = 0) =
    let (m = (links - teeth) / 2, step = 360 / teeth)
    which == "b" ? -90 + (phase - m + 0.5) * step : 90 + (phase - 2 * m - teeth / 2 + 0.5) * step;

module track_place(i, links, pitch, teeth, phase = 0) {
    assert(_track_ok(links, teeth), str("track: ", links, " links round ", teeth, "-tooth sprockets: teeth must be even, and links - teeth even and positive"));
    a = track_pin(i, links, pitch, teeth, phase);
    b = track_pin(i + 1, links, pitch, teeth, phase);
    translate([a.x, a.y, 0]) rotate([0, 0, atan2(b.y - a.y, b.x - a.x)]) children();
}

module track_loop(links, pitch, teeth, phase = 0, skip = []) {
    for (i = [0 : links - 1]) if (len(search(i, skip)) == 0) track_place(i, links, pitch, teeth, phase) children();
}

function _track_tooth(pitch) = pitch * 0.34;                    // a tooth's length along the track, at its root
function _track_tooth_w(w) = w * 0.3;                           // and its width across it

// One link. t: thickness; pin_d: the hinge pin; grouser: height of the bar that bites the ground (0 for none).
// The end at the origin has one knuckle in the middle; the far end has two, outside it, for the next link's one.
module track_link(pitch, w, t = 4, pin_d = 1.75, grouser = 1.5, gap = 0.3, pin_fit = 0.3) {
    assert(pitch >= 2.5 * t, str("track_link: a pitch of ", pitch, " mm is too short for links ", t, " mm thick: at least ", 2.5 * t));
    assert((t - pin_d - pin_fit) / 2 >= 0.8, str("track_link: ", t, " mm links leave under 0.8 mm of wall round a ", pin_d, " mm pin: thicker links"));
    third = w / 3;
    back = t / 2 + gap;                                         // how far a link stops short of its neighbour's knuckle
    win = [_track_tooth(pitch) + 1, _track_tooth_w(w) + 1];     // the window a sprocket tooth comes through
    difference() {
        union() {
            translate([back, -t / 2, 0]) cube([pitch - 2 * back, t, w]);                                  // the plate between the hinges
            hull() {                                                                                      // one knuckle at this end
                translate([0, 0, third + gap / 2]) cylinder(d = t, h = third - gap, $fn = 32);
                translate([back, -t / 2, third + gap / 2]) cube([0.01, t, third - gap]);
            }
            for (z = [0, 2 * third + gap / 2]) hull() {                                                   // two at the far end
                translate([pitch, 0, z]) cylinder(d = t, h = third - gap / 2, $fn = 32);
                translate([pitch - back - 0.01, -t / 2, z]) cube([0.01, t, third - gap / 2]);
            }
            if (grouser > 0) translate([pitch / 2 - pitch * 0.15, -t / 2 - grouser, 0]) cube([pitch * 0.3, grouser + 0.01, w]);
        }
        for (x = [0, pitch]) translate([x, 0, -1]) cylinder(d = pin_d + pin_fit, h = w + 2, $fn = 24);
        translate([pitch / 2 - win[0] / 2, -t / 2 - 0.01, w / 2 - win[1] / 2]) cube([win[0], t + 0.02, win[1]]);
    }
}

// The toothed wheel. Standing on Z = 0, `w` wide like the links; the teeth are in the middle of the width.
// link_t: the links' thickness: the same as track_link's t.
module track_sprocket(pitch, teeth, w, shaft = [5, "round", 0], shaft_fit = 0.15, turn = 0, link_t = 4, gap = 0.3) {
    assert(teeth >= 6 && teeth % 2 == 0, "track_sprocket: an even number of teeth, 6 or more");
    r = track_radius(pitch, teeth);
    flat = r * cos(180 / teeth);                                // from the axle to the middle of a link lying on the wheel
    body = flat - link_t / 2 - gap;                             // the drum the links lie on
    tooth = [_track_tooth(pitch), _track_tooth_w(w)];
    rotate([0, 0, turn]) difference() {
        union() {
            cylinder(r = body, h = w, $fn = teeth * 8);
            for (k = [0 : teeth - 1]) rotate([0, 0, 360 * k / teeth])
                translate([body - 0.5, 0, w / 2]) rotate([90, 0, 90])                                     // a tooth, narrower toward its tip
                    linear_extrude(link_t + gap + 0.5, scale = [0.5, 0.8]) square(tooth, center = true);
        }
        shaft_hole(shaft[0], w, shaft[1], shaft[2], shaft_fit);
    }
}

// ---------------------------------------------------------------- rod end (heim joint)
//
// A ball with a hole through it, held in an eye on the end of a rod: the rod can lean and swivel on the pin that
// goes through the ball. Printed in place: ball and eye in one print, the ball free inside.
//
//     rod_end_housing(ball_d = 12, shank = [6, 20])       SOLID  the eye, its axis along Z, centre at the origin, with a
//                                                         shank of [diameter, length] along +X
//     rod_end_ball(ball_d = 12, bore = 4.3)               SOLID  the ball, its hole along Z. A part of its own, printed
//                                                         with the housing
//     rod_end_stud(ball_d = 12, pin = 4, shoulder = 2)    SOLID  what the ball sits on: a shoulder under it and a pin
//                                                         up through it. Union it into the lever it stands on
//
//     rod_end_width(ball_d)             the eye's thickness. The ball's underside is flush with it (so both lie on the
//                                       bed to print); a collar stands above
//     rod_end_eye_d(ball_d)             the eye's outside diameter
//     rod_end_tilt(ball_d, pin)         degrees the rod can lean before the eye meets the shoulder under the ball
//
// gap (0.35) is the space between ball and eye all round: it is the joint's play, and what your printer needs to
// keep the two from fusing. Print one before a set (fit-test skill).
//
// In the manifest the ball is "print_with" the rod and a child of it, and it is the ball that gets the joints: two
// turns about its centre, about X then Y, written as a list under "joint". Tables printed by the model keep the
// ball's hole on its pin while the rod moves; studio.check then proves the pin stays in the hole and the eye
// clears the shoulder. See docs/patterns/rod-ends.md and examples/tierod.

function rod_end_width(ball_d) = ball_d / 2;
function rod_end_eye_d(ball_d, wall = 2.4, gap = 0.35) = ball_d + 2 * gap + 2 * wall;
function _rod_end_boss(bore) = bore + 3;                        // across the collar on the ball and the shoulder under it
function rod_end_tilt(ball_d, pin = 4, gap = 0.35) =
    let (rc = ball_d / 2 + gap) acos(rod_end_width(ball_d) / 2 / rc) - asin(_rod_end_boss(pin + 0.3) / 2 / rc);
// How far a ball turned [about X, then about Y] leans in its eye, to hold against rod_end_tilt.
function ball_lean(turns) = acos(cos(turns[0]) * cos(turns[1]));

module rod_end_housing(ball_d, shank = [6, 20], wall = 2.4, gap = 0.35) {
    w = rod_end_width(ball_d);
    assert(shank[0] <= w + 0.01 || shank[1] == 0, str("rod_end_housing: a shank ", shank[0], " mm across is thicker than the eye (", w, " mm): it would not lie flat to print"));
    difference() {
        union() {
            cylinder(d = rod_end_eye_d(ball_d, wall, gap), h = w, center = true, $fn = 64);
            if (shank[1] > 0) hull() {                           // the shank, flat top and bottom so it prints lying down
                translate([ball_d / 2 + gap + 0.5, -shank[0] / 2, -w / 2]) cube([0.01, shank[0], w]);
                translate([rod_end_eye_d(ball_d, wall, gap) / 2 + shank[1] - 0.01, -shank[0] / 2, -shank[0] / 2]) cube([0.01, shank[0], shank[0]]);
            }
        }
        sphere(d = ball_d + 2 * gap, $fn = 64);
    }
}

module rod_end_ball(ball_d, bore = 4.3, collar = 1.5) {
    w = rod_end_width(ball_d);
    assert(_rod_end_boss(bore) < ball_d * 0.75, str("rod_end_ball: a ", bore, " mm hole is too big for a ", ball_d, " mm ball"));
    difference() {
        union() {
            intersection() {
                sphere(d = ball_d, $fn = 64);
                translate([0, 0, -w / 2]) cylinder(d = ball_d + 1, h = w + collar);     // flat underneath, flush with the eye
            }
            cylinder(d = _rod_end_boss(bore), h = w / 2 + collar, $fn = 48);            // the collar above
        }
        translate([0, 0, -w]) cylinder(d = bore, h = 3 * w, $fn = 32);
    }
}

// Shoulder and pin, placed like the ball: the ball's centre at the origin. fit: the pin is that much under the bore.
module rod_end_stud(ball_d, pin = 4, shoulder = 2, collar = 1.5) {
    w = rod_end_width(ball_d);
    translate([0, 0, -w / 2 - shoulder]) cylinder(d = _rod_end_boss(pin + 0.3), h = shoulder, $fn = 48);
    translate([0, 0, -w / 2 - 0.01]) cylinder(d = pin, h = w + collar + 0.01, $fn = 32);
}

// Turning things in space, for working out a linkage's tables.
function turn_about(k, a) =                                    // the 3 x 3 matrix that turns by a degrees about the unit vector k
    let (c = cos(a), s = sin(a), t = 1 - c)
    [[t * k.x * k.x + c,       t * k.x * k.y - s * k.z, t * k.x * k.z + s * k.y],
     [t * k.x * k.y + s * k.z, t * k.y * k.y + c,       t * k.y * k.z - s * k.x],
     [t * k.x * k.z - s * k.y, t * k.y * k.z + s * k.x, t * k.z * k.z + c]];
function turned_back(m) = [for (i = [0 : 2]) [for (j = [0 : 2]) m[j][i]]];        // a turn undone: the matrix transposed
// The two turns [about X, then about Y] that point a ball's hole (along Z) along the direction v.
function ball_turns(v) = [atan2(-v.y, v.z), asin(max(-1, min(1, v.x)))];
// The angle near `guess` at which f(angle) is zero: for a linkage, f is how far a rod is from its right length.
function solve_angle(f, guess, tries = 16, step = 0.01) =
    tries == 0 ? guess :
    let (y = f(guess), slope = (f(guess + step) - y) / step)
    abs(y) < 1e-9 || slope == 0 ? guess : solve_angle(f, guess - y / slope, tries - 1, step);
