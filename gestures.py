
class Gesture:

        def __init__(self, name, angles):

            if not name.strip():
                raise ValueError("Gesture name cannot be empty.")

            if len(angles) != 5:
                raise ValueError("A gesture must contain exactly five angles.")

            for angle in angles:
                if not isinstance(angle, (int, float)):
                    raise ValueError("Angles must be numbers.")

                if not 0 <= angle <= 90:
                    raise ValueError("Angles must be between 0 and 90.")

            self.name = name.strip()
            self.angles = angles

        def execute(self, hand):
            hand.move_hand(self.angles)
            print(f"Gesture '{self.name}' executed successfully.")


class GestureEngine:

    def __init__(self, hand):
        self.hand = hand

    def execute_gesture(self, gesture):
        gesture.execute(self.hand)


class GestureLibrary:

    def __init__(self):
        self.gestures = {}

    def add_gesture(self, gesture):
        self.gestures[gesture.name] = gesture

    def get_gesture(self, name):
        return self.gestures.get(name)

    def list_gestures(self):
        return list(self.gestures.keys())

    def delete_gesture(self, name):
        if name in self.gestures:
            del self.gestures[name]
            return True

        return False
