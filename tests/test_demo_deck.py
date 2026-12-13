from __future__ import annotations

import sys
from pathlib import Path

from anki.collection import Collection, ImportAnkiPackageRequest

sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))

import demo_deck  # noqa: E402

from midirep.card import card_spec, is_music_note  # noqa: E402
from midirep.notetype import DEMO_DECK_NAME  # noqa: E402


def test_the_deck_file_imports_into_a_fresh_collection_as_music_cards(tmp_path: Path) -> None:
    deck_file = tmp_path / "demo.apkg"
    exported = demo_deck.build(deck_file)

    col = Collection(str(tmp_path / "fresh.anki2"))
    try:
        col.import_anki_package(ImportAnkiPackageRequest(package_path=str(deck_file)))
        note_ids = col.find_notes(f'deck:"{DEMO_DECK_NAME}"')
        assert len(note_ids) == exported > 10
        for note_id in note_ids:
            note = col.get_note(note_id)
            assert is_music_note(note.keys())
            assert card_spec(dict(note.items())).pitches
        assert col.db is not None
        assert col.db.scalar("select count() from cards where queue != 0") == 0
    finally:
        col.close()
