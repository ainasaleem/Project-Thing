
import json
import os


class FileManager:

    def __init__(self, filename):
        self.filename = filename

    def save_gesture(self, gesture):

        try:
            with open(self.filename, "r") as file:
                gestures = json.load(file)

        except (FileNotFoundError, json.JSONDecodeError):
            gestures = {}

        gestures[gesture.name] = gesture.angles

        os.makedirs(os.path.dirname(self.filename), exist_ok=True)

        with open(self.filename, "w") as file:
            json.dump(gestures, file, indent=4)

        print(f"{gesture.name} saved successfully!")

    def load_gestures(self):

        try:
            with open(self.filename, "r") as file:
                return json.load(file)

        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def delete_gesture(self, name):

        gestures = self.load_gestures()

        if name in gestures:
            del gestures[name]

            with open(self.filename, "w") as file:
                json.dump(gestures, file, indent=4)

            return True

        return False

    def get_gesture_data(self, name):

        gestures = self.load_gestures()

        if name not in gestures:
            raise KeyError(f"Gesture '{name}' was not found.")

        return gestures[name]