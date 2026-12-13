"""These run against a real Anki collection in a temporary folder."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from anki.collection import Collection

from midirep.card import FIELDS, card_spec, is_music_note
from midirep.notation import staff_svg
from midirep.notetype import DEMO_DECK_NAME, NOTE_TYPE_NAME, add_demo_deck, ensure_note_type


@pytest.fixture
def col(tmp_path: Path) -> Iterator[Collection]:
    collection = Collection(str(tmp_path / "collection.anki2"))
    yield collection
    collection.close()


def test_the_note_type_has_the_documented_fields(col: Collection) -> None:
    notetype = ensure_note_type(col)
    assert notetype["name"] == NOTE_TYPE_NAME
    assert tuple(col.models.field_names(notetype)) == FIELDS
    assert is_music_note(col.models.field_names(notetype))


def test_the_note_type_is_created_once(col: Collection) -> None:
    first = ensure_note_type(col)
    second = ensure_note_type(col)
    assert first["id"] == second["id"]
    assert len([name for name in col.models.all_names() if name == NOTE_TYPE_NAME]) == 1


def test_anki_built_in_note_types_are_not_music_notes(col: Collection) -> None:
    for notetype in col.models.all():
        assert not is_music_note(col.models.field_names(notetype))


def test_the_demo_deck_is_added_once(col: Collection) -> None:
    added = add_demo_deck(col)
    assert added > 10
    assert add_demo_deck(col) == 0
    assert len(col.find_cards(f'deck:"{DEMO_DECK_NAME}"')) == added


def test_every_demo_card_can_be_asked_and_drawn(col: Collection) -> None:
    add_demo_deck(col)
    modes = set()
    clefs = set()
    for note_id in col.find_notes(f'deck:"{DEMO_DECK_NAME}"'):
        spec = card_spec(dict(col.get_note(note_id).items()))
        assert staff_svg(spec.pitches, spec.clef).startswith("<svg")
        modes.add(spec.mode)
        clefs.add(spec.clef)
    assert modes == {"single", "chord"}
    assert clefs == {"treble", "bass", "grand"}


def test_cards_render_a_placeholder_for_the_add_on_to_fill(col: Collection) -> None:
    add_demo_deck(col)
    card = col.get_card(col.find_cards(f'deck:"{DEMO_DECK_NAME}"')[0])
    assert '<div id="midirep"></div>' in card.question()
    assert '<div id="midirep">C4</div>' in card.answer()
