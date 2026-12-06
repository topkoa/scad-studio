// Printed screw threads: a threaded rod or neck, and the matching cutter for a threaded hole or cap.
//
//     use <threads.scad>
//
//     thread_rod(d = 40, pitch = 3, h = 12)                 SOLID: a threaded cylinder standing on Z = 0. Goes in union().
//     thread_cut(d = 40, pitch = 3, h = 12, fit = 0.35)     CUTTER: the same thread, bigger by `fit` all round. Goes in
//                                                           difference(), to make the hole a thread_rod screws into.
//
// d is the outside (major) diameter of the rod, pitch the distance from one turn to the next, h the threaded
// length. Leave pitch out for the standard metric coarse pitch of that diameter: thread_pitch(d).
//
//     thread_minor_d(d, pitch)       diameter at the bottom of the grooves: the solid core of a rod, and the
//                                    biggest hole you can leave down the middle of one
//     thread_depth(pitch)            how deep the thread is cut, radially
//
// `fit` is the gap left between rod and hole, on the radius: 0.3 to 0.4 suits most printers for a thread that
// turns by hand; print the pair as a test before a long print (fit-test skill). `starts` makes a multi-start
// thread (a jar lid that closes in a quarter turn: starts = 4, pitch = 2 gives 8 mm of travel per turn).
// `taper` chamfers the ends so the thread starts easily; give it to the rod, the cutter, or both.
//
// What prints: threads of M8 and up, and best with a pitch of 1.5 mm or more. Below that use a heat-set insert
// or a nut (fasteners.scad). Print threads upright (axis along Z): lying down, the flanks need supports and the
// thread comes out oval. The flanks here are 30 degrees from flat, as on a metric thread: a steep overhang, but
// only a millimetre or two long, which prints without supports at these pitches when the axis is upright.
//
// Model the parts screwed home. Give the part that turns a screw joint in the manifest ("type": "screw",
// "lead": pitch * starts) and the viewer unscrews it, while the collision check proves the threads clear
// each other all the way off. See docs/patterns/threads.md.

function thread_pitch(d) =
    d < 3.5 ? 0.5 : d < 4.5 ? 0.7 : d < 5.5 ? 0.8 : d < 7 ? 1.0 : d < 9 ? 1.25 : d < 11 ? 1.5 : d < 14 ? 1.75 :
    d < 18 ? 2.0 : d < 22 ? 2.5 : d < 27 ? 3.0 : d < 33 ? 3.5 : 4.0;

function thread_depth(pitch) = 0.6134 * pitch;
function thread_minor_d(d, pitch) = d - 2 * thread_depth(is_undef(pitch) ? thread_pitch(d) : pitch);

// One start of the thread ridge, as a closed solid that overlaps the core by `into`.
module _thread_ridge(r_major, pitch, lead, z0, z1, steps, into) {
    depth = thread_depth(pitch);
    r_minor = r_major - depth;
    crest = pitch / 16;                              // half the flat on the crest
    foot = crest + (depth + into) * tan(30);         // half the width of the ridge at its foot, `into` inside the core
    // [radius, height], going round the ridge. The flanks carry straight on into the core, so the ridge meets the
    // core's surface at an angle: faces lying in the same plane as the core's would not union cleanly.
    profile = [[r_minor - into, -foot], [r_major, -crest], [r_major, crest], [r_minor - into, foot]];
    n = len(profile);
    rings = ceil((z1 - z0) / lead * steps) + 1;
    points = [for (i = [0 : rings - 1]) let (a = 360 * i / steps, z = z0 + lead * i / steps)
              for (p = profile) [p[0] * cos(a), p[0] * sin(a), z + p[1]]];
    sides = [for (i = [0 : rings - 2]) for (k = [0 : n - 1])
             [i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k]];
    first = [[for (k = [n - 1 : -1 : 0]) k]];
    last = [[for (k = [0 : n - 1]) (rings - 1) * n + k]];
    polyhedron(points = points, faces = concat(sides, first, last), convexity = 10);
}

// The whole threaded shape between z = 0 and z = h, with major radius r_major.
module _thread_body(r_major, pitch, h, starts, steps, taper_asked) {
    depth = thread_depth(pitch);
    // A chamfer that ends exactly on the rim of the core leaves edges shared by too many faces: step past it.
    taper = abs(taper_asked - depth) < 0.03 ? depth + 0.03 : taper_asked;
    r_minor = r_major - depth;
    lead = pitch * starts;
    into = min(0.1 * pitch, r_minor / 2);            // more than 0.14 pitch and neighbouring turns would meet inside the core
    intersection() {
        union() {
            translate([0, 0, -1]) cylinder(r = r_minor, h = h + 2, $fn = steps);       // past both ends: the cut below makes them flat
            for (s = [0 : starts - 1]) rotate([0, 0, 360 * s / starts])
                _thread_ridge(r_major, pitch, lead, -lead - pitch, h + pitch, steps, into);
        }
        if (taper > 0) rotate_extrude($fn = steps)           // flat ends, each chamfered at 45 degrees; clear of the crests between
            let (out = max(0.01, min(1, h / 2 - taper)))
            polygon([[0, 0], [r_major - taper, 0], [r_major + out, taper + out], [r_major + out, h - taper - out], [r_major - taper, h], [0, h]]);
        else cylinder(r = r_major + 1, h = h, $fn = steps);
    }
}

// SOLID: a threaded rod or neck of outside diameter d, standing on Z = 0.
module thread_rod(d, pitch, h, starts = 1, taper, steps = 72) {
    p = is_undef(pitch) ? thread_pitch(d) : pitch;
    assert(d > 2.5 * thread_depth(p), str("thread_rod: a pitch of ", p, " mm is too coarse for a diameter of ", d, " mm"));
    _thread_body(d / 2, p, h, starts, steps, is_undef(taper) ? thread_depth(p) : taper);
}

// CUTTER: the hole a thread_rod(d, pitch) screws into, `fit` bigger on the radius. It runs from Z = 0 to Z = h
// and a hair past both ends, so it cuts cleanly through a face. taper > 0 widens the mouth at Z = 0 to lead
// the rod in.
module thread_cut(d, pitch, h, fit = 0.35, starts = 1, taper = 0, steps = 72) {
    p = is_undef(pitch) ? thread_pitch(d) : pitch;
    assert(d > 2.5 * thread_depth(p), str("thread_cut: a pitch of ", p, " mm is too coarse for a diameter of ", d, " mm"));
    translate([0, 0, -0.01]) _thread_body(d / 2 + fit, p, h + 0.02, starts, steps, 0);
    if (taper > 0) translate([0, 0, -0.01])
        cylinder(r1 = d / 2 + fit + 0.01, r2 = d / 2 + fit - taper, h = taper + 0.01, $fn = steps);
}
