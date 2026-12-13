"""Pitches as written on a card: a letter, an accidental and an octave."""

from __future__ import annotations

import re
from dataclasses import dataclass

LETTERS = "CDEFGAB"
_SEMITONES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_ACCIDENTALS = {
    "": 0,
    "#": 1,
    "♯": 1,
    "b": -1,
    "♭": -1,
    "##": 2,
    "x": 2,
    "𝄪": 2,
    "bb": -2,
    "𝄫": -2,
}
_ACCIDENTAL_SIGNS = {-2: "𝄫", -1: "♭", 0: "", 1: "♯", 2: "𝄪"}
_SHARP_SPELLINGS = [
    ("C", 0),
    ("C", 1),
    ("D", 0),
    ("D", 1),
    ("E", 0),
    ("F", 0),
    ("F", 1),
    ("G", 0),
    ("G", 1),
    ("A", 0),
    ("A", 1),
    ("B", 0),
]
_PITCH_PATTERN = re.compile(r"^([A-Ga-g])(##|bb|[#♯b♭x𝄪𝄫]?)(-?\d+)$")
_SEPARATORS = re.compile(r"[\s,;]+")

MIDI_NOTE_MIN = 0
MIDI_NOTE_MAX = 127


class PitchError(ValueError):
    """The text is not a pitch this add-on can read."""


@dataclass(frozen=True)
class Pitch:
    letter: str
    accidental: int
    octave: int

    @property
    def midi(self) -> int:
        """MIDI note number, with middle C (C4) as 60."""
        return 12 * (self.octave + 1) + _SEMITONES[self.letter] + self.accidental

    @property
    def staff_step(self) -> int:
        """Position on the staff counted in lines and spaces up from C0."""
        return self.octave * 7 + LETTERS.index(self.letter)

    @property
    def name(self) -> str:
        return f"{self.letter}{_ACCIDENTAL_SIGNS[self.accidental]}{self.octave}"


def pitch_from_midi(note: int) -> Pitch:
    """Spell a MIDI note number, using sharps for the black keys."""
    if not MIDI_NOTE_MIN <= note <= MIDI_NOTE_MAX:
        raise PitchError(f"{note} is outside the MIDI range 0-127")
    letter, accidental = _SHARP_SPELLINGS[note % 12]
    return Pitch(letter, accidental, note // 12 - 1)


def parse_pitch(text: str) -> Pitch:
    """Read one pitch such as ``C4``, ``F#3``, ``Bb2`` or a MIDI number such as ``60``."""
    text = text.strip()
    if text.isdigit():
        return pitch_from_midi(int(text))
    match = _PITCH_PATTERN.match(text)
    if match is None:
        raise PitchError(f"'{text}' is not a note. Write notes like C4, F#3 or Bb2.")
    letter, accidental, octave = match.groups()
    pitch = Pitch(letter.upper(), _ACCIDENTALS[accidental], int(octave))
    if not MIDI_NOTE_MIN <= pitch.midi <= MIDI_NOTE_MAX:
        raise PitchError(f"'{text}' is outside the MIDI range")
    return pitch


def parse_pitches(text: str) -> tuple[Pitch, ...]:
    """Read pitches separated by spaces or commas. Empty text gives no pitches."""
    return tuple(parse_pitch(part) for part in _SEPARATORS.split(text.strip()) if part)
