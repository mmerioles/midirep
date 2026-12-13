from __future__ import annotations

from midirep.card import card_spec
from midirep.controller import View
from midirep.evaluator import Feedback, Problem, Status
from midirep.midi.devices import DeviceStatus
from midirep.render import (
    FREE_PLAY_DEVICE,
    FREE_PLAY_KEYS,
    FREE_PLAY_NOTES,
    card_block,
    error_block,
    free_play_html,
    free_play_parts,
    insert_block,
    live_html,
    update_script,
    without_answer_anchor,
)
from midirep.settings import Settings

SPEC = card_spec({"Notes": "C#4 E4", "Clef": "treble", "Mode": "chord"})
HIDDEN = card_spec({"Notes": "C4", "Clef": "", "Mode": "", "Show Notation": "answer"})
PIANO = DeviceStatus(connected="Piano", available=("Piano",))


def live(
    feedback: Feedback | None = None,
    device: DeviceStatus = PIANO,
    settings: Settings | None = None,
    pending_grade: str | None = None,
    midi_supported: bool = True,
) -> str:
    view = None if feedback is None else View(feedback, pending_grade)
    return live_html(SPEC, view, device, settings or Settings(), midi_supported)


def test_the_block_replaces_the_placeholder_and_its_fallback_text() -> None:
    card = 'before<div id="midirep">C4 E4</div>after'
    assert insert_block(card, "<b>block</b>") == "before<b>block</b>after"


def test_the_block_goes_at_the_end_when_the_placeholder_is_gone() -> None:
    assert insert_block("card", "<b>block</b>") == "card<b>block</b>"


def test_the_question_shows_the_staff_but_not_the_note_names() -> None:
    block = card_block(SPEC, is_answer=False, live="")
    assert "<svg" in block
    assert "midirep-expected" not in block.split("</style>")[1]
    assert "C♯4" not in block


def test_the_answer_shows_the_staff_and_the_note_names_as_written() -> None:
    block = card_block(SPEC, is_answer=True, live="")
    assert "<svg" in block
    assert "C♯4 · E4" in block


def test_notation_can_be_kept_for_the_answer() -> None:
    assert "<svg" not in card_block(HIDDEN, is_answer=False, live="")
    assert "<svg" in card_block(HIDDEN, is_answer=True, live="")


def test_a_bad_card_shows_its_problem_safely() -> None:
    assert "Notes: &lt;b&gt;" in error_block("Notes: <b>")


def test_connection_status_is_shown() -> None:
    assert "● Piano" in live()
    assert "No MIDI keyboard connected" in live(device=DeviceStatus())
    assert "MIDI problem: busy" in live(device=DeviceStatus(error="busy"))
    assert "not supported" in live(midi_supported=False)


def test_a_device_name_cannot_inject_markup() -> None:
    assert "<img" not in live(device=DeviceStatus(connected="<img src=x>"))


def test_held_keys_are_shown_with_right_and_wrong_marked() -> None:
    html = live(Feedback(Status.WRONG, held=(61, 62), wrong=(62,), problem=Problem.WRONG_NOTE))
    assert '<span class="midirep-key midirep-good">C♯4</span>' in html
    assert '<span class="midirep-key midirep-bad">D4</span>' in html
    assert "Try again" in html


def test_correct_feedback_mentions_earlier_mistakes() -> None:
    assert ">Correct<" in live(Feedback(Status.CORRECT))
    assert "Correct on try 3" in live(Feedback(Status.CORRECT, mistakes=2))


def test_a_pending_grade_says_how_to_move_on() -> None:
    html = live(Feedback(Status.CORRECT), pending_grade="good")
    assert "Grade: Good. Press any key on your keyboard for the next card." in html


def test_a_pending_timed_grade_says_when() -> None:
    html = live(
        Feedback(Status.CORRECT), pending_grade="good", settings=Settings(auto_advance="timer")
    )
    assert "Grading as Good in 1.5 s" in html


def test_display_settings_hide_their_parts() -> None:
    quiet = Settings(show_status=False, show_played_notes=False)
    html = live(Feedback(Status.PARTIAL, held=(61,)), settings=quiet)
    assert "Piano" not in html
    assert "midirep-key" not in html


def test_free_play_draws_the_held_keys_on_a_grand_staff_and_names_them() -> None:
    page = free_play_html([64, 48, 61], PIANO, midi_supported=True)
    assert page.count('class="midirep-notehead"') == 3
    assert page.count('class="midirep-sharp"') == 1
    assert 'class="midirep-treble-clef"' in page and 'class="midirep-bass-clef"' in page
    assert ">C3<" in page and ">C♯4<" in page and ">E4<" in page
    assert "● Piano" in page


def test_free_play_with_no_keys_held_is_an_empty_staff() -> None:
    page = free_play_html([], DeviceStatus(), midi_supported=True)
    assert "midirep-notehead" not in page
    assert "No MIDI keyboard connected" in page


def test_free_play_updates_only_what_changed_places() -> None:
    before = free_play_parts([60], PIANO, midi_supported=True)
    after = free_play_parts([60, 64], PIANO, midi_supported=True)
    assert before[FREE_PLAY_DEVICE] == after[FREE_PLAY_DEVICE]
    assert after[FREE_PLAY_NOTES].count("midirep-notehead") == 2
    assert "clef" not in after[FREE_PLAY_NOTES]
    assert ">E4<" in after[FREE_PLAY_KEYS]


def test_the_free_play_page_has_a_place_for_every_part() -> None:
    page = free_play_html([], PIANO, midi_supported=True)
    assert 'id="midirep-free-play"' in page
    assert 'class="midirep-notes"' in page
    assert 'id="midirep-free-keys"' in page and 'id="midirep-free-device"' in page


def test_the_update_script_carries_html_safely() -> None:
    script = update_script({"#midirep-live": '<b class="x">"quoted" </script></b>'})
    assert "querySelector" in script
    assert '\\"quoted\\"' in script


def test_the_grade_line_keeps_its_place_when_empty() -> None:
    assert '<div class="midirep-note"></div>' in live(Feedback(Status.PARTIAL, held=(61,)))


def test_anki_is_not_asked_to_scroll_to_the_answer() -> None:
    assert without_answer_anchor('a<hr id="answer">b') == "a<hr >b"
