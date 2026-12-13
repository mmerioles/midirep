from __future__ import annotations

import re
import xml.etree.ElementTree as ET

import pytest

from midirep.notation import note_layer, staff_svg
from midirep.pitch import parse_pitches

SVG = "{http://www.w3.org/2000/svg}"


def draw(notes: str, clef: str) -> ET.Element:
    return ET.fromstring(staff_svg(parse_pitches(notes), clef))


def count(svg: ET.Element, glyph: str) -> int:
    return len(svg.findall(f".//{SVG}path[@class='midirep-{glyph}']"))


def ys(svg: ET.Element, glyph: str) -> list[float]:
    paths = svg.findall(f".//{SVG}path[@class='midirep-{glyph}']")
    return [float(re.split(r"[ ()]", path.get("transform", ""))[2]) for path in paths]


def xs(svg: ET.Element, glyph: str) -> list[float]:
    paths = svg.findall(f".//{SVG}path[@class='midirep-{glyph}']")
    return [float(re.split(r"[ ()]", path.get("transform", ""))[1]) for path in paths]


def ledger_lines(svg: ET.Element) -> list[float]:
    return sorted(
        float(line.get("y1", "0"))
        for line in svg.findall(f".//{SVG}line")
        if line.get("stroke-width") == "1.4"
    )


def staff_lines(svg: ET.Element) -> list[float]:
    return sorted(
        float(line.get("y1", "0"))
        for line in svg.findall(f".//{SVG}line")
        if line.get("stroke-width") == "1" and line.get("y1") == line.get("y2")
    )


def test_treble_staff_has_five_lines_one_clef_and_the_note() -> None:
    svg = draw("G4", "treble")
    assert len(staff_lines(svg)) == 5
    assert count(svg, "treble-clef") == 1
    assert count(svg, "bass-clef") == 0
    assert count(svg, "notehead") == 1


def test_notes_sit_on_the_right_line_of_the_treble_staff() -> None:
    lines = staff_lines(draw("E4", "treble"))
    assert ys(draw("E4", "treble"), "notehead") == [lines[-1]]
    assert ys(draw("F5", "treble"), "notehead") == [lines[0]]
    assert ys(draw("B4", "treble"), "notehead") == [lines[2]]


def test_notes_sit_on_the_right_line_of_the_bass_staff() -> None:
    lines = staff_lines(draw("G2", "bass"))
    assert count(draw("G2", "bass"), "bass-clef") == 1
    assert ys(draw("G2", "bass"), "notehead") == [lines[-1]]
    assert ys(draw("A3", "bass"), "notehead") == [lines[0]]


def test_a_space_is_halfway_between_two_lines() -> None:
    lines = staff_lines(draw("F4", "treble"))
    assert ys(draw("F4", "treble"), "notehead") == [(lines[-1] + lines[-2]) / 2]


@pytest.mark.parametrize(
    ("notes", "clef", "ledgers"),
    [
        ("E4", "treble", 0),
        ("D4", "treble", 0),
        ("C4", "treble", 1),
        ("A3", "treble", 2),
        ("G5", "treble", 0),
        ("A5", "treble", 1),
        ("C6", "treble", 2),
        ("E2", "bass", 1),
        ("C4", "bass", 1),
        ("C1", "bass", 5),
    ],
)
def test_ledger_lines(notes: str, clef: str, ledgers: int) -> None:
    assert len(ledger_lines(draw(notes, clef))) == ledgers


def test_middle_c_ledger_line_runs_through_the_note() -> None:
    svg = draw("C4", "treble")
    assert ledger_lines(svg) == ys(svg, "notehead")


@pytest.mark.parametrize(
    ("notes", "glyph"),
    [("F#4", "sharp"), ("Bb4", "flat"), ("Fx4", "double-sharp"), ("Bbb4", "double-flat")],
)
def test_accidentals_are_drawn_left_of_the_note(notes: str, glyph: str) -> None:
    svg = draw(notes, "treble")
    assert count(svg, glyph) == 1
    assert ys(svg, glyph) == ys(svg, "notehead")
    assert xs(svg, glyph)[0] < xs(svg, "notehead")[0]


def test_natural_notes_have_no_accidental() -> None:
    svg = draw("C4 E4 G4", "treble")
    assert count(svg, "sharp") + count(svg, "flat") == 0


def test_a_chord_draws_every_note_in_one_column() -> None:
    svg = draw("C4 E4 G4", "treble")
    assert count(svg, "notehead") == 3
    assert len(set(xs(svg, "notehead"))) == 1
    assert len(set(ys(svg, "notehead"))) == 3


def test_notes_a_step_apart_do_not_overlap() -> None:
    svg = draw("C4 D4", "treble")
    assert len(set(xs(svg, "notehead"))) == 2


def test_close_accidentals_get_their_own_columns() -> None:
    svg = draw("F#4 A#4", "treble")
    assert len(set(xs(svg, "sharp"))) == 2
    far_apart = draw("F#4 F#5", "treble")
    assert len(set(xs(far_apart, "sharp"))) == 1


def test_grand_staff_has_both_clefs_and_puts_notes_on_the_right_staff() -> None:
    svg = draw("C3 E4", "grand")
    lines = staff_lines(svg)
    assert len(lines) == 10
    assert count(svg, "treble-clef") == 1
    assert count(svg, "bass-clef") == 1
    low, high = sorted(ys(svg, "notehead"), reverse=True)
    assert high == lines[4]  # E4 is the bottom line of the upper staff
    assert lines[5] < low < lines[9]


def test_middle_c_on_a_grand_staff_hangs_below_the_upper_staff() -> None:
    svg = draw("C4", "grand")
    assert len(ledger_lines(svg)) == 1
    assert staff_lines(svg)[4] < ys(svg, "notehead")[0] < staff_lines(svg)[5]


def test_the_picture_is_tall_enough_for_its_notes() -> None:
    svg = draw("C1 C4", "bass")
    _, top, _, height = (float(number) for number in svg.get("viewBox", "").split())
    for y in ys(svg, "notehead"):
        assert top < y < top + height


def test_the_drawing_takes_its_colour_from_the_card() -> None:
    svg = draw("C4", "treble")
    assert svg.get("fill") == "currentColor"
    assert svg.get("stroke") == "currentColor"


def test_an_unknown_clef_is_refused() -> None:
    with pytest.raises(ValueError):
        staff_svg(parse_pitches("C4"), "alto")


def test_a_staff_with_room_for_a_range_only_differs_in_its_note_layer() -> None:
    piano = parse_pitches("A0 C8")
    frames = set()
    for notes in ("", "C4", "A0", "C8", "C#4 D4 E4", "Bbb2 C#3"):
        svg = staff_svg(parse_pitches(notes), "grand", room_for=piano)
        layer = note_layer(svg)
        assert (layer == "") == (notes == "")
        frames.add(svg.replace(layer, ""))
    assert len(frames) == 1


def test_the_note_layer_holds_the_notes_and_not_the_staff() -> None:
    layer = note_layer(staff_svg(parse_pitches("C#4"), "treble"))
    assert "midirep-notehead" in layer and "midirep-sharp" in layer and "<line" in layer
    assert "clef" not in layer


def test_a_staff_can_be_drawn_with_no_notes() -> None:
    svg = draw("", "grand")
    assert count(svg, "notehead") == 0
    assert len(staff_lines(svg)) == 10
