// Shared dimensions for the model. Units mm. Front faces -Y, top is +Z, +X is the model's right.
// Every size lives here once; parts.scad and the manifest ("$name" values) read them.

box       = [80, 50, 30];   // outer size of the base
wall      = 2;
floor_t   = 2;
lid_t     = 3;

hinge_d   = 7;              // knuckle outer diameter
pin_d     = 3;
pin_fit   = 0.2;            // pin hole in the base knuckles: snug
pin_free  = 0.5;            // pin hole in the lid knuckle: turns freely
knuckle_w = 16;             // width of each of the three knuckles
knuckle_gap = 0.4;          // side gap between lid knuckle and base knuckles
tab       = [18, 6];        // thumb tab on the lid's front edge
mark      = [16, 0.6];      // star inlaid in the lid (model/art/star.svg), printed in a second filament: width, depth
mark_pos  = [0, -6];        // its centre on the lid (x, y)
foot      = [10, 1];        // grip pads in the underside of the base, printed in flexible filament: diameter, depth
foot_in   = 9;              // foot centres, in from each edge
label_text = "scad-studio";  // engraved on the front of the base
label     = [6, 0.6];       // its letter height, how deep it is cut
label_z   = 13;             // its height up the front wall

// The hinge axis runs along X, just behind the back wall, level with the middle of the lid.
hinge_pos = [0, box.y / 2 + hinge_d / 2 + 0.5, box.z + lid_t / 2];
