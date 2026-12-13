from __future__ import annotations

from pathlib import Path

from midirep.sound import SAMPLED_KEYS, note_script, setup_script

SOUNDS = Path(__file__).parent.parent / "src" / "midirep" / "sounds"
URL = "/_addons/midirep/sounds/"


def test_a_pressed_key_starts_its_note_with_its_force() -> None:
    assert note_script(URL, 60, True, 90).rstrip().endswith("window.midirepSound.on(60, 90);")


def test_a_released_key_stops_its_note() -> None:
    assert note_script(URL, 60, False, 0).rstrip().endswith("window.midirepSound.off(60);")


def test_the_piano_is_only_built_once_per_page() -> None:
    assert "window.midirepSound = window.midirepSound ||" in setup_script(URL)


def test_the_page_is_told_where_the_recordings_are() -> None:
    assert '"/_addons/midirep/sounds/"' in setup_script(URL)


def test_every_recording_the_page_asks_for_is_shipped() -> None:
    shipped = sorted(int(path.stem) for path in SOUNDS.glob("*.mp3"))
    assert shipped == list(SAMPLED_KEYS)


def test_no_key_of_a_piano_is_far_from_a_recording() -> None:
    for key in range(21, 109):
        assert min(abs(key - sampled) for sampled in SAMPLED_KEYS) <= 3
