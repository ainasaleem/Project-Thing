
from finger import Finger
from safety_controller import SafetyController


class RoboticHand:

    def __init__(self):
        self.thumb = Finger("Thumb")
        self.index = Finger("Index")
        self.middle = Finger("Middle")
        self.ring = Finger("Ring")
        self.pinky = Finger("Pinky")

        self.fingers = [
            self.thumb,
            self.index,
            self.middle,
            self.ring,
            self.pinky
        ]

        self.safety = SafetyController()

    def open_hand(self):
        self.move_hand([0, 0, 0, 0, 0])

    def close_hand(self):
        self.move_hand([90, 90, 90, 90, 90])

    def move_hand(self, angles):

        # Validate the complete gesture first
        self.safety.validate_gesture(angles)

        # Execute only after successful validation
        for finger, angle in zip(self.fingers, angles):
            finger.set_angle(angle)

    def show_status(self):
        for finger in self.fingers:
            print(f"{finger.name}: {finger.angle} degrees")



