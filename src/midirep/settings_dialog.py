"""The settings window."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from aqt.qt import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from aqt.utils import showWarning

from .midi.devices import DeviceStatus
from .pitch import pitch_from_midi
from .settings import ACTIONS, GRADES, SettingsError, settings_from_config

_ANY_DEVICE = "First one found"
_MAX_DELAY_MS = 60_000


class SettingsDialog(QDialog):
    def __init__(
        self,
        parent: QWidget,
        config: Mapping[str, Any],
        status: DeviceStatus,
        save: Callable[[dict[str, Any]], None],
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("midirep settings")
        self._save = save
        self._preferred_device = str(config.get("device", ""))

        self._device = QComboBox()
        self._connection = QLabel()
        self._played_key = QLabel("Press a key on your keyboard to see its name here.")
        self._exact_octave = QCheckBox("Require the written octave")
        self._chord_window = _milliseconds(config.get("chord_window_ms", 300))
        self._reveal_delay = _milliseconds(config.get("reveal_delay_ms", 700))
        self._auto_grade = QCheckBox("Grade cards automatically by the number of tries")
        self._first_try = _grade_choice(config.get("auto_grade_first_try", "good"))
        self._second_try = _grade_choice(config.get("auto_grade_second_try", "hard"))
        self._after_mistakes = _grade_choice(config.get("auto_grade_after_mistakes", "again"))
        self._advance = QComboBox()
        self._advance.addItem("when I press any key on the keyboard", "key")
        self._advance.addItem("after a delay", "timer")
        self._advance.setCurrentIndex(max(self._advance.findData(config.get("auto_advance")), 0))
        self._play_sound = QCheckBox("Play a piano sound for the keys I press")
        self._play_sound.setChecked(bool(config.get("play_sound", True)))
        self._advance_delay = _milliseconds(config.get("auto_advance_delay_ms", 1500))
        self._show_status = QCheckBox("Show the MIDI connection on cards")
        self._show_played = QCheckBox("Show the keys being held on cards")
        self._exact_octave.setChecked(bool(config.get("exact_octave", True)))
        self._auto_grade.setChecked(bool(config.get("auto_grade", True)))
        self._show_status.setChecked(bool(config.get("show_status", True)))
        self._show_played.setChecked(bool(config.get("show_played_notes", True)))
        saved_bindings = config.get("bindings", {})
        self._bindings = {
            action: QLineEdit(str(saved_bindings.get(action, ""))) for action in ACTIONS
        }
        for editor in self._bindings.values():
            editor.setPlaceholderText("not bound")

        layout = QVBoxLayout(self)
        layout.addWidget(
            _group(
                "MIDI keyboard",
                [("Device", self._device), ("", self._connection), ("", self._played_key)],
            )
        )
        layout.addWidget(
            _group(
                "Answers",
                [
                    ("", self._exact_octave),
                    ("Chord tolerance (ms, 0 = no limit)", self._chord_window),
                    ("Show answer after (ms)", self._reveal_delay),
                ],
            )
        )
        layout.addWidget(
            _group(
                "Automatic grading",
                [
                    ("", self._auto_grade),
                    ("Correct on the first try", self._first_try),
                    ("Correct on the second try", self._second_try),
                    ("Later, or not answered", self._after_mistakes),
                    ("Go to the next card", self._advance),
                    ("Delay (ms)", self._advance_delay),
                ],
            )
        )
        layout.addWidget(
            _group(
                "Keyboard keys as buttons (note names such as A0)",
                [(f"{action.capitalize()}", editor) for action, editor in self._bindings.items()],
            )
        )
        layout.addWidget(
            _group(
                "Display and sound",
                [("", self._show_status), ("", self._show_played), ("", self._play_sound)],
            )
        )
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.show_devices(status)

    def show_devices(self, status: DeviceStatus) -> None:
        """Called when devices come and go while the window is open."""
        chosen = self._chosen_device() if self._device.count() else self._preferred_device
        names = list(status.available)
        if chosen and chosen not in names:
            names.append(chosen)
        self._device.clear()
        self._device.addItem(_ANY_DEVICE, "")
        for name in names:
            self._device.addItem(name, name)
        self._device.setCurrentIndex(max(self._device.findData(chosen), 0))
        if status.error is not None:
            self._connection.setText(f"Problem: {status.error}")
        elif status.connected is not None:
            self._connection.setText(f"Connected to {status.connected}")
        else:
            self._connection.setText("No MIDI keyboard connected")

    def show_played_key(self, note: int) -> None:
        self._played_key.setText(f"Last key played: {pitch_from_midi(note).name.replace('♯', '#')}")

    def _chosen_device(self) -> str:
        return str(self._device.currentData() or "")

    def _accept(self) -> None:
        config: dict[str, Any] = {
            "device": self._chosen_device(),
            "exact_octave": self._exact_octave.isChecked(),
            "chord_window_ms": self._chord_window.value(),
            "reveal_delay_ms": self._reveal_delay.value(),
            "auto_grade": self._auto_grade.isChecked(),
            "auto_grade_first_try": self._first_try.currentText(),
            "auto_grade_second_try": self._second_try.currentText(),
            "auto_grade_after_mistakes": self._after_mistakes.currentText(),
            "auto_advance": self._advance.currentData(),
            "play_sound": self._play_sound.isChecked(),
            "auto_advance_delay_ms": self._advance_delay.value(),
            "show_status": self._show_status.isChecked(),
            "show_played_notes": self._show_played.isChecked(),
            "bindings": {
                action: editor.text().strip() for action, editor in self._bindings.items()
            },
        }
        try:
            settings_from_config(config)
        except SettingsError as error:
            showWarning(str(error), parent=self)
            return
        self._save(config)
        self.accept()


def _milliseconds(value: Any) -> QSpinBox:
    box = QSpinBox()
    box.setRange(0, _MAX_DELAY_MS)
    box.setSingleStep(50)
    box.setValue(int(value))
    return box


def _grade_choice(value: Any) -> QComboBox:
    box = QComboBox()
    box.addItems(list(GRADES))
    box.setCurrentText(str(value))
    return box


def _group(title: str, rows: list[tuple[str, QWidget]]) -> QGroupBox:
    group = QGroupBox(title)
    form = QFormLayout(group)
    for label, widget in rows:
        form.addRow(label, widget)
    return group
