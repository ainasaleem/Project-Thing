
class SafetyController:

    MIN_ANGLE = 0
    MAX_ANGLE = 90
    REQUIRED_FINGERS = 5

    @staticmethod
    def validate_angle(angle):

        if not isinstance(angle, (int, float)) or isinstance(angle, bool):
            raise TypeError("Angles must be numbers.")

        if not SafetyController.MIN_ANGLE <= angle <= SafetyController.MAX_ANGLE:
            raise ValueError(
                "Angles must be between 0 and 90 degrees."
            )

        return True

    @staticmethod
    def validate_gesture(angles):

        if not isinstance(angles, (list, tuple)):
            raise TypeError("Gesture angles must be a list or tuple.")

        if len(angles) != SafetyController.REQUIRED_FINGERS:
            raise ValueError(
                "A gesture must contain exactly five angles."
            )

        for angle in angles:
            SafetyController.validate_angle(angle)

        return True
