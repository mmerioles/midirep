from __future__ import annotations

from midirep.sound import note_script


def test_a_pressed_key_starts_its_note() -> None:
    assert note_script(60, True).rstrip().endswith("window.midirepSound.on(60);")


def test_a_released_key_stops_its_note() -> None:
    assert note_script(60, False).rstrip().endswith("window.midirepSound.off(60);")


def test_the_synth_is_only_built_once_per_page() -> None:
    assert "window.midirepSound = window.midirepSound ||" in note_script(60, True)
