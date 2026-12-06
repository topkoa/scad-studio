"""The real-hardware driver: what replaces the simulator's virtual one on the device.

    python -m studio.sim.run --hw

The rig hands this the same range- and speed-limited values the viewer draws, 50 times a second. Wiring comes
from each actuator's and indicator's "hw" field in model/studio.json.

This one is for a Raspberry Pi with a PCA9685 servo board (pip install adafruit-circuitpython-servokit) and a
single-colour LED on a GPIO pin (pip install gpiozero). Replace it with whatever the project really uses.
"""


class Driver:
    def __init__(self, manifest):
        from adafruit_servokit import ServoKit          # imported here so the simulator never needs it
        from gpiozero import PWMLED
        self.kit = ServoKit(channels=16)
        self.servos = {}
        for a in manifest.get("actuators", []):
            hw = a.get("hw", {})
            s = self.kit.servo[hw["channel"]]
            s.set_pulse_width_range(*hw.get("pulse_us", [500, 2500]))
            s.actuation_range = a["range"][1] - a["range"][0]
            self.servos[a["id"]] = (s, a["range"][0])
        self.leds = {i["id"]: PWMLED(i["hw"]["pin"]) for i in manifest.get("indicators", []) if "hw" in i}

    def write(self, actuator, value):
        servo, low = self.servos[actuator]
        servo.angle = value - low

    def led(self, indicator, colour):
        if indicator in self.leds:
            self.leds[indicator].value = max(colour) / 255      # one colour only: use the brightest channel

    def close(self):
        for servo, _ in self.servos.values():
            servo.angle = None                                  # stop driving: the servo goes limp
        for led in self.leds.values():
            led.off()
