"""The add-on's settings, read from Anki's add-on config and checked before use."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .pitch import PitchError, parse_pitch

ACTIONS = ("reveal", "again", "hard", "good", "easy")
EASE_BY_ACTION = {"again": 1, "hard": 2, "good": 3, "easy": 4}
GRADES = tuple(EASE_BY_ACTION)
# After an automatic grade: wait for any key on the MIDI keyboard, or for a delay.
ADVANCE_MODES = ("key", "timer")


class SettingsError(ValueError):
    """A setting has a value the add-on cannot use."""


@dataclass(frozen=True)
class Settings:
    device: str = ""
    exact_octave: bool = True
    chord_window_ms: int = 300
    reveal_delay_ms: int = 700
    auto_grade: bool = True
    auto_grade_first_try: str = "good"
    auto_grade_second_try: str = "hard"
    # The grade for a third try or later, and for a card revealed without an answer.
    auto_grade_after_mistakes: str = "again"
    auto_advance: str = "key"
    auto_advance_delay_ms: int = 1500
    play_sound: bool = True
    show_status: bool = True
    show_played_notes: bool = True
    bindings: Mapping[str, int] = field(default_factory=dict)


def settings_from_config(config: Mapping[str, Any]) -> Settings:
    """Build settings from the config dict Anki stores, rejecting values that make no sense."""
    defaults = Settings()
    return Settings(
        device=_typed(config, "device", str, defaults.device),
        exact_octave=_typed(config, "exact_octave", bool, defaults.exact_octave),
        chord_window_ms=_duration(config, "chord_window_ms", defaults.chord_window_ms),
        reveal_delay_ms=_duration(config, "reveal_delay_ms", defaults.reveal_delay_ms),
        auto_grade=_typed(config, "auto_grade", bool, defaults.auto_grade),
        auto_grade_first_try=_grade(config, "auto_grade_first_try", defaults.auto_grade_first_try),
        auto_grade_second_try=_grade(
            config, "auto_grade_second_try", defaults.auto_grade_second_try
        ),
        auto_advance=_advance(config.get("auto_advance", defaults.auto_advance)),
        play_sound=_typed(config, "play_sound", bool, defaults.play_sound),
        auto_grade_after_mistakes=_grade(
            config, "auto_grade_after_mistakes", defaults.auto_grade_after_mistakes
        ),
        auto_advance_delay_ms=_duration(
            config, "auto_advance_delay_ms", defaults.auto_advance_delay_ms
        ),
        show_status=_typed(config, "show_status", bool, defaults.show_status),
        show_played_notes=_typed(config, "show_played_notes", bool, defaults.show_played_notes),
        bindings=_bindings(config.get("bindings", {})),
    )


def _typed(config: Mapping[str, Any], key: str, kind: type, default: Any) -> Any:
    value = config.get(key, default)
    if not isinstance(value, kind):
        raise SettingsError(f"'{key}' must be a {kind.__name__}, not {value!r}")
    return value


def _duration(config: Mapping[str, Any], key: str, default: int) -> int:
    value = config.get(key, default)
    # bool is a subclass of int, and True is never a sensible number of milliseconds.
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise SettingsError(f"'{key}' must be a whole number of milliseconds, not {value!r}")
    return value


def _grade(config: Mapping[str, Any], key: str, default: str) -> str:
    value = config.get(key, default)
    if value not in GRADES:
        raise SettingsError(f"'{key}' must be one of {', '.join(GRADES)}, not {value!r}")
    return str(value)


def _advance(value: Any) -> str:
    if value not in ADVANCE_MODES:
        raise SettingsError(f"'auto_advance' must be one of {', '.join(ADVANCE_MODES)}")
    return str(value)


def _bindings(raw: Any) -> dict[str, int]:
    if not isinstance(raw, Mapping):
        raise SettingsError("'bindings' must map actions to notes")
    bindings: dict[str, int] = {}
    for action, note_name in raw.items():
        if action not in ACTIONS:
            raise SettingsError(f"'{action}' is not an action. Use {', '.join(ACTIONS)}.")
        if not isinstance(note_name, str):
            raise SettingsError(f"the key for '{action}' must be a note name such as A0")
        if not note_name.strip():
            continue
        try:
            note = parse_pitch(note_name).midi
        except PitchError as error:
            raise SettingsError(f"the key for '{action}': {error}") from error
        if note in bindings.values():
            raise SettingsError(f"{note_name} is bound to more than one action")
        bindings[action] = note
    return bindings
