from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from midirep.settings import Settings, SettingsError, settings_from_config

DEFAULT_CONFIG = Path(__file__).parent.parent / "src" / "midirep" / "config.json"


def test_the_shipped_config_matches_the_defaults() -> None:
    assert settings_from_config(json.loads(DEFAULT_CONFIG.read_text())) == Settings()


def test_by_default_cards_are_graded_by_tries_and_any_key_moves_on() -> None:
    defaults = settings_from_config({})
    assert defaults.auto_grade is True
    assert defaults.auto_advance == "key"
    assert (
        defaults.auto_grade_first_try,
        defaults.auto_grade_second_try,
        defaults.auto_grade_after_mistakes,
    ) == ("good", "hard", "again")
    assert defaults.play_sound is True


def test_missing_keys_use_the_defaults() -> None:
    assert settings_from_config({"chord_window_ms": 50}) == Settings(chord_window_ms=50)


def test_bindings_are_note_names_and_blank_means_unbound() -> None:
    settings = settings_from_config({"bindings": {"reveal": "A0", "good": "b0", "easy": " "}})
    assert settings.bindings == {"reveal": 21, "good": 23}


@pytest.mark.parametrize(
    "config",
    [
        {"exact_octave": "yes"},
        {"chord_window_ms": -1},
        {"chord_window_ms": 1.5},
        {"auto_advance_delay_ms": True},
        {"auto_grade_first_try": "perfect"},
        {"auto_grade_second_try": 2},
        {"auto_advance": "never"},
        {"play_sound": "loud"},
        {"device": 3},
        {"bindings": []},
        {"bindings": {"skip": "A0"}},
        {"bindings": {"good": "H9"}},
        {"bindings": {"good": 21}},
        {"bindings": {"good": "A0", "again": "A0"}},
    ],
)
def test_bad_values_are_rejected(config: dict[str, Any]) -> None:
    with pytest.raises(SettingsError):
        settings_from_config(config)
