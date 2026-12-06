// Track: a loop of hinged links round two sprockets on a side plate, as on a tracked vehicle. Shows the tracks
// in drive.scad. Units mm. Front faces -Y, top is +Z. The axles run along Y; the track runs along X.

use <../../../model/drive.scad>           // in your own project: use <drive.scad>

part = "assembly";      // assembly | side | sprocket_a | sprocket_b | track | link

links    = 26;          // links in the loop
pitch    = 12;          // pin to pin
teeth    = 10;          // on each sprocket: even, and links - teeth even
track_w  = 20;
link_t   = 4;  
pin_d    = 1.75;        // a length of filament is the hinge pin
axle_d   = 5;           // posts on the side plate; the sprockets spin on them
axle_fit = 0.5;
side_t   = 4;           // thickness of the side plate
side_gap = 0.6;         // between plate and track
spare    = 3;           // the single printed link drawn on its own: which place in the loop (in the bottom run)

radius  = track_radius(pitch, teeth);
centres = track_centres(links, pitch, teeth);              // between the axles: the loop comes out exact
axle_z  = radius + link_t / 2 + 1.5 + 1;                   // so the grousers just clear Z = 0
axle_a  = [0, 0, axle_z];
axle_b  = [centres, 0, axle_z];

drive = 0;                                                  // joint: degrees the driving sprocket has turned
phase = drive / (360 / teeth);                              // how far the track has run, in links

studio_values = [["axle_a", axle_a], ["axle_b", axle_b], ["links", links], ["pin_len", track_w + 2]];
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

$fa = 4;
$fs = 0.4;

// The library draws the loop in the XY plane, axles along Z. Stood up: the loop in XZ, the track's width toward -Y.
module stood() { translate(axle_a) rotate([90, 0, 0]) children(); }

module side() {
    translate([0, side_gap, axle_z]) rotate([-90, 0, 0]) hull() {                       // the plate, behind the track
        cylinder(r = radius - 5, h = side_t);
        translate([centres, 0, 0]) cylinder(r = radius - 5, h = side_t);
    }
    for (x = [0, centres]) translate([x, side_gap + 0.01, axle_z]) rotate([90, 0, 0]) {
        cylinder(d = axle_d, h = track_w + side_gap);                                   // a post for each sprocket
        cylinder(d = axle_d + 5, h = side_gap - 0.2);                                   // and a collar that keeps it off the plate
    }
}

module sprocket(which, at_x) {
    stood() translate([at_x, 0, 0])
        track_sprocket(pitch, teeth, track_w, shaft = [axle_d, "round", 0], shaft_fit = axle_fit / 2,
                       turn = track_turn(which, links, teeth), link_t = link_t);
}
module sprocket_a() { sprocket("a", 0); }
module sprocket_b() { sprocket("b", centres); }

module one_link() { track_link(pitch, track_w, t = link_t, pin_d = pin_d); }
module track(run = 0) { stood() track_loop(links, pitch, teeth, phase = run, skip = [spare]) one_link(); }   // every link but one
module link(run = 0)  { stood() track_place(spare, links, pitch, teeth, phase = run) one_link(); }          // the one that is printed

module turned(at) { translate(at) rotate([0, -drive, 0]) translate(-at) children(); }

if (part == "side") side();
else if (part == "sprocket_a") sprocket_a();
else if (part == "sprocket_b") sprocket_b();
else if (part == "track") track();
else if (part == "link") link();
else if (part == "assembly") {
    color("#c9ced6") side();
    turned(axle_a) color("#e8c468") sprocket_a();
    turned(axle_b) color("#e8c468") sprocket_b();
    color("#33363b") { track(phase); link(phase); }         // OpenSCAD's own preview runs the track; the viewer draws it still
}
else assert(false, str("unknown part: ", part));
