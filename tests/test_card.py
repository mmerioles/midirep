from __future__ import annotations

import pytest

from midirep.card import CardError, card_spec, is_music_note


def fields(**values: str) -> dict[str, str]:
    return {"Notes": "", "Clef": "", "Mode": "", **values}


def test_a_note_type_with_the_music_fields_is_a_music_note() -> None:
    assert is_music_note(["Prompt", "Notes", "Clef", "Mode", "Extra"])


def test_ordinary_note_types_are_not_music_notes() -> None:
    assert not is_music_note(["Front", "Back"])
    assert not is_music_note(["Front", "Back", "Notes"])


def test_a_single_note_card() -> None:
    spec = card_spec(fields(Notes="F#4", Clef="treble", Mode="single"))
    assert spec.expected == frozenset({66})
    assert spec.clef == "treble"
    assert spec.mode == "single"
    assert spec.exact_octave is None
    assert spec.notation_on_question


def test_a_chord_card() -> None:
    spec = card_spec(fields(Notes="C4 E4 G4", Mode="chord"))
    assert spec.expected == frozenset({60, 64, 67})
    assert spec.mode == "chord"


def test_blank_mode_follows_the_number_of_notes() -> None:
    assert card_spec(fields(Notes="C4")).mode == "single"
    assert card_spec(fields(Notes="C4 E4")).mode == "chord"


@pytest.mark.parametrize(
    ("notes", "clef"), [("C4 G5", "treble"), ("B3 E2", "bass"), ("C3 E4", "grand")]
)
def test_blank_clef_fits_the_notes(notes: str, clef: str) -> None:
    assert card_spec(fields(Notes=notes)).clef == clef


def test_match_and_notation_side_are_read() -> None:
    spec = card_spec(fields(Notes="C4", Match="Pitch-Class", **{"Show Notation": "answer"}))
    assert spec.exact_octave is False
    assert not spec.notation_on_question
    assert card_spec(fields(Notes="C4", Match="exact")).exact_octave is True


def test_markup_left_by_the_anki_editor_is_ignored() -> None:
    spec = card_spec(fields(Notes="<div>C4&nbsp;E4<br></div>", Clef="treble<br>"))
    assert spec.expected == frozenset({60, 64})
    assert spec.clef == "treble"


@pytest.mark.parametrize(
    "bad",
    [
        fields(),
        fields(Notes="H4"),
        fields(Notes="C4 E4", Mode="single"),
        fields(Notes="C#4 Db4"),
        fields(Notes="C4", Clef="alto"),
        fields(Notes="C4", Mode="scale"),
        fields(Notes="C4", Match="loose"),
    ],
)
def test_fields_that_make_no_sense_are_rejected_with_a_message(bad: dict[str, str]) -> None:
    with pytest.raises(CardError) as error:
        card_spec(bad)
    assert str(error.value)
