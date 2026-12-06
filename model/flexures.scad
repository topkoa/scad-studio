// Flexures: plastic that bends on purpose. For now, the living hinge: a thin strip joining two stiff parts,
// printed with them in one piece, that folds where a pin hinge would turn.
//
//     use <flexures.scad>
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
