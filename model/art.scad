// Text and SVG artwork on the faces of parts: raised, cut in, or inlaid in another filament.
//
//     use <art.scad>
//
// 1. Make the artwork flat (2D):
//        art_text2d("Hello", size = 8)                       text, centred on the origin
//        art_text_ring2d("ROUND AND ROUND", r = 20, size = 5) text along a circle
//        art_svg2d("art/logo.svg", width = 30)               an SVG file (path from the model folder), centred
//
// 2. Put it on a face. pos is a point on the surface; face says which way the surface looks:
//    "top" (+Z), "bottom" (-Z), "front" (-Y), "back" (+Y), "right" (+X), "left" (-X), or a [rx, ry, rz] rotation.
//    The artwork reads upright and the right way round from outside. spin turns it in its own plane.
//
//        art_raised(pos, face, height) <2D>;     stands proud of the surface      -> union() it with the part
//        art_cut(pos, face, depth)     <2D>;     cutter for a pocket or engraving -> difference() it from the part
//        art_id(pos, face, "B", size = 4);       a small engraved part ID         -> difference() it from the part
//        art_fill(pos, face, depth)    <2D>;     exactly fills that pocket        -> its own part (an inlay), in the
//                                                                                    manifest with "print_with"
//
// Use the same 2D module for art_cut and art_fill, so the pocket and the inlay cannot drift apart.
// Fonts: any font OpenSCAD can see. A font file in the model folder is made available with
// `use <art/MyFont.ttf>` in the file that draws the text. Check a font really is found with
// `python -m studio.art check --text "..." --font "..."`: OpenSCAD falls back to another font without saying so.

ART_FONT = "Liberation Sans:style=Bold";      // ships with OpenSCAD on every platform

module art_text2d(t, size = 8, font = ART_FONT, spacing = 1, halign = "center", valign = "center") {
    text(t, size = size, font = font, spacing = spacing, halign = halign, valign = valign);
}

// Text along a circle of radius r, in the band from r to r + size, like the lettering round a badge.
//   under = false: arcs over the top, centred on `at` degrees (90 = 12 o'clock), feet toward the centre
//   under = true:  arcs under the bottom, centred on `at` (use at = 270 for 6 o'clock), heads toward the centre
// Either way it reads left to right. pitch = degrees per letter (default: from the size; letters are spaced
// evenly, so wide and narrow letters look best in a fairly even font).
module art_text_ring2d(t, r, size = 6, font = ART_FONT, at = 90, pitch = 0, under = false) {
    step = pitch > 0 ? pitch : size * 0.95 / (r + size / 2) * 180 / PI;
    n = len(t);
    for (i = [0 : n - 1]) {
        a = (i - (n - 1) / 2) * step;
        if (under) rotate(at + a + 90) translate([0, -r]) text(t[i], size = size, font = font, halign = "center", valign = "top");
        else rotate(at - a - 90) translate([0, r]) text(t[i], size = size, font = font, halign = "center", valign = "baseline");
    }
}

// An SVG file, centred, scaled to `width` (or `height`; the other follows). Neither given: the file's own size.
// OpenSCAD fills every closed shape (even fill="none"), draws open paths at their stroke width, and ignores
// <text> and embedded pictures: `python -m studio.art check art/file.svg` says what will happen.
module art_svg2d(file, width = 0, height = 0) {
    if (width > 0 || height > 0) resize([width, height], auto = true) import(file, center = true);
    else import(file, center = true);
}

function art_rotation(face) =
    face == "top"    ? [0, 0, 0] :
    face == "bottom" ? [180, 0, 0] :
    face == "front"  ? [90, 0, 0] :
    face == "back"   ? [90, 0, 180] :
    face == "right"  ? [90, 0, 90] :
    face == "left"   ? [90, 0, -90] :
    is_list(face)    ? face :
    assert(false, str("art: unknown face ", face));

module art_place(pos, face, spin = 0) {
    translate(pos) rotate(art_rotation(face)) rotate(spin) children();
}

module art_raised(pos, face = "top", height = 0.6, spin = 0) {
    art_place(pos, face, spin) translate([0, 0, -0.01]) linear_extrude(height + 0.01) children();
}

module art_cut(pos, face = "top", depth = 0.6, spin = 0) {
    art_place(pos, face, spin) translate([0, 0, -depth]) linear_extrude(depth + 1) children();
}

// A small engraved ID (a letter or a short code) that tells loose parts apart: a cutter, like art_cut.
// `python -m studio.ids` suggests a hidden spot and a size for every part.
module art_id(pos, face = "bottom", t = "A", size = 4, depth = 0.4, spin = 0) {
    art_cut(pos, face, depth, spin) art_text2d(t, size = size);
}

module art_fill(pos, face = "top", depth = 0.6, spin = 0) {
    art_place(pos, face, spin) translate([0, 0, -depth]) linear_extrude(depth) children();
}
