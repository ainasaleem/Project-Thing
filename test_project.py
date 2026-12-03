"""
Project Thing - full project test suite

Run from the project folder:
    pip install pytest
    pytest -v test_project.py

Covers: Finger, SafetyController, RoboticHand, Gesture + FileManager,
HandVisualizer and the Streamlit dashboard (buttons, sliders, saving,
loading, freeze). Nothing here writes to your real data/gestures.json.
"""

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from finger import Finger
from safety_controller import SafetyController
from robotic_hand import RoboticHand
from gestures import Gesture
from file_manager import FileManager
from hand_visualizer import HandVisualizer

FINGERS = ["Thumb", "Index", "Middle", "Ring", "Pinky"]
PRESETS = {
    "Open Palm": [0, 0, 0, 0, 0],
    "Fist": [90, 90, 90, 90, 90],
    "Pointing": [90, 0, 90, 90, 90],
    "Pinch": [90, 90, 0, 0, 0],
}


# --------------------------------------------------------------------------
# Finger
# --------------------------------------------------------------------------
class TestFinger:
    def test_starts_straight_with_name(self):
        f = Finger("Index")
        assert f.name == "Index"
        assert f.angle == 0

    @pytest.mark.parametrize("angle", [0, 1, 45, 89, 90])
    def test_set_angle(self, angle):
        f = Finger("Index")
        f.set_angle(angle)
        assert f.angle == angle


# --------------------------------------------------------------------------
# SafetyController
# --------------------------------------------------------------------------
class TestSafety:
    @pytest.mark.parametrize("name,angles", PRESETS.items())
    def test_presets_are_valid(self, name, angles):
        SafetyController().validate_gesture(angles)  # must not raise

    @pytest.mark.parametrize("bad", [
        [91, 0, 0, 0, 0],
        [0, 0, 0, 0, 200],
        [-1, 0, 0, 0, 0],
    ])
    def test_out_of_range_rejected(self, bad):
        with pytest.raises((ValueError, TypeError)):
            SafetyController().validate_gesture(bad)

    @pytest.mark.parametrize("bad", [[], [0, 0, 0], [0] * 6])
    def test_wrong_length_rejected(self, bad):
        with pytest.raises((ValueError, TypeError)):
            SafetyController().validate_gesture(bad)

    @pytest.mark.parametrize("bad", [["a", 0, 0, 0, 0], [None, 0, 0, 0, 0], "12345"])
    def test_wrong_type_rejected(self, bad):
        with pytest.raises((ValueError, TypeError)):
            SafetyController().validate_gesture(bad)


# --------------------------------------------------------------------------
# RoboticHand
# --------------------------------------------------------------------------
class TestRoboticHand:
    def test_five_fingers_in_order(self):
        hand = RoboticHand()
        assert [f.name for f in hand.fingers] == FINGERS

    def test_open_and_close(self):
        hand = RoboticHand()
        hand.close_hand()
        assert [f.angle for f in hand.fingers] == [90] * 5
        hand.open_hand()
        assert [f.angle for f in hand.fingers] == [0] * 5

    @pytest.mark.parametrize("name,angles", PRESETS.items())
    def test_every_preset_moves_the_hand(self, name, angles):
        hand = RoboticHand()
        hand.move_hand(angles)
        assert [f.angle for f in hand.fingers] == angles

    def test_each_finger_moves_independently(self):
        for i in range(5):
            hand = RoboticHand()
            angles = [0] * 5
            angles[i] = 45
            hand.move_hand(angles)
            assert [f.angle for f in hand.fingers] == angles

    def test_rejected_gesture_changes_nothing(self):
        """Safety validation is all-or-nothing: no finger may move on a bad gesture."""
        hand = RoboticHand()
        hand.move_hand([10, 20, 30, 40, 50])
        with pytest.raises((ValueError, TypeError)):
            hand.move_hand([90, 90, 999, 90, 90])
        assert [f.angle for f in hand.fingers] == [10, 20, 30, 40, 50]


# --------------------------------------------------------------------------
# Gesture saving / loading
# --------------------------------------------------------------------------
class TestGestureStorage:
    def test_save_and_load_roundtrip(self, tmp_path):
        manager = FileManager(str(tmp_path / "gestures.json"))
        manager.save_gesture(Gesture("Rock Sign", [90, 0, 90, 90, 0]))
        assert manager.load_gestures()["Rock Sign"] == [90, 0, 90, 90, 0]

    def test_persists_across_new_manager(self, tmp_path):
        path = str(tmp_path / "gestures.json")
        FileManager(path).save_gesture(Gesture("Wave", [0, 10, 20, 30, 40]))
        assert "Wave" in FileManager(path).load_gestures()

    def test_multiple_gestures_kept(self, tmp_path):
        manager = FileManager(str(tmp_path / "gestures.json"))
        manager.save_gesture(Gesture("A", [1, 2, 3, 4, 5]))
        manager.save_gesture(Gesture("B", [5, 4, 3, 2, 1]))
        loaded = manager.load_gestures()
        assert set(loaded) >= {"A", "B"}

    def test_same_name_overwrites(self, tmp_path):
        manager = FileManager(str(tmp_path / "gestures.json"))
        manager.save_gesture(Gesture("A", [1, 1, 1, 1, 1]))
        manager.save_gesture(Gesture("A", [2, 2, 2, 2, 2]))
        assert manager.load_gestures()["A"] == [2, 2, 2, 2, 2]

    def test_empty_when_nothing_saved(self, tmp_path):
        manager = FileManager(str(tmp_path / "fresh.json"))
        assert not manager.load_gestures()

    def test_loaded_gesture_passes_safety(self, tmp_path):
        manager = FileManager(str(tmp_path / "gestures.json"))
        manager.save_gesture(Gesture("Pose", [10, 20, 30, 40, 50]))
        SafetyController().validate_gesture(manager.load_gestures()["Pose"])


# --------------------------------------------------------------------------
# 3D visualizer
# --------------------------------------------------------------------------
class TestVisualizer:
    @pytest.mark.parametrize("name,angles", PRESETS.items())
    def test_builds_a_figure_for_every_preset(self, name, angles):
        fig = HandVisualizer().create_hand(angles)
        assert len(fig.data) >= 3
        for trace in fig.data:
            assert len(trace.x) == len(trace.y) == len(trace.z) > 0

    def test_bad_input_is_clamped_not_crashing(self):
        fig = HandVisualizer().create_hand([-50, 500, "x", None, 45.5])
        assert len(fig.data) >= 3

    def test_short_input_is_padded(self):
        assert len(HandVisualizer().create_hand([10, 20]).data) >= 3

    @pytest.mark.parametrize("slider", range(0, 91, 5))
    def test_joint_limits_and_coupling(self, slider):
        mcp, pip, dip = HandVisualizer.finger_joint_angles(slider)
        assert 0 <= mcp <= 90
        assert 0 <= pip <= 100
        assert 0 <= dip <= 70
        assert dip <= pip

    def test_fist_geometry_differs_from_open(self):
        viz = HandVisualizer()
        open_z = max(max(t.z) for t in viz.create_hand([0] * 5).data)
        fist_z = max(max(t.z) for t in viz.create_hand([90] * 5).data)
        assert open_z > fist_z  # fingers curl down from full extension


# --------------------------------------------------------------------------
# Streamlit dashboard
# --------------------------------------------------------------------------
@pytest.fixture
def app(tmp_path, monkeypatch):
    """Dashboard running in a temp folder so the real gestures.json is untouched."""
    from streamlit.testing.v1 import AppTest

    (tmp_path / "data").mkdir()
    monkeypatch.chdir(tmp_path)
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=90)
    at.run()
    assert not at.exception, at.exception
    return at


def _button(at, text):
    return next(b for b in at.button if text in b.label)


def _sliders(at):
    return [s.value for s in at.slider]


class TestDashboard:
    def test_loads_with_five_sliders_at_zero(self, app):
        assert _sliders(app) == [0] * 5

    @pytest.mark.parametrize("name,angles", PRESETS.items())
    def test_preset_buttons(self, app, name, angles):
        _button(app, name).click()
        app.run()
        assert not app.exception, app.exception
        assert _sliders(app) == angles
        assert [f.angle for f in app.session_state["hand"].fingers] == angles

    @pytest.mark.parametrize("index", range(5))
    def test_each_slider_is_independent(self, app, index):
        app.slider[index].set_value(60).run()
        assert not app.exception, app.exception
        expected = [0] * 5
        expected[index] = 60
        assert [f.angle for f in app.session_state["hand"].fingers] == expected

    def test_save_then_execute_custom_gesture(self, app):
        app.slider[1].set_value(30).run()
        app.slider[3].set_value(75).run()
        app.text_input(key="gesture_name").set_value("Custom One").run()
        _button(app, "Save current pose").click()
        app.run()
        assert not app.exception, app.exception

        _button(app, "Open Palm").click()
        app.run()
        assert _sliders(app) == [0] * 5

        _button(app, "Execute gesture").click()
        app.run()
        assert not app.exception, app.exception
        assert _sliders(app) == [0, 30, 0, 75, 0]

    def test_saving_without_a_name_warns(self, app):
        _button(app, "Save current pose").click()
        app.run()
        assert not app.exception, app.exception
        assert any("gesture name" in w.value for w in app.warning)

    def test_freeze_stops_recording_and_resume_restarts(self, app):
        app.slider[0].set_value(20).run()
        recorded = len(app.session_state["history"])
        _button(app, "Freeze").click()
        app.run()
        assert app.session_state["frozen"] is True
        app.slider[0].set_value(40).run()
        assert len(app.session_state["history"]) == recorded
        _button(app, "Resume").click()
        app.run()
        assert app.session_state["frozen"] is False

    def test_clear_empties_history(self, app):
        app.slider[0].set_value(20).run()
        _button(app, "Clear").click()
        app.run()
        assert len(app.session_state["history"]) <= 1