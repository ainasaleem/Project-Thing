from motor import SimulatedMotor


class Finger:

    def __init__(self, name):
        self.name = name
        self.motor = SimulatedMotor()
        self.angle = 0

    def bend(self):
        self.set_angle(90)

    def straighten(self):
        self.set_angle(0)

    def set_angle(self, angle):

        if angle < 0 or angle > 90:
            raise ValueError("Angle must be between 0 and 90 degrees")

        self.angle = angle
        self.motor.set_angle(angle)