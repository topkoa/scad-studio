// Flexures: plastic that bends on purpose. A living hinge (a thin strip joining two stiff parts, printed with
// them in one piece, that folds where a pin hinge would turn), a flat spring (a zigzag that pushes back), and
// the sums that say whether a springy arm or a spring will survive the bending you ask of it.
//
//     use <flexures.scad>
//
//     flat_spring(pos, length = 20, width = 16, t = 0.8, h = 4, legs = 6)     SOLID: a zigzag lying on the bed, from pos
//                                                            along +Y (along = "x": along +X). It reaches `into` past both
//                                                            ends, to fuse with the parts it joins.
//     flat_spring_travel(width, t, legs, pitch, material)    how far it may be pressed: until the legs touch, or the
//                                                            plastic is strained to its limit, whichever comes first
//     flat_spring_rate(width, t, h, legs, material)          about how hard it pushes back, N per mm
//     flat_spring_strain(width, t, legs, deflect)            the strain in its bars when pressed `deflect` shorter
//
//     beam_strain(length, t, deflect)                        how hard a springy arm (a snap hook: snap_latch in mounts.scad)
//                                                            is strained at its root when its tip is pushed `deflect` aside
//     flex_limit(material)                                   the strain a printed part of that plastic takes again and again
//     flex_check("latch arm", strain, material)              stops the build, with the numbers, if strain is over that limit
//
// THE LIMITS AND STIFFNESSES ARE TYPICAL VALUES for printed parts bent along their layers. Filaments differ:
// print one spring or one arm and try it before a long print. See docs/patterns/springs.md.
//
//     living_hinge(pos, length = 30, gap = 8, t = 0.4)       SOLID: the strip. pos is the middle of the gap, on the
//                                                            face the model is printed on (the strip lies on the bed).
//                                                            The hinge line runs along Y; along = "x" turns it.
//     living_hinge_gap(thick, t)                             the gap that lets two plates `thick` deep fold flat onto
//                                                            each other (a full 180 degrees): 2 * thick - t, and a bit
//     living_hinge_pivots(pos, gap, t)                       [A, B]: the two lines the strip bends about, for the manifest
//
// The strip reaches 0.4 mm into the plate on each side so the three fuse. It is its own part in the manifest,
// printed with the others and marked as a flexure:
//
//     {"name": "strip", "print_with": "half_a", "flexure": true, "parent": "half_a",
//      "joint": {"id": "fold_a", "type": "revolute", "origin": "$pivot_a", "axis": [0, -1, 0]}},
//     {"name": "half_b", "print_with": "half_a", "parent": "strip",
//      "joint": {"id": "fold_b", "type": "revolute", "origin": "$pivot_b", "axis": [0, -1, 0]}}
//     "joints":  {"fold": {"min": 0, "max": 180, ...}, "fold_a": {...0..90}, "fold_b": {...0..90}},
//     "coupled": [{"joint": "fold_a", "from": "fold", "ratio": 0.5}, {"joint": "fold_b", "from": "fold", "ratio": 0.5}]
//
// The strip is shown as a stiff link turning at both ends, half the angle each: close to what a short strip
// does, and it makes the collision check prove the gap is wide enough to close. Working example: examples/clamshell.
//
// What works: a strip 0.3 to 0.5 mm thick (two layers), lying flat on the bed so its lines run ACROSS the hinge
// line, in polypropylene, PETG, nylon or TPU. PLA cracks within a few folds. See docs/patterns/living-hinge.md.

function living_hinge_gap(thick, t = 0.4) = max(1, 2 * thick - t + 0.4);

function living_hinge_pivots(pos, gap, t = 0.4, along = "y") =
    along == "x" ? [[pos.x, pos.y - gap / 2, pos.z + t / 2], [pos.x, pos.y + gap / 2, pos.z + t / 2]]
                 : [[pos.x - gap / 2, pos.y, pos.z + t / 2], [pos.x + gap / 2, pos.y, pos.z + t / 2]];

module living_hinge(pos, length, gap, t = 0.4, along = "y", into = 0.4) {
    assert(t > 0 && gap > 0 && length > 0, "living_hinge: length, gap and t must be positive");
    size = along == "x" ? [length, gap + 2 * into, t] : [gap + 2 * into, length, t];
    translate([pos.x - size.x / 2, pos.y - size.y / 2, pos.z]) cube(size);
}

// ---------------------------------------------------------------- how much bending the plastic takes

// Strain (stretch per length, as a fraction: 0.02 is 2 %) that a printed part takes many times over, bent in
// the plane of its layers. Typical values, on the careful side. Across the layers, halve them.
//               material  strain   stiffness E, MPa
_flex_table = [["PLA",     0.015,   3000],
               ["PETG",    0.025,   2000],
               ["ABS",     0.025,   2100],
               ["ASA",     0.025,   2100],
               ["PC",      0.030,   2300],
               ["PA",      0.040,   1500],       // nylon
               ["PP",      0.060,   1200],
               ["TPU",     0.200,     60]];
function _flex_row(material) =
    let (rows = [for (r = _flex_table) if (r[0] == material) r])
    assert(len(rows) == 1, str("flexures: no figures for material ", material, ". Known: ", [for (r = _flex_table) r[0]]))
    rows[0];
function flex_limit(material = "PETG") = _flex_row(material)[1];
function flex_stiffness(material = "PETG") = _flex_row(material)[2];

// A springy arm fixed at one end, `length` long and `t` thick in the direction it bends, its tip pushed
// `deflect` aside: the strain at its root. (A snap hook: deflect is how far the hook must move to get past.)
function beam_strain(length, t, deflect) = 1.5 * t * deflect / (length * length);
// The longest sideways push such an arm takes.
function beam_travel(length, t, material = "PETG") = flex_limit(material) * length * length / (1.5 * t);

module flex_check(what, strain, material = "PETG") {
    assert(strain <= flex_limit(material) + 1e-9,
           str(what, ": strained ", round(strain * 1000) / 10, " %, and printed ", material, " takes about ",
               flex_limit(material) * 100, " %. Make it longer or thinner, bend it less, or print it in something tougher"));
}

// ---------------------------------------------------------------- flat spring

// A zigzag lying on the bed: `legs` thin bars across, `width` long, joined at alternate ends, with a stub at each
// end of the spring. Pressed end to end, every bar bends a little. pitch (bar to bar) is length / legs.
function flat_spring_pitch(length, legs) = length / legs;
function _flat_spring_bend(width, t) = width - 2 * t;         // the part of a bar that is free to bend
// How far the spring may be pressed. The bars at the two ends hang on the stubs and hardly bend: not counted.
function flat_spring_travel(width, t, legs, pitch, material = "PETG") =
    (legs - 1) * min(pitch - t, flex_limit(material) * pow(_flat_spring_bend(width, t), 2) / (3 * t));
// The strain in its bars when it is pressed `deflect` shorter.
function flat_spring_strain(width, t, legs, deflect) = 3 * t * (deflect / (legs - 1)) / pow(_flat_spring_bend(width, t), 2);
// About how hard it pushes back, in newtons per millimetre pressed.
function flat_spring_rate(width, t, h, legs, material = "PETG") =
    flex_stiffness(material) * h * pow(t, 3) / (pow(_flat_spring_bend(width, t), 3) * (legs - 1));

module flat_spring(pos, length, width, t = 0.8, h = 4, legs = 6, along = "y", into = 0.4) {
    assert(legs >= 2 && t > 0 && h > 0, "flat_spring: at least two legs, and t and h positive");
    pitch = flat_spring_pitch(length, legs);
    assert(pitch - t >= 0.8, str("flat_spring: ", legs, " legs in ", length, " mm leaves ", pitch - t, " mm between them: under 0.8 they fuse. Fewer legs or a longer spring"));
    translate(pos) rotate([0, 0, along == "x" ? -90 : 0]) {
        for (i = [0 : legs - 1]) translate([-width / 2, (i + 0.5) * pitch - t / 2, 0]) cube([width, t, h]);
        for (i = [0 : legs - 2]) let (side = i % 2 == 0 ? 1 : -1)                  // the turns, at alternate ends
            translate([side > 0 ? width / 2 - t : -width / 2, (i + 0.5) * pitch - t / 2, 0]) cube([t, pitch + t, h]);
        translate([-t, -into, 0]) cube([2 * t, into + pitch / 2, h]);              // the stubs that join it to its neighbours
        translate([-t, length - pitch / 2, 0]) cube([2 * t, pitch / 2 + into, h]);
    }
}
