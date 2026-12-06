# Microcontroller targets (Arduino, ESP32, Pico)

**Use for** models whose brain is a microcontroller rather than a Linux board.

The simulator runs Python. Two routes:

## Route 1: MicroPython / CircuitPython on the board

Behaviour code written to the rules in [behaviours.md](behaviours.md) (no sleeping, state on `self`,
everything through `io`) uses only `math` and plain Python, so it runs on MicroPython as it is. What you
write for the board is a small main loop standing in for the rig:

```python
# main.py on the board (sketch)
from control.main import Controller
io = BoardIO(manifest)          # read(), pressed(), write() with range + speed limiting, led(), mode, time
c = Controller(); c.setup(io)
while True:
    dt = io.wait_tick(1 / 50)
    io.poll_inputs()
    c.tick(dt, io)
    io.apply()                  # limit and send to the servos
```

Keep the limiting (clamp to `range`, at most `speed * dt` per tick) in `BoardIO.apply`, copied from
`studio/sim/rig.py`'s `tick`: it is about fifteen lines.

## Route 2: C++ firmware, with the Python as the executable spec

Get the behaviour right in the simulator first, where changing it takes seconds. Then port, keeping the
same shape so the two can be compared line by line:

| Python (simulator) | C++ (firmware) |
|---|---|
| `class Idle: enter(io), tick(dt, io)` | `struct Idle { void enter(IO&); void tick(float dt, IO&); };` |
| `io.write("arm_servo", v)` | `io.write(ARM_SERVO, v)` (an enum instead of strings) |
| `io.read`, `io.pressed`, `io.led`, `io.set_mode` | same names |
| rig: clamp + speed limit, then driver | same, in `IO::apply()`, then `servo.writeMicroseconds()` |
| manifest `range`, `speed`, `hz`, `hw` | a generated `config.h` |
| `self.t += dt` timers | `t += dt` (never `delay()`) |

Generate `config.h` from `model/studio.json` with a few lines of Python rather than typing the numbers
again; regenerate when the manifest changes.

To confirm the port, record the simulator (`python -m studio.sim.run --seconds 10 --press start` prints the
state each second) and compare with the firmware's serial log for the same inputs.

## Getting it right

- **Floats and `math`** are fine on 32-bit boards; on 8-bit AVR keep to `float` and avoid `double` tables.
- **Tick rate**: 50 Hz matches hobby servo frames. Use a timer or `millis()` comparison, not `delay`.
- **The viewer can't run C++.** After porting, the Python stays the reference: change behaviour there
  first, then mirror it.
