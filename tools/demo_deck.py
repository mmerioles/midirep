"""`make deck`: build dist/midirep-demo.apkg, the demo deck as a file Anki can import.

It holds the same cards as Tools → midirep → Add demo deck, for people who would rather
download a deck than use the menu.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from anki.collection import Collection, DeckIdLimit, ExportAnkiPackageOptions
from anki_dev import ADDON_SOURCE, REPOSITORY

sys.path.insert(0, str(ADDON_SOURCE.parent))

from midirep.notetype import DEMO_DECK_NAME, add_demo_deck  # noqa: E402

DECK_FILE = REPOSITORY / "dist" / "midirep-demo.apkg"


def build(target: Path = DECK_FILE) -> int:
    """Write the deck file and return how many cards it holds."""
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        col = Collection(str(Path(folder) / "collection.anki2"))
        try:
            add_demo_deck(col)
            deck_id = col.decks.id(DEMO_DECK_NAME)
            assert deck_id is not None
            options = ExportAnkiPackageOptions(
                with_scheduling=False,
                with_deck_configs=False,
                with_media=False,
                # The older file format, so that older Anki versions can import it too.
                legacy=True,
            )
            return col.export_anki_package(
                out_path=str(target), options=options, limit=DeckIdLimit(deck_id)
            )
        finally:
            col.close()


if __name__ == "__main__":
    cards = build()
    print(f"wrote {DECK_FILE.relative_to(REPOSITORY)} with {cards} cards")
