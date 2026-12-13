from __future__ import annotations

import pytest

from midirep.pitch import Pitch, PitchError, parse_pitch, parse_pitches, pitch_from_midi


def test_middle_c_is_midi_60() -> None:
    assert parse_pitch("C4").midi == 60


@pytest.mark.parametrize(
    ("text", "midi"),
    [("A0", 21), ("C8", 108), ("F#3", 54), ("Bb2", 46), ("c4", 60), ("C-1", 0), ("G9", 127)],
)
def test_note_names_map_to_midi_numbers(text: str, midi: int) -> None:
    assert parse_pitch(text).midi == midi


def test_enharmonic_spellings_share_a_key_but_not_a_staff_position() -> None:
    sharp, flat = parse_pitch("C#4"), parse_pitch("Db4")
    assert sharp.midi == flat.midi
    assert sharp.staff_step + 1 == flat.staff_step


def test_double_accidentals() -> None:
    assert parse_pitch("Cx4").midi == 62
    assert parse_pitch("C##4").midi == 62
    assert parse_pitch("Ebb4").midi == 62


def test_spelling_that_crosses_the_octave_keeps_its_written_octave() -> None:
    assert parse_pitch("Cb4").midi == 59
    assert parse_pitch("B#3").midi == 60


def test_a_midi_number_is_spelled_with_sharps() -> None:
    assert parse_pitch("61") == Pitch("C", 1, 4)
    assert pitch_from_midi(61).name == "C♯4"


def test_pitches_are_split_on_spaces_and_commas() -> None:
    assert [pitch.midi for pitch in parse_pitches("C4, E4  G4")] == [60, 64, 67]
    assert parse_pitches("  ") == ()


@pytest.mark.parametrize("text", ["H4", "C", "C#", "4C", "C4.5", "Cbbb4", "C10", "128"])
def test_text_that_is_not_a_pitch_is_rejected(text: str) -> None:
    with pytest.raises(PitchError):
        parse_pitch(text)
