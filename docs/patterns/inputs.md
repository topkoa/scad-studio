# Inputs: buttons, switches, sensors

**Use for** anything the code senses. In the viewer each input becomes a control you poke; on the device the
hardware driver feeds the real reading into the same id.

## Manifest

```json
"inputs": [
  {"id": "start",    "type": "button", "label": "Start"},
  {"id": "armed",    "type": "toggle", "label": "Armed", "value": 0},
  {"id": "distance", "type": "range",  "label": "Distance (mm)", "min": 0, "max": 2000, "value": 2000},
  {"id": "target_x", "type": "range",  "label": "Target left/right", "min": -1, "max": 1, "value": 0}
]
```

| Real thing | Type | Value in code |
|---|---|---|
| Push button, limit switch, beam break | `button` | 1 while held, else 0; `io.pressed(id)` once per press |
| Slide switch, jumper, "enabled" | `toggle` | 0 or 1 |
| Distance, light level, potentiometer, a tracked position | `range` | the number, in real units |

Use real units for sensors (mm, lux, degrees) so thresholds in the code mean something on the bench.

## Code

```python
if io.pressed("start"):                 # edge: fires once however long it's held
    io.set_mode("run")
if io.read("armed") and io.read("distance") < 600:
    io.set_mode("react")
aim = 90 + 60 * io.read("target_x")     # a "sensor" the user drags in the viewer
```

## On the device

The rig owns the input values; the hardware side pushes readings in with `rig.set_input(id, value)`. Give
the driver in `control/drivers_hw.py` a `poll(rig)` method; the rig calls it at the start of every tick:

```python
def poll(self, rig):
    rig.set_input("start", 1 if self.button.is_pressed else 0)
    rig.set_input("distance", self.sensor.distance * 1000)
```

`set_input` makes the `pressed` edge for you when a value goes from 0 to non-zero.

## Getting it right

- **Noisy sensors**: filter in the behaviour (`self.d += (raw - self.d) * 0.2`) and use two thresholds
  (react below 600, release above 800) so it doesn't chatter. You can reproduce chatter in the viewer by
  wiggling the slider across the threshold.
- **Start values** matter: a distance input that starts at 0 triggers "someone is close" at boot. Set
  `value` to the quiet state.
- **Scripted tests**: `python -m studio.sim.run --seconds 4 --press start`, or POST
  `/api/input {"id": "distance", "value": 300}` (as `Content-Type: application/json`) to a running viewer and
  read `/api/state`.
