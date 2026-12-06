// Gears: involute spur gears, a rack for a pinion, and a worm with its wheel.
//
//     use <gears.scad>
//
//     gear_spur(m = 1.5, teeth = 20, h = 6, bore = 5.6, turn = 0)        SOLID: axis along Z, standing on Z = 0, centre at
//                                                                    the origin. At turn = 0 a tooth points along +X.
//     gear_rack(m = 1.5, teeth = 14, h = 6, back = 4)                SOLID: along X, teeth pointing +Y, the pitch line on
//                                                                    Y = 0, the middle of a gap at X = 0.
//     gear_worm(m = 1.5, d = 12, length = 24, bore = 0)                   SOLID: axis along X, centred on the origin, the middle
//                                                                    of a thread at X = 0 on the +Y side.
//     gear_worm_wheel(m = 1.5, teeth = 20, h = 6, worm_d = 12, bore = 5.6, turn = 0)   SOLID: the gear a worm drives: a spur
//                                                                    gear with its teeth slanted to lie along the worm's
//                                                                    thread. Axis Z, its MIDDLE on Z = 0.
//
// m is the module: the pitch diameter divided by the number of teeth, in mm. Two gears mesh only if they share
// it. 1 to 2 prints well with a 0.4 mm nozzle; under 0.8 the teeth are too fine.
//
// Sizes and where things go:
//     gear_pitch_d(m, teeth)                 pitch diameter: where two gears roll on each other
//     gear_outer_d(m, teeth)                 over the tips
//     gear_root_d(m, teeth)                  at the bottom of the gaps: keep hubs, bosses and spokes inside it
//     gear_centres(m, teeth_a, teeth_b)      distance between the two axles, with `extra` (0.15) added for printing
//     rack_offset(m, teeth)                  from the pinion's axle to the rack's pitch line, the same way
//     worm_centres(m, teeth, worm_d)         from the wheel's axle to the worm's axis
//     gear_tooth_turn(teeth, toward)         the `turn` that points a tooth in the direction `toward` (degrees from +X)
//     gear_gap_turn(teeth, toward)           the `turn` that points a gap that way
// Of two meshing gears one gets a tooth toward the other and the other a gap toward the first. A pinion on a
// rack: a tooth toward the rack, its axle over X = 0 of the rack. A worm wheel: a gap toward the worm.
//
// How the joints follow each other (the manifest's "coupled" ratios):
//     gear_ratio(teeth_from, teeth_to)       degrees of the driven gear per degree of the driver: negative, they
//                                            turn opposite ways
//     rack_ratio(m, teeth)                   mm the rack moves per degree of the pinion
//     worm_ratio(teeth, starts)              degrees of the wheel per degree of the worm
// The signs suit axles along +Z, a rack sliding along +X below the pinion (on its -Y side), and a worm along +X
// on the wheel's -Y side. Another arrangement may need the sign turned round: studio.check shows it at once,
// because gears turning the wrong way run into each other.
//
// `slack` thins every tooth (0.15 mm by default), so a pair has twice that as backlash. Printed gears need it.
// The names all start with gear_ so that a part of your own called worm or rack does not hide them.
//
// Give a joint that drives gears "check_steps" in the manifest and studio.check tries that many positions
// through its travel: it proves the teeth mesh all the way round, not just at the ends.
//
// What prints: flat on the bed, axis upright; a worm standing on end. 12 teeth or more with the usual 20 degree
// pressure angle: fewer and the teeth are undercut in real gears, which this does not draw, so the mate's tips
// dig into the roots (studio.check reports it). pressure = 25 gets down to about 9. See docs/patterns/gears.md.

function gear_pitch_d(m, teeth) = m * teeth;
function gear_outer_d(m, teeth) = m * (teeth + 2);
function gear_root_d(m, teeth)  = m * (teeth - 2.5);
function gear_centres(m, teeth_a, teeth_b, extra = 0.15) = m * (teeth_a + teeth_b) / 2 + extra;
function rack_offset(m, teeth, extra = 0.15) = m * teeth / 2 + extra;
function worm_centres(m, teeth, worm_d, extra = 0.3) = (m * teeth + worm_d) / 2 + extra;

function gear_tooth_turn(teeth, toward = 0) = toward;
function gear_gap_turn(teeth, toward = 0)   = toward + 180 / teeth;

function gear_ratio(teeth_from, teeth_to) = -teeth_from / teeth_to;
function rack_ratio(m, teeth) = PI * m * teeth / 360;
function worm_ratio(teeth, starts = 1) = -starts / teeth;

function worm_lead(m, starts = 1) = PI * m * starts;                          // how far the thread advances in one turn
function worm_lead_angle(m, d, starts = 1) = atan(worm_lead(m, starts) / (PI * d));

// ---------------------------------------------------------------- the tooth shape

function _polar(r, a) = [r * cos(a), r * sin(a)];
function _deg(rad) = rad * 180 / PI;

// The outline of the whole gear, anticlockwise, a tooth centred on +X.
function _gear_outline(m, teeth, pressure, slack, steps) =
    let (r   = m * teeth / 2,
         rb  = r * cos(pressure),                                             // base circle: the involutes unwind from it
         ra  = r + m,
         rf  = r - 1.25 * m,
         half = _deg((PI * m / 2 - slack) / 2 / r),                          // half a tooth, as an angle at the pitch circle
         inv  = _deg(tan(pressure)) - pressure,                               // how far the involute has turned by the pitch circle
         t0   = rf > rb ? sqrt(pow(rf / rb, 2) - 1) : 0,                      // where the flank starts (as the involute's roll, in radians)
         t1   = sqrt(pow(ra / rb, 2) - 1),
         flank = [for (i = [0 : steps]) let (t = t0 + (t1 - t0) * i / steps)
                  [rb * sqrt(1 + t * t), -half - inv + _deg(t) - atan(t)]],  // [radius, angle] up the lower flank
         tip_ok = flank[steps][1] < 0)
    assert(tip_ok, str("gears: ", teeth, " teeth at module ", m, " come to a point before the tip. More teeth, or less slack"))
    [for (k = [0 : teeth - 1]) let (a = 360 * k / teeth)
        each concat(
            rf < rb ? [_polar(rf, a + flank[0][1])] : [],                     // below the base circle the flank is drawn straight in
            [for (p = flank) _polar(p[0], a + p[1])],
            [for (i = [steps : -1 : 0]) _polar(flank[i][0], a - flank[i][1])],
            rf < rb ? [_polar(rf, a - flank[0][1])] : [])];

module _gear_2d(m, teeth, pressure, slack, steps) {
    polygon(_gear_outline(m, teeth, pressure, slack, steps));
}

// ---------------------------------------------------------------- spur gear, rack

module gear_spur(m, teeth, h, bore = 0, turn = 0, pressure = 20, slack = 0.15, steps = 8) {
    assert(teeth >= 6 && m > 0 && h > 0, "gear_spur: at least 6 teeth, and m and h positive");
    assert(bore < gear_root_d(m, teeth) - 2, str("gear_spur: a bore of ", bore, " mm leaves no gear round it (root diameter ", gear_root_d(m, teeth), ")"));
    rotate([0, 0, turn]) difference() {
        linear_extrude(h, convexity = 10) _gear_2d(m, teeth, pressure, slack, steps);
        if (bore > 0) translate([0, 0, -1]) cylinder(d = bore, h = h + 2, $fn = 48);
    }
}

// `teeth` teeth along X with the middle of a gap at X = 0; `back` is the solid strip behind the roots.
module gear_rack(m, teeth, h, back = 4, pressure = 20, slack = 0.15) {
    assert(teeth >= 2 && back > 0, "gear_rack: at least two teeth, and some back");
    p = PI * m;
    hw = (p / 2 - slack) / 2;                                                 // half a tooth at the pitch line
    top = hw - m * tan(pressure);
    foot = hw + 1.25 * m * tan(pressure);
    assert(top > 0, "gear_rack: the teeth come to a point: a smaller pressure angle or less slack");
    first = -floor(teeth / 2) + 0.5;                                          // tooth centres at (k + 0.5) pitches: a gap on X = 0
    x0 = (first - 0.5) * p;
    x1 = (first + teeth - 0.5) * p;
    linear_extrude(h, convexity = 10) polygon(concat(
        [[x0, -1.25 * m - back], [x0, -1.25 * m]],
        [for (k = [0 : teeth - 1]) let (c = (first + k) * p)
            each [[c - foot, -1.25 * m], [c - top, m], [c + top, m], [c + foot, -1.25 * m]]],
        [[x1, -1.25 * m], [x1, -1.25 * m - back]]));
}

// How long gear_rack(m, teeth) is, and where its ends are.
function rack_length(m, teeth) = PI * m * teeth;
function rack_ends(m, teeth) = let (first = -floor(teeth / 2) + 0.5) [(first - 0.5) * PI * m, (first + teeth - 0.5) * PI * m];

// ---------------------------------------------------------------- worm and wheel

// One thread of the worm about the Z axis, as a closed solid reaching `into` inside the core. profile: [radius,
// offset along the axis] going round the thread's section; the thread's middle is at Z = 0 where angle = at.
module _worm_thread(profile, lead, z0, z1, at, steps) {
    n = len(profile);
    a0 = at + 360 * z0 / lead;
    rings = ceil((z1 - z0) / lead * steps) + 1;
    points = [for (i = [0 : rings - 1]) let (a = a0 + 360 * i / steps, z = z0 + lead * i / steps)
              for (q = profile) [q[0] * cos(a), q[0] * sin(a), z + q[1]]];
    sides = [for (i = [0 : rings - 2]) for (k = [0 : n - 1])
             [i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k]];
    polyhedron(points = points, convexity = 10,
               faces = concat(sides, [[for (k = [n - 1 : -1 : 0]) k]], [[for (k = [0 : n - 1]) (rings - 1) * n + k]]));
}

// d is the worm's pitch diameter: the bigger, the shallower the thread's slope and the stronger the worm.
// ends: plain shaft left on each end, [length, diameter], for bearings.
module gear_worm(m, d, length, starts = 1, bore = 0, ends = [0, 0], pressure = 20, slack = 0.15, steps = 48) {
    r = d / 2;
    rf = r - 1.25 * m;
    assert(length > 2 * (2.25 * m + 0.8) + PI * m, str("gear_worm: ", length, " mm is too short for module ", m, ": the thread runs out over ", 2.25 * m + 0.8, " mm at each end"));
    assert(rf > 1, str("gear_worm: a pitch diameter of ", d, " mm is too small for module ", m, ": at least ", 2.5 * m + 4));
    lead = worm_lead(m, starts);
    hw = (PI * m / 2 - slack) / 2;
    into = min(0.3 * m, rf / 2);
    profile = [[rf - into, -hw - (1.25 * m + into) * tan(pressure)], [r + m, -hw + m * tan(pressure)],
               [r + m, hw - m * tan(pressure)], [rf - into, hw + (1.25 * m + into) * tan(pressure)]];
    assert(hw - m * tan(pressure) > 0, "gear_worm: the thread comes to a point: a smaller pressure angle or less slack");
    rotate([0, 90, 0]) difference() {                                         // drawn about Z, laid along X: local +Y stays +Y
        union() {
            intersection() {
                union() {
                    translate([0, 0, -length / 2 - 1]) cylinder(r = rf, h = length + 2, $fn = steps);
                    for (s = [0 : starts - 1])
                        _worm_thread(profile, lead, -length / 2 - lead, length / 2 + lead, 90 + 360 * s / starts, steps);
                }
                rotate_extrude($fn = steps)                                   // flat ends, the thread run out at 45 degrees: no feather edge
                    let (out = r + m + 0.5, rise = out - (rf - 0.3))
                    polygon([[0, -length / 2], [rf - 0.3, -length / 2], [out, -length / 2 + rise], [out, length / 2 - rise], [rf - 0.3, length / 2], [0, length / 2]]);
            }
            if (ends[0] > 0) translate([0, 0, -length / 2 - ends[0]]) cylinder(d = ends[1], h = length + 2 * ends[0], $fn = 48);
        }
        if (bore > 0) translate([0, 0, -length / 2 - ends[0] - 1]) cylinder(d = bore, h = length + 2 * ends[0] + 2, $fn = 48);
    }
}

// The wheel: a gear whose teeth slant at the worm's lead angle, so at the worm they lie along its thread.
// hand = -1 for a left-handed worm (not what gear_worm() draws).
module gear_worm_wheel(m, teeth, h, worm_d, starts = 1, bore = 0, turn = 0, pressure = 20, slack = 0.3, hand = 1, steps = 8) {
    r = m * teeth / 2;
    slant = _deg(h * tan(worm_lead_angle(m, worm_d, starts)) / r);            // how far the teeth turn from bottom to top
    rotate([0, 0, turn]) difference() {
        linear_extrude(h, center = true, twist = -hand * slant, slices = max(4, ceil(h / 0.5)), convexity = 10)
            _gear_2d(m, teeth, pressure, slack, steps);
        if (bore > 0) translate([0, 0, -h / 2 - 1]) cylinder(d = bore, h = h + 2, $fn = 48);
    }
}
