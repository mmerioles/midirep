"""What a music card asks for, read from the fields of its note."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .pitch import Pitch, PitchError, parse_pitches

FIELD_PROMPT = "Prompt"
FIELD_NOTES = "Notes"
FIELD_CLEF = "Clef"
FIELD_MODE = "Mode"
FIELD_MATCH = "Match"
FIELD_SHOW_NOTATION = "Show Notation"
FIELD_EXPLANATION = "Explanation"
FIELDS = (
    FIELD_PROMPT,
    FIELD_NOTES,
    FIELD_CLEF,
    FIELD_MODE,
    FIELD_MATCH,
    FIELD_SHOW_NOTATION,
    FIELD_EXPLANATION,
)
# A note type counts as a music note type when it has these, whatever it is called.
REQUIRED_FIELDS = frozenset({FIELD_NOTES, FIELD_CLEF, FIELD_MODE})

CLEFS = ("treble", "bass", "grand")
MODES = ("single", "chord")
MIDDLE_C = 60


class CardError(ValueError):
    """The note's fields do not describe a card the add-on can ask."""


@dataclass(frozen=True)
class CardSpec:
    pitches: tuple[Pitch, ...]
    clef: str
    mode: str
    # None means "use the global setting".
    exact_octave: bool | None
    notation_on_question: bool

    @property
    def expected(self) -> frozenset[int]:
        return frozenset(pitch.midi for pitch in self.pitches)


def is_music_note(field_names: Iterable[str]) -> bool:
    return set(field_names) >= REQUIRED_FIELDS


def card_spec(fields: Mapping[str, str]) -> CardSpec:
    """Read a card from its note's fields. Blank optional fields get sensible defaults."""
    try:
        pitches = parse_pitches(_plain(fields.get(FIELD_NOTES, "")))
    except PitchError as error:
        raise CardError(f"{FIELD_NOTES}: {error}") from error
    if not pitches:
        raise CardError(f"{FIELD_NOTES} is empty. Write the notes to play, like C4 E4 G4.")
    if len({pitch.midi for pitch in pitches}) != len(pitches):
        raise CardError(f"{FIELD_NOTES} has the same key twice")

    mode = _choice(fields, FIELD_MODE, MODES, "single" if len(pitches) == 1 else "chord")
    if mode == "single" and len(pitches) != 1:
        raise CardError(f"{FIELD_MODE} is single but {FIELD_NOTES} has {len(pitches)} notes")

    match = _choice(fields, FIELD_MATCH, ("exact", "pitch-class"), "")
    side = _choice(fields, FIELD_SHOW_NOTATION, ("question", "answer"), "question")
    return CardSpec(
        pitches=pitches,
        clef=_choice(fields, FIELD_CLEF, CLEFS, _fitting_clef(pitches)),
        mode=mode,
        exact_octave=None if not match else match == "exact",
        notation_on_question=side == "question",
    )


def _plain(value: str) -> str:
    # Anki's editor stores fields as HTML, so typed text can come wrapped in these.
    for markup in ("<br>", "<br/>", "<br />", "&nbsp;", "<div>", "</div>"):
        value = value.replace(markup, " ")
    return value.strip()


def _choice(fields: Mapping[str, str], name: str, allowed: tuple[str, ...], default: str) -> str:
    value = _plain(fields.get(name, "")).lower()
    if not value:
        return default
    if value not in allowed:
        raise CardError(f"{name} is '{value}'. Use {' or '.join(allowed)}, or leave it blank.")
    return value


def _fitting_clef(pitches: tuple[Pitch, ...]) -> str:
    if all(pitch.midi >= MIDDLE_C for pitch in pitches):
        return "treble"
    if all(pitch.midi < MIDDLE_C for pitch in pitches):
        return "bass"
    return "grand"
