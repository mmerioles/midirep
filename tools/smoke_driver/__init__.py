"""An Anki add-on that checks midirep inside a real Anki on any operating system.

Unlike tools/e2e_driver it needs no MIDI device: it hands note bytes to the add-on at the
point where the operating system's MIDI backend would. So it shows that the add-on loads,
starts that system's backend, draws cards and grades them, but not that bytes arrive from
a real keyboard.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Any

from aqt import mw

sys.path.insert(0, str(Path(os.environ["MIDIREP_REPOSITORY"]) / "tools"))

from anki_script import (  # noqa: E402
    LIVE_TEXT,
    SCREENSHOTS,
    Run,
    Script,
    add_demo_deck_from_menu,
    check,
    check_piano_sound,
    last_ease,
    midirep_addon,
    open_from_menu,
    review_count,
    reviewer_state,
    run_after_profile_opens,
    screenshot,
    start_reviewing,
)

from midirep.notetype import DEMO_DECK_NAME  # noqa: E402
from midirep.pitch import parse_pitches  # noqa: E402

NOTE_ON, NOTE_OFF = 0x90, 0x80
WRONG_KEY = 30
REVIEWS = 4


def send(addon: Any, status: int, *notes: int) -> None:
    for note in notes:
        addon._bridge.message.emit(bytes([status, note, 90]), time.monotonic() * 1000)


def check_free_play(run: Run, addon: Any, card_notes: list[int]) -> Script:
    """Free play draws the held keys and keeps them away from the card behind it."""
    open_from_menu("Free play…")
    yield lambda: addon._free_play is not None
    web = addon._free_play._web
    yield 1000
    send(addon, NOTE_ON, 60, 64, *card_notes)
    yield 400
    held = len({60, 64, *card_notes})
    heads = yield (web, "document.querySelectorAll('.midirep-notehead').length")
    check(heads == held, f"free play should draw {held} notes, drew {heads}")
    names = yield (web, "document.querySelector('.midirep-played').innerText")
    check("C4" in names and "E4" in names, f"free play should name the keys, got {names!r}")
    addon._free_play.grab().save(str(SCREENSHOTS / f"free-play-{sys.platform}.png"))
    send(addon, NOTE_OFF, 60, 64, *card_notes)
    yield 300
    heads = yield (web, "document.querySelectorAll('.midirep-notehead').length")
    check(heads == 0, "free play should clear released keys")
    addon._free_play.close()
    yield lambda: addon._free_play is None
    yield 500
    check(reviewer_state() == "question", "playing in free play answered the card behind it")
    run.note("free play: drew and named the held keys, and the card behind did not react")


def script(run: Run) -> Script:
    addon = midirep_addon()
    check(addon._backend is not None, f"no MIDI backend was started on {sys.platform}")
    run.note(f"{sys.platform}: started {type(addon._backend).__name__}")
    run.note(f"devices found: {addon._device_status.available}")
    check(addon._device_status.error is None, f"MIDI error: {addon._device_status.error}")

    yield from add_demo_deck_from_menu()
    yield from start_reviewing(mw.col.decks.id(DEMO_DECK_NAME))

    for index in range(REVIEWS):
        before = review_count()
        showing = mw.reviewer._reps
        expected = [pitch.midi for pitch in parse_pitches(mw.reviewer.card.note()["Notes"])]
        staff = yield "document.querySelectorAll('.midirep-staff svg').length"
        check(staff == 1, "the question should show a staff")
        text = yield LIVE_TEXT
        check("not supported" not in text, f"the card says MIDI is unsupported: {text!r}")
        check("MIDI problem" not in text, f"the card reports a MIDI problem: {text!r}")
        if index == 0:
            screenshot(f"question-{sys.platform}")

        if index == 1:
            send(addon, NOTE_ON, WRONG_KEY)
            yield 200
            text = yield LIVE_TEXT
            check("Try again" in text, f"expected 'Try again', got {text!r}")
            send(addon, NOTE_OFF, WRONG_KEY)
            yield 1000
            check(reviewer_state() == "question", "a wrong note must not reveal the answer")

        send(addon, NOTE_ON, *expected)
        yield lambda: reviewer_state() == "answer"
        send(addon, NOTE_OFF, *expected)
        text = yield LIVE_TEXT
        check("Correct" in text, f"expected 'Correct', got {text!r}")
        if index == 0:
            yield 300
            screenshot(f"answer-{sys.platform}")
        # The default way on: the grade follows the number of tries, and any key submits it.
        yield 800
        check(review_count() == before, "the grade must wait for a key")
        send(addon, NOTE_ON, WRONG_KEY)
        send(addon, NOTE_OFF, WRONG_KEY)
        yield lambda: review_count() > before
        yield lambda: mw.reviewer._reps > showing and reviewer_state() == "question"
        yield 300
        check(review_count() == before + 1, f"card {index + 1} was not reviewed exactly once")
        earned = 2 if index == 1 else 3
        check(last_ease() == earned, f"Anki stored grade {last_ease()}, expected {earned}")
        if index == 0:
            yield from check_piano_sound(run)
            yield from check_free_play(run, addon, expected)
        run.note(f"card {index + 1}: played, revealed, graded, one review recorded")

    run.note(f"{REVIEWS} cards reviewed on {sys.platform}")


run_after_profile_opens(script)
