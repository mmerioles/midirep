"""Draw pitches on a staff as an SVG string. Whole notes only: cards ask for pitch, not rhythm."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .card import MIDDLE_C
from .glyphs import GLYPHS
from .pitch import Pitch

STAFF_SPACE = 10.0
_STEP = STAFF_SPACE / 2
_GLYPH_SCALE = STAFF_SPACE / 250
_STAFF_HEIGHT = 4 * STAFF_SPACE
_NOTEHEAD_WIDTH = GLYPHS["notehead"].width * _GLYPH_SCALE
_LEDGER_OVERHANG = 4.0
_ACCIDENTALS = {-2: "double_flat", -1: "flat", 1: "sharp", 2: "double_sharp"}
# Accidentals closer than this many staff steps would overlap in one column.
_ACCIDENTAL_CLEARANCE = 6
_GRAND_STAFF_GAP = 6 * STAFF_SPACE
_MARGIN = 8.0
# Room above and below a notehead for the accidental beside it.
_NOTE_CLEARANCE = 20.0
_CLEF_X = 6.0
_SCREEN_SCALE = 1.5
_ROOM_FOR_ACCIDENTAL_COLUMNS = 3
NOTES_CLASS = "midirep-notes"
_NOTES_OPEN = f'<g class="{NOTES_CLASS}">'
_NOTES_CLOSE = "</g></svg>"


@dataclass(frozen=True)
class _Staff:
    clef_glyph: str
    bottom_line_step: int
    # The staff line the clef glyph sits on, counted in steps above the bottom line.
    clef_line_offset: int
    clef_top: float
    clef_bottom: float
    bottom_line_y: float

    def y(self, step: int) -> float:
        return self.bottom_line_y - (step - self.bottom_line_step) * _STEP

    @property
    def top_line_y(self) -> float:
        return self.bottom_line_y - _STAFF_HEIGHT


def _treble(bottom_line_y: float) -> _Staff:
    # Bottom line is E4; the clef curls around the G line and overshoots the staff both ways.
    return _Staff("treble_clef", 30, 2, -14.0, 17.0, bottom_line_y)


def _bass(bottom_line_y: float) -> _Staff:
    # Bottom line is G2; the clef hangs from the F line and stays inside the staff.
    return _Staff("bass_clef", 18, 6, 0.0, 0.0, bottom_line_y)


def staff_svg(pitches: Sequence[Pitch], clef: str, room_for: Sequence[Pitch] = ()) -> str:
    """Draw `pitches` as one chord on a `treble`, `bass` or `grand` staff.

    The picture is sized as if the pitches in `room_for` were drawn too, so that a
    picture which is redrawn as notes change can keep one size. Everything that depends
    on the pitches is inside one group, which `note_layer` returns on its own.
    """
    ordered = sorted(pitches, key=lambda pitch: (pitch.staff_step, pitch.accidental))
    if clef == "treble":
        placed = [(_treble(0.0), ordered)]
    elif clef == "bass":
        placed = [(_bass(0.0), ordered)]
    elif clef == "grand":
        placed = [
            (_treble(0.0), [pitch for pitch in ordered if pitch.midi >= MIDDLE_C]),
            (
                _bass(_GRAND_STAFF_GAP + _STAFF_HEIGHT),
                [pitch for pitch in ordered if pitch.midi < MIDDLE_C],
            ),
        ]
    else:
        raise ValueError(f"unknown clef '{clef}'")

    columns = _accidental_columns(ordered)
    column_count = max(columns.values(), default=-1) + 1
    column_width = max(
        (GLYPHS[_ACCIDENTALS[pitch.accidental]].width * _GLYPH_SCALE for pitch in columns),
        default=0.0,
    )
    if room_for:
        # Fixed room for accidentals, so the notes stay put as accidentals come and go.
        column_count = max(column_count, _ROOM_FOR_ACCIDENTAL_COLUMNS)
        column_width = max(GLYPHS[name].width * _GLYPH_SCALE for name in _ACCIDENTALS.values())
    clef_width = GLYPHS["treble_clef"].width * _GLYPH_SCALE
    note_x = _CLEF_X + clef_width + 14 + column_count * (column_width + 2)
    shifted = _shifted_noteheads(ordered)
    width = note_x + _NOTEHEAD_WIDTH * (2 if shifted or room_for else 1) + 24

    parts: list[str] = []
    notes: list[str] = []
    top = min(staff.top_line_y + staff.clef_top for staff, _ in placed)
    bottom = max(staff.bottom_line_y + staff.clef_bottom for staff, _ in placed)
    for staff, staff_pitches in placed:
        parts.extend(_staff_lines(staff, width))
        parts.append(
            _glyph(
                staff.clef_glyph, _CLEF_X, staff.y(staff.bottom_line_step + staff.clef_line_offset)
            )
        )
        head_x = {
            pitch: note_x + (_NOTEHEAD_WIDTH - 1 if pitch in shifted else 0)
            for pitch in staff_pitches
        }
        notes.extend(_ledger_lines(staff, head_x))
        for pitch in staff_pitches:
            y = staff.y(pitch.staff_step)
            notes.append(_glyph("notehead", head_x[pitch], y))
            if pitch in columns:
                accidental_x = note_x - 3 - (columns[pitch] + 1) * (column_width + 2) + 2
                notes.append(_glyph(_ACCIDENTALS[pitch.accidental], accidental_x, y))
            top = min(top, y - _NOTE_CLEARANCE)
            bottom = max(bottom, y + _NOTE_CLEARANCE)
    if len(placed) > 1:
        parts.append(_line(0.5, placed[0][0].top_line_y, 0.5, placed[-1][0].bottom_line_y, 1.0))

    for staff, _ in placed:
        for pitch in room_for:
            if len(placed) == 1 or (pitch.midi >= MIDDLE_C) == (staff is placed[0][0]):
                y = staff.y(pitch.staff_step)
                top = min(top, y - _NOTE_CLEARANCE)
                bottom = max(bottom, y + _NOTE_CLEARANCE)
    top -= _MARGIN
    height = bottom + _MARGIN - top
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="music notation" '
        f'viewBox="0 {_number(top)} {_number(width)} {_number(height)}" '
        f'width="{_number(width * _SCREEN_SCALE)}" height="{_number(height * _SCREEN_SCALE)}" '
        f'fill="currentColor" stroke="currentColor" stroke-width="0">'
        + "".join(parts)
        + _NOTES_OPEN
        + "".join(notes)
        + _NOTES_CLOSE
    )


def note_layer(svg: str) -> str:
    """The part of a picture from `staff_svg` that changes with the pitches."""
    return svg.split(_NOTES_OPEN, 1)[1].rsplit(_NOTES_CLOSE, 1)[0]


def _accidental_columns(ordered: Sequence[Pitch]) -> dict[Pitch, int]:
    """Give each accidental a column left of the notes, 0 being nearest, so none overlap."""
    columns: dict[Pitch, int] = {}
    for pitch in reversed(ordered):
        if pitch.accidental == 0:
            continue
        column = 0
        while any(
            other_column == column
            and abs(other.staff_step - pitch.staff_step) < _ACCIDENTAL_CLEARANCE
            for other, other_column in columns.items()
        ):
            column += 1
        columns[pitch] = column
    return columns


def _shifted_noteheads(ordered: Sequence[Pitch]) -> set[Pitch]:
    """Notes a step apart cannot share a column, so the upper one moves to the right."""
    shifted: set[Pitch] = set()
    for lower, upper in zip(ordered, ordered[1:]):
        if upper.staff_step - lower.staff_step <= 1 and lower not in shifted:
            shifted.add(upper)
    return shifted


def _staff_lines(staff: _Staff, width: float) -> list[str]:
    return [
        _line(
            0,
            staff.bottom_line_y - line * STAFF_SPACE,
            width,
            staff.bottom_line_y - line * STAFF_SPACE,
            1.0,
        )
        for line in range(5)
    ]


def _ledger_lines(staff: _Staff, head_x: dict[Pitch, float]) -> list[str]:
    lines: list[str] = []
    top_line_step = staff.bottom_line_step + 8
    lowest = min((pitch.staff_step for pitch in head_x), default=staff.bottom_line_step)
    highest = max((pitch.staff_step for pitch in head_x), default=top_line_step)
    below = range(staff.bottom_line_step - 2, lowest - 1, -2)
    above = range(top_line_step + 2, highest + 1, 2)
    for ledger_step in (*below, *above):
        is_below = ledger_step < staff.bottom_line_step
        reached = [
            x
            for pitch, x in head_x.items()
            if (pitch.staff_step <= ledger_step if is_below else pitch.staff_step >= ledger_step)
        ]
        y = staff.y(ledger_step)
        lines.append(
            _line(
                min(reached) - _LEDGER_OVERHANG,
                y,
                max(reached) + _NOTEHEAD_WIDTH + _LEDGER_OVERHANG,
                y,
                1.4,
            )
        )
    return lines


def _glyph(name: str, x: float, y: float) -> str:
    scale = _number(_GLYPH_SCALE)
    return (
        f'<path class="midirep-{name.replace("_", "-")}" d="{GLYPHS[name].path}" '
        f'transform="translate({_number(x)} {_number(y)}) scale({scale} -{scale})"/>'
    )


def _line(x1: float, y1: float, x2: float, y2: float, thickness: float) -> str:
    return (
        f'<line x1="{_number(x1)}" y1="{_number(y1)}" x2="{_number(x2)}" y2="{_number(y2)}" '
        f'stroke-width="{_number(thickness)}"/>'
    )


def _number(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")
