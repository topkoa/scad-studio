"""The real-hardware driver: what replaces the simulator's virtual one on the device.

    python -m studio.sim.run --hw

The rig hands this the same range- and speed-limited values the viewer draws, control.hz times a second.
Put wiring in each actuator's and indicator's "hw" field in model/studio.json (channel, pin, pulse widths)
and read it here from the manifest, so the code holds no magic numbers.

Fill in the three methods for the hardware this project uses. Import hardware libraries inside __init__, not
at the top of the file: the simulator and the checks import this package on a PC that doesn't have them.
See docs/patterns/hardware-driver.md for a servo-board example.
"""


class Driver:
    def __init__(self, manifest):
        self.actuators = {a["id"]: a for a in manifest.get("actuators", [])}
        self.indicators = {i["id"]: i for i in manifest.get("indicators", [])}
        raise NotImplementedError("control/drivers_hw.py: write the driver for this project's hardware")

    def write(self, actuator, value):
        """Send an actuator its new value (already inside its range, already speed-limited)."""

    def led(self, indicator, colour):
        """Set an indicator; colour is [r, g, b], each 0-255."""

    def close(self):
        """Called on exit: leave the hardware safe (servos limp, outputs off)."""
