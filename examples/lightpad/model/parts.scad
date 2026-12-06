// Lightpad: a plain block with printed wiring inside it. A capacitive touch pad and an LED, each wired to screw
// terminals (heat-set inserts) by traces in conductive filament. Two filaments: body, and conductor.
// Shows model/electrics.scad, the manifest's nets and loads, and `python -m studio.circuits`.
// Units mm. Front faces -Y, top is +Z.
use <../../../model/electrics.scad>       // in your own project: use <electrics.scad>
use <../../../model/fasteners.scad>

part = "assembly";      // assembly | body | traces

plate     = [60, 40, 8];        // the block
trace     = [3, 2];             // traces: width, height
trace_z   = 4;                  // height of their centre line in the block
screw     = "M3";               // terminals: heat-set inserts
term_y    = -13;                // terminals along the front edge
term_x    = [-20, 5, 22];       // touch, LED +, LED -
touch_at  = [-15, 7];           // touch pad centre
touch_d   = 16;
touch_cover = 1;                // plain plastic over the touch pad
led_at    = [15, 8];
led_d     = 5;
leg_span  = 7.62;               // LED legs bent out to this, so their two conductors stay well apart
leg_pad   = [4, 4];             // island round each leg: diameter, height

$fa = 4;
$fs = 0.3;

top     = plate.z;
term    = [for (x = term_x) [x, term_y, top]];                                  // where each insert goes in
led_top = [led_at.x, led_at.y, top];
legs    = led_leg_points(led_top, "top", leg_span, depth = top - trace_z);       // [left leg, right leg] at trace height
touch_c = [touch_at.x, touch_at.y, top];

// Values the manifest refers to as "$name" (model/studio.json): the pads of each net.
studio_values = [["term_touch", term[0]], ["term_plus", term[1]], ["term_minus", term[2]],
                 ["led_plus", legs[0]], ["led_minus", legs[1]], ["touch_pad", [touch_at.x, touch_at.y, top - touch_cover - 1]]];
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

function at_z(p, z) = [p.x, p.y, z];

// Every conductor, drawn once: the traces part is this, and the body has exactly this cut out of it.
module conductors() {
    for (t = term) terminal_pad(t, "top", screw);
    // touch: terminal, up the left side, into a thick disc under the surface
    trace([at_z(term[0], trace_z), [term_x[0], touch_at.y - touch_d / 2 + 2, trace_z]], trace.x, trace.y);
    touch_pad(touch_c, "top", d = touch_d, cover = touch_cover, h = top - touch_cover - trace_z + trace.y / 2);
    // LED +: terminal, back, across to the left leg
    trace([at_z(term[1], trace_z), [term_x[1], led_at.y, trace_z], legs[0]], trace.x, trace.y);
    // LED -: terminal, back, across to the right leg
    trace([at_z(term[2], trace_z), [term_x[2], led_at.y, trace_z], legs[1]], trace.x, trace.y);
    for (p = legs) pad(p, leg_pad.x, leg_pad.y);
}

// Everything cut into both the body and the conductors.
module cutters() {
    for (t = term) terminal_hole(t, "top", screw);
    led_seat(led_top, "top", d = led_d, leg_span = leg_span, leg_depth = top - 1);
}

module block() { translate([-plate.x / 2, -plate.y / 2, 0]) cube(plate); }

module body()   { difference() { block(); conductors(); cutters(); } }
module traces() { difference() { intersection() { block(); conductors(); } cutters(); } }

if (part == "body") body();
else if (part == "traces") traces();
else if (part == "assembly") {
    color("#33363b") traces();
    color("#e8e4d8", 0.45) body();          // see-through, and drawn last, so the wiring shows in the preview
}
else assert(false, str("unknown part: ", part));
