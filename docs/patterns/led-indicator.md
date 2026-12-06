# Lights (indicators)

**Use for** LEDs and anything else that shows a colour: status lights, eyes, backlit panels.

## Model

Give the light its own part, even if it is only a lens or a diffuser, so the viewer has something to light:

```openscad
module lens() { translate(lens_pos) rotate([90, 0, 0]) cylinder(d = lens_d, h = 3.5); }
```

```json
"parts": [{"name": "lens", "label": "Light", "color": "#dfe6ee", "parent": "base", "kind": "bought"}],
"indicators": [{"id": "light", "part": "lens", "type": "rgb", "hw": {"pin": 18}}]
```

The part glows with whatever colour the code sets. Leave a pocket for it in the part it sits in (hole
diameter + 0.4 mm).

## Code

```python
io.led("light", "#30ff60")          # hex
io.led("light", (255, 120, 0))      # r, g, b 0-255
io.led("light", None)               # off

glow = int(60 + 50 * math.sin(self.t * 2))        # breathing
io.led("light", (0, glow, glow * 2))

io.led("light", "#ff0000" if self.t % 0.4 < 0.2 else None)   # blinking
```

## On the device

`drivers_hw.py`'s `led(indicator, colour)` receives `[r, g, b]` every tick. Single-colour LED: use the
brightest channel as PWM brightness. RGB LED: three PWM pins. Addressable strip (NeoPixel): set pixel(s) and
call show, but only when the colour changed, since strips are slow to update.

## Getting it right

- **Several LEDs behind one diffuser**: one indicator. Several separately visible lights: one part and one
  indicator each.
- **Brightness on screen is not brightness in a room.** Dim values (below about 40) look nearly black in
  the viewer and can be plenty in the dark.
- **Light pipes and diffusers**: 1-1.5 mm of white or natural filament diffuses well; print the wall in
  front of the LED thin instead of leaving a hole if it should glow rather than shine.
