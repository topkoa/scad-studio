"""Idle: the arm sways slowly, the light breathes blue. A button press starts a wave."""
import math


class Idle:
    def enter(self, io):
        self.t = 0.0

    def tick(self, dt, io):
        self.t += dt
        io.write("arm_servo", 90 + 12 * math.sin(self.t * 0.8))
        glow = int(40 + 30 * math.sin(self.t * 1.5))
        io.led("light", (0, glow, glow * 3))
        if io.pressed("wave"):
            io.set_mode("wave")
