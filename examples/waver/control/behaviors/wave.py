"""Wave: swing the arm side to side for a few seconds, light green, then go back to idle.

The "energy" input sets how fast. At high energy the code asks for swings the servo can't keep up with (its
speed is in the manifest), and the simulator shows what the arm really does then.
"""
import math

SWINGS = 4


class Wave:
    def enter(self, io):
        self.phase = 0.0

    def tick(self, dt, io):
        energy = io.read("energy")
        self.phase += dt * energy * 2 * math.pi * 1.2            # 1.2 swings a second at energy 1
        io.write("arm_servo", 90 + 75 * math.sin(self.phase))
        io.led("light", "#30ff60")
        if io.pressed("wave"):                                   # pressed again: keep going
            self.phase = 0.0
        if self.phase > SWINGS * 2 * math.pi:
            io.set_mode("idle")
