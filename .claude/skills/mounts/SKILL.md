---
name: mounts
description: Mount things inside a print - circuit boards on standoffs, boards slid into rails or card guides, snap latches, cable-tie anchors - using the mounts library, with screw access and hardware listed. Use when the user wants a board (Raspberry Pi, Pico, servo driver, perfboard, any PCB), module or component held in the model, mentions standoffs, PCB mounting, rails, clips or snap fits for a board, or tying cables down.
---

# Mounting boards and components

Library: `model/mounts.scad` (read its header). Example: `examples/controlbox`. Card:
`docs/patterns/electronics-bay.md`. Works with `fasteners.scad` (the holes) and `electrics.scad` (wire channels).

## 1. Ask, and measure

Which board, and **its real hole pattern**. The library's table (`RPI-ZERO`, `RPI-B`, `PICO`, `PCA9685`,
`PERF-5x7`) holds typical values; boards differ between makers and revisions. If the user has the board, ask
for the hole spacing, hole size and thickness; otherwise say the numbers are typical and suggest printing the
standoff pattern as a 1 mm plate first. A board not in the table: `holes = [[x, y], ...]` from its centre.

Also: which side the connectors are on (they need room and an opening), how tall the components are, and
whether it must come out again.

## 2. Pick the way of holding it

| Way | Use when | Library |
|---|---|---|
| Standoffs, screws into plastic | the default; few removals | `board_standoffs(..., kind = "thread")` + `board_standoff_holes` |
| Standoffs with heat-set inserts | it will come out often | `kind = "insert"` (posts get wider) |
| Locating pegs | something else holds it down (a lid, a latch) | `standoff(..., kind = "pin")` |
| Card guides | a board standing on edge, slid in | two `card_guide` on facing walls |
| Rails | a board lying flat, slid in from one end | two `card_rail`, slots facing |
| Snap latch | tool-free; one or two removals | `snap_latch` over the board's edge, pegs under it. Check it bends without breaking: `beam_strain` and `flex_check` in `flexures.scad` (`docs/patterns/springs.md`) |

## 3. Model it

```openscad
use <mounts.scad>
module tray() {
    difference() {
        union() { shell(); board_standoffs(floor_top, "top", board, h = board_h); tie_anchor(tie_pos, "top"); }
        board_standoff_holes(floor_top, "top", board, h = board_h);
    }
}
module controller() { board_blank(floor_top, "top", board, h = board_h, parts = 2, inset = 6); }   // the bought board
```

- `pos` is a point on the surface the mount stands on, `face` the way that surface looks (as in
  `fasteners.scad`); solids go in the `union()`, the `..._holes` cutters in the `difference()`.
- Show the board as a `"kind": "bought"` part (`add-part` skill) with `board_blank`: it is then collision
  checked and counted in the parts sheet. Give `parts` the real component height.
- Standoff height: room for the solder joints and anything under the board (3 mm at least), and for the
  screw: `h` no less than the screw's length into the post.
- Snap latches print upright and bend along their thin side: PETG or PLA, arm 1.6 mm, hook 1 to 1.5 mm. They
  are a guess until printed; say so.
- Points for screws and the manifest: `board_hole_points(pos, face, board, h = ...)`.

## 4. Declare, then check

- Screws: an `access` entry at `board_hole_points`, from the side the driver comes, with `"step"` set to the
  assembly step they are driven in, and a `hardware` line (`fasteners` skill).
- A board that slides or drops in: an `insertion` entry (`check` skill) along the way it goes.
- `python -m studio.check`, then a render from above. Look for: connectors with room to plug in, the screw
  heads clear of components, nothing under the board touching it.
- Cables: `wiring` skill.
