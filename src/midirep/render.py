"""The HTML the add-on puts into a card: the staff, the expected notes and the live feedback."""

from __future__ import annotations

import html
import json
import re
from collections.abc import Iterable, Mapping

from .card import CardSpec
from .controller import View
from .evaluator import Feedback, Problem, Status
from .midi.devices import DeviceStatus
from .notation import NOTES_CLASS, note_layer, staff_svg
from .pitch import Pitch, pitch_from_midi
from .settings import Settings

LIVE_ELEMENT_ID = "midirep-live"
# Card templates carry this element; whatever it holds is only seen without the add-on.
PLACEHOLDER = re.compile(r'<div id="midirep">.*?</div>', re.DOTALL)

STYLE = """<style>
.midirep-staff svg { max-width: 100%; height: auto; }
.midirep-expected { margin: 0.2em 0; }
.midirep-played { min-height: 1.7em; margin: 0.3em 0; }
.midirep-key { display: inline-block; margin: 0 0.15em; padding: 0 0.6em;
  border: 1px solid currentColor; border-radius: 1em; font-size: 0.85em; }
.midirep-result { min-height: 1.4em; }
.midirep-good { color: #2e7d32; }
.midirep-bad { color: #c62828; }
.nightMode .midirep-good, .night_mode .midirep-good { color: #81c784; }
.nightMode .midirep-bad, .night_mode .midirep-bad { color: #ef9a9a; }
.midirep-note, .midirep-device { font-size: 0.65em; opacity: 0.65; }
.midirep-note { min-height: 1.4em; }
.midirep-error { color: #c62828; font-size: 0.8em; }
</style>"""

_PROBLEM_MESSAGES = {
    Problem.WRONG_NOTE: "Not quite. Try again.",
    Problem.NOT_TOGETHER: "Play the notes together. Try again.",
    Problem.INCOMPLETE: "Some notes were missing. Try again.",
}


def insert_block(card_html: str, block: str) -> str:
    """Put the block where the template's placeholder is, or at the end if it was removed."""
    if PLACEHOLDER.search(card_html):
        return PLACEHOLDER.sub(lambda _: block, card_html, count=1)
    return card_html + block


def card_block(spec: CardSpec, is_answer: bool, live: str) -> str:
    parts = [STYLE, '<div class="midirep">']
    if is_answer or spec.notation_on_question:
        parts.append(f'<div class="midirep-staff">{staff_svg(spec.pitches, spec.clef)}</div>')
    if is_answer:
        names = " · ".join(pitch.name for pitch in spec.pitches)
        parts.append(f'<div class="midirep-expected">{html.escape(names)}</div>')
    parts.append(f'<div id="{LIVE_ELEMENT_ID}">{live}</div></div>')
    return "".join(parts)


def error_block(message: str) -> str:
    return f'{STYLE}<div class="midirep midirep-error">midirep: {html.escape(message)}</div>'


# The range of an 88-key piano, which the free-play staff always has room for.
_PIANO_RANGE = (pitch_from_midi(21), pitch_from_midi(108))


FREE_PLAY_NOTES = f"#midirep-free-play .{NOTES_CLASS}"
FREE_PLAY_KEYS = "#midirep-free-keys"
FREE_PLAY_DEVICE = "#midirep-free-device"


def free_play_parts(
    held: Iterable[int], device: DeviceStatus, midi_supported: bool
) -> dict[str, str]:
    """What changes in the free-play window, as HTML by the CSS selector it belongs in.

    Only the notes are redrawn, never the staff, so little of the window is repainted.
    """
    pitches = [pitch_from_midi(note) for note in sorted(held)]
    return {
        FREE_PLAY_NOTES: note_layer(staff_svg(pitches, "grand", room_for=_PIANO_RANGE)),
        FREE_PLAY_KEYS: "".join(
            f'<span class="midirep-key">{html.escape(pitch.name)}</span>' for pitch in pitches
        ),
        FREE_PLAY_DEVICE: _device_line(device, midi_supported),
    }


def free_play_html(held: Iterable[int], device: DeviceStatus, midi_supported: bool) -> str:
    """The free-play window's content: the held keys on a grand staff, and their names."""
    pitches = [pitch_from_midi(note) for note in sorted(held)]
    parts = free_play_parts(held, device, midi_supported)
    return (
        f'<div id="midirep-free-play" style="text-align: center; font-size: 20px">'
        f'<div class="midirep-staff">{staff_svg(pitches, "grand", room_for=_PIANO_RANGE)}</div>'
        f'<div class="midirep-played" id="midirep-free-keys">{parts[FREE_PLAY_KEYS]}</div>'
        f'<div id="midirep-free-device">{parts[FREE_PLAY_DEVICE]}</div></div>'
    )


def update_script(parts: Mapping[str, str]) -> str:
    """JavaScript that puts each piece of HTML into the element its selector names."""
    return (
        "(function(parts){for(var selector in parts){"
        "var element=document.querySelector(selector);"
        "if(element){element.innerHTML=parts[selector];}}})"
        f"({json.dumps(parts)});"
    )


def without_answer_anchor(card_html: str) -> str:
    """Stop Anki scrolling to the answer when it is revealed.

    Anki scrolls to the element with id "answer". On a music card the answer appears in
    place, so the scroll only makes a tall card jump.
    """
    return card_html.replace('id="answer"', "")


def live_html(
    spec: CardSpec,
    view: View | None,
    device: DeviceStatus,
    settings: Settings,
    midi_supported: bool,
) -> str:
    """The part of the block that changes while the user plays."""
    feedback = view.feedback if view is not None else Feedback(Status.WAITING)
    parts = []
    if settings.show_played_notes:
        parts.append(f'<div class="midirep-played">{_played_keys(spec, feedback)}</div>')
    parts.append(_result(feedback))
    # Always present, so that the line appearing does not push the page around.
    parts.append(f'<div class="midirep-note">{_grade_notice(view, settings)}</div>')
    if settings.show_status:
        parts.append(_device_line(device, midi_supported))
    return "".join(parts)


def _grade_notice(view: View | None, settings: Settings) -> str:
    if view is None or view.pending_grade is None:
        return ""
    grade = view.pending_grade.capitalize()
    if settings.auto_advance == "key":
        how = f"Grade: {grade}. Press any key on your keyboard for the next card."
    else:
        how = f"Grading as {grade} in {settings.auto_advance_delay_ms / 1000:g} s."
    return f"{how} Press a grade button to choose yourself."


def _played_keys(spec: CardSpec, feedback: Feedback) -> str:
    written = {pitch.midi: pitch for pitch in spec.pitches}
    keys = []
    for note in feedback.held:
        pitch: Pitch = written.get(note) or pitch_from_midi(note)
        style = "midirep-bad" if note in feedback.wrong else "midirep-good"
        keys.append(f'<span class="midirep-key {style}">{html.escape(pitch.name)}</span>')
    return "".join(keys)


def _result(feedback: Feedback) -> str:
    if feedback.status is Status.CORRECT:
        tries = feedback.mistakes + 1
        text = "Correct" if tries == 1 else f"Correct on try {tries}"
        return f'<div class="midirep-result midirep-good">{text}</div>'
    if feedback.problem is not None:
        message = _PROBLEM_MESSAGES[feedback.problem]
        return f'<div class="midirep-result midirep-bad">{message}</div>'
    return '<div class="midirep-result"></div>'


def _device_line(device: DeviceStatus, midi_supported: bool) -> str:
    if not midi_supported:
        text = "○ MIDI input is not supported on this operating system yet"
    elif device.error is not None:
        text = f"○ MIDI problem: {device.error}"
    elif device.connected is not None:
        text = f"● {device.connected}"
    else:
        text = "○ No MIDI keyboard connected"
    return f'<div class="midirep-device">{html.escape(text)}</div>'
