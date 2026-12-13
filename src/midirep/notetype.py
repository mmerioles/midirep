"""The music note type and the demo deck. Uses only Anki's collection, not its GUI."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .card import (
    FIELD_CLEF,
    FIELD_EXPLANATION,
    FIELD_MATCH,
    FIELD_MODE,
    FIELD_NOTES,
    FIELD_PROMPT,
    FIELD_SHOW_NOTATION,
    FIELDS,
)

if TYPE_CHECKING:
    from anki.collection import Collection
    from anki.models import NotetypeDict

NOTE_TYPE_NAME = "midirep"
DEMO_DECK_NAME = "midirep demo"

# Without the add-on (on a phone, say) the placeholder is all there is, so the back
# of the card falls back to showing the notes as text.
_FRONT = """<div class="midirep-prompt">{{Prompt}}</div>
<div id="midirep"></div>"""
_BACK = """<div class="midirep-prompt">{{Prompt}}</div>
<div id="midirep">{{Notes}}</div>
{{#Explanation}}<hr id="answer">
<div class="midirep-explanation">{{Explanation}}</div>{{/Explanation}}"""
_STYLING = """.card {
  font-family: -apple-system, "Segoe UI", sans-serif;
  font-size: 22px;
  text-align: center;
}
.midirep-prompt { margin-bottom: 0.6em; }
.midirep-explanation { font-size: 0.8em; }
"""

_READ = "Play this note"
_READ_CHORD = "Play this chord"
# prompt, notes, clef, match, show notation, explanation
_DEMO_NOTES = [
    (_READ, "C4", "treble", "", "", "Middle C, on the first ledger line below the treble staff."),
    (_READ, "E4", "treble", "", "", "E, on the bottom line of the treble staff."),
    (_READ, "G4", "treble", "", "", "G, on the second line. The treble clef curls around it."),
    (_READ, "B4", "treble", "", "", "B, on the middle line of the treble staff."),
    (_READ, "F5", "treble", "", "", "F, on the top line of the treble staff."),
    (_READ, "A5", "treble", "", "", "A, on the first ledger line above the treble staff."),
    (_READ, "F#4", "treble", "", "", "F sharp: the black key just above F."),
    (_READ, "Bb4", "treble", "", "", "B flat: the black key just below B."),
    (_READ, "C3", "bass", "", "", "C, in the second space of the bass staff."),
    (_READ, "F3", "bass", "", "", "F, on the fourth line. The bass clef's dots sit around it."),
    (_READ, "G2", "bass", "", "", "G, on the bottom line of the bass staff."),
    (_READ, "E2", "bass", "", "", "E, on the first ledger line below the bass staff."),
    (_READ, "Eb3", "bass", "", "", "E flat: the black key just below E."),
    (_READ, "C4", "grand", "", "", "Middle C sits between the two staves of the grand staff."),
    (_READ_CHORD, "C4 E4 G4", "treble", "", "", "C major: C, E and G."),
    (_READ_CHORD, "F2 A2 C3", "bass", "", "", "F major: F, A and C."),
    (_READ_CHORD, "D4 F#4 A4", "treble", "", "", "D major: D, F sharp and A."),
    (_READ_CHORD, "C3 G3 E4", "grand", "", "", "C major spread across both hands."),
    (
        "Play a C major triad, anywhere",
        "C4 E4 G4",
        "treble",
        "pitch-class",
        "answer",
        "C, E and G in any octave and any order.",
    ),
    (
        "Play an A minor triad, anywhere",
        "A3 C4 E4",
        "grand",
        "pitch-class",
        "answer",
        "A, C and E in any octave and any order.",
    ),
    (
        "Play a G7 chord, anywhere",
        "G3 B3 D4 F4",
        "grand",
        "pitch-class",
        "answer",
        "G, B, D and F in any octave and any order.",
    ),
]


def ensure_note_type(col: Collection) -> NotetypeDict:
    """Return the music note type, creating it the first time."""
    existing = col.models.by_name(NOTE_TYPE_NAME)
    if existing is not None:
        return existing
    models = col.models
    notetype = models.new(NOTE_TYPE_NAME)
    for field_name in FIELDS:
        models.add_field(notetype, models.new_field(field_name))
    template = models.new_template("Play")
    template["qfmt"] = _FRONT
    template["afmt"] = _BACK
    models.add_template(notetype, template)
    notetype["css"] = _STYLING
    models.add(notetype)
    created = models.by_name(NOTE_TYPE_NAME)
    assert created is not None
    return created


def add_demo_deck(col: Collection) -> int:
    """Add the demo cards and return how many were added. Does nothing if the deck has cards."""
    deck_id = col.decks.id(DEMO_DECK_NAME)
    assert deck_id is not None
    if col.decks.card_count(deck_id, include_subdecks=True) > 0:
        return 0
    notetype = ensure_note_type(col)
    for prompt, notes, clef, match, show_notation, explanation in _DEMO_NOTES:
        note = col.new_note(notetype)
        note[FIELD_PROMPT] = prompt
        note[FIELD_NOTES] = notes
        note[FIELD_CLEF] = clef
        note[FIELD_MODE] = "single" if " " not in notes else "chord"
        note[FIELD_MATCH] = match
        note[FIELD_SHOW_NOTATION] = show_notation
        note[FIELD_EXPLANATION] = explanation
        col.add_note(note, deck_id)
    return len(_DEMO_NOTES)
