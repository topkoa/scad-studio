// Push button: a frame, a button and the spring between them, printed flat in one piece. Shows the flat spring
// in flexures.scad, and a joint whose travel comes from what the spring's plastic can take.
// Units mm. Front faces -Y, top is +Z. Modelled as printed: lying on the bed, the button sticking out of the front.

use <../../../model/flexures.scad>        // in your own project: use <flexures.scad>

part = "assembly";      // assembly | frame | spring | button

thick      = 4;         // everything is this thick: one flat print
wall       = 3;
frame_w    = 24;        // outside of the frame, x
button_w   = 10;        // the stem that comes out of the front
stick_out  = 4;         // how far the button stands proud of the frame
flange_w   = 16;        // the wide end inside, which stops the button coming out
flange_t   = 2;
fit        = 0.4;       // clearance round the button, each side
material   = "PETG";    // what it is printed in: sets how far the spring may be pressed
spring_w   = 14;
spring_t   = 1.2;       // thickness of each bar of the spring
spring_legs = 4;
spring_len = 15.6;

inside_w  = frame_w - 2 * wall;
flange_y  = wall + fit;                                     // front of the flange, at rest
spring_y  = flange_y + flange_t;                            // the spring starts on the back of the flange
frame_d   = spring_y + spring_len + wall;                   // outside of the frame, y

spring_pitch = flat_spring_pitch(spring_len, spring_legs);
// how far the button goes in: until it is flush, or until the spring has had enough, whichever comes first
travel = min(stick_out, flat_spring_travel(spring_w, spring_t, spring_legs, spring_pitch, material));
push   = flat_spring_rate(spring_w, spring_t, thick, spring_legs, material) * travel;       // newtons, fully pressed
flex_check("button spring", flat_spring_strain(spring_w, spring_t, spring_legs, travel), material);

press = 0;                                                  // joint: mm pressed in
studio_values = [["travel", travel], ["push_newtons", push]];
for (v = studio_values) echo(str("STUDIO ", v[0], "=", v[1]));

module frame() {
    difference() {
        translate([-frame_w / 2, 0, 0]) cube([frame_w, frame_d, thick]);
        translate([-inside_w / 2, wall, -1]) cube([inside_w, frame_d - 2 * wall, thick + 2]);
        translate([-button_w / 2 - fit, -1, -1]) cube([button_w + 2 * fit, wall + 2, thick + 2]);      // the slot the button runs in
    }
}

module button() {
    translate([-button_w / 2, -stick_out, 0]) cube([button_w, stick_out + flange_y + 0.01, thick]);
    translate([-flange_w / 2, flange_y, 0]) cube([flange_w, flange_t, thick]);
}

module spring() {
    flat_spring([0, spring_y, 0], length = spring_len, width = spring_w, t = spring_t, h = thick, legs = spring_legs);
}

if (part == "frame") frame();
else if (part == "spring") spring();
else if (part == "button") button();
else if (part == "assembly") {
    color("#c9ced6") frame();
    color("#33363b") spring();
    translate([0, press, 0]) color("#d86e6e") button();
}
else assert(false, str("unknown part: ", part));
