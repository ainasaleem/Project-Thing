
from abc import ABC, abstractmethod


class Motor(ABC):

    def __init__(self):
        self._angle = 0

    @property
    def angle(self):
        return self._angle

    @abstractmethod
    def set_angle(self, angle):
        pass


class SimulatedMotor(Motor):

    def __init__(self):
        super().__init__()

    def set_angle(self, angle):

        if not isinstance(angle, (int, float)) or isinstance(angle, bool):
            raise TypeError("Motor angle must be a number")

        if not 0 <= angle <= 90:
            raise ValueError(
                "Motor angle must be between 0 and 90 degrees"
            )

        self._angle = angle

        print(f"Motor moved to {angle} degrees")
