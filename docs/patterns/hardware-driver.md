# Hardware driver: the same code on a real board

**Use for** running the simulated control software on a Raspberry Pi or other Linux board.
Working example: `examples/waver/control/drivers_hw.py`.

## What changes between simulator and device

Only the driver. `control/main.py` and the behaviours are untouched.

```
python -m studio.server                # PC: virtual driver, 3D viewer
python -m studio.sim.run --hw          # device: control/drivers_hw.py -> real servos
```

`studio.sim.run` needs only the Python standard library, so on the device: copy (or clone) the repository,
install the libraries your driver imports, run it. To start it at boot: `python -m studio.sim.service`
writes a systemd service file for this folder and prints the commands that install it.

## The driver

```python
class Driver:
    def __init__(self, manifest):                 # read wiring from each item's "hw" field
    def write(self, actuator, value):             # called every tick, value already limited
    def led(self, indicator, colour):             # [r, g, b], every tick
    def close(self):                              # leave things safe
    def poll(self, rig):                          # optional, every tick: rig.set_input("button", 1 or 0)
```

Wiring in the manifest, so there are no magic numbers in code:

```json
{"id": "arm_servo", "range": [0, 180], ..., "hw": {"channel": 0, "pulse_us": [500, 2500]}}
```

Servo board (PCA9685) with `adafruit-circuitpython-servokit`:

```python
from adafruit_servokit import ServoKit            # import inside __init__ in real code
kit = ServoKit(channels=16)
s = kit.servo[hw["channel"]]
s.set_pulse_width_range(*hw["pulse_us"])
s.angle = value
```

Direct GPIO servo or LED with `gpiozero`: `AngularServo(pin, min_angle=0, max_angle=180)`, `PWMLED(pin)`.

## Getting it right

- **Import hardware libraries inside `__init__`**, never at the top of the file. The PC imports the
  `control` package too, and must not need them.
- **`write` is called 50 times a second per actuator.** Skip the bus write when the value hasn't changed by
  more than a small step.
- **Calibrate per unit.** Hobby servos differ: adjust `pulse_us` until commanded 0 and 180 match the real
  ends, or add `"trim"` to `hw` and apply it here. `python -m studio.sim.calibrate <actuator> --hw` jogs one
  actuator by hand to find where the mechanism really stops: [first-power-up.md](first-power-up.md).
- **Direction.** If the real servo turns the other way from the viewer, flip it in the driver
  (`range_max - value`), not in the behaviours or the manifest's map.
- **Power.** Servos need their own supply (not the board's 5 V pin), with grounds joined.
- **Inputs** come in through `rig.set_input`; see [inputs.md](inputs.md).
