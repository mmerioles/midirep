"""An Anki add-on that reviews cards by itself, to prove midirep works inside a real Anki.

tools/e2e.py installs it next to midirep in a throwaway Anki folder. It plays a software
MIDI keyboard, so everything from CoreMIDI to Anki's scheduler runs for real. Only the
physical keyboard and the human are missing.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from aqt import mw

sys.path.insert(0, str(Path(os.environ["MIDIREP_REPOSITORY"]) / "tools"))

from anki_script import (  # noqa: E402
    LIVE_TEXT,
    SCREENSHOTS,
    Run,
    Script,
    add_demo_deck_from_menu,
    check,
    last_ease,
    midirep_addon,
    review_count,
    reviewer_state,
    run_after_profile_opens,
    screenshot,
    start_reviewing,
)
from virtual_keyboard import VirtualKeyboard  # noqa: E402

from midirep.card import is_music_note  # noqa: E402
from midirep.notetype import DEMO_DECK_NAME, NOTE_TYPE_NAME  # noqa: E402
from midirep.pitch import parse_pitches  # noqa: E402

KEYBOARD_NAME = "midirep e2e keyboard"
REVEAL_KEY, AGAIN_KEY, HARD_KEY, GOOD_KEY = 21, 22, 24, 23
BINDINGS = {"reveal": "A0", "again": "A#0", "hard": "C1", "good": "B0", "easy": ""}
WRONG_KEY = 30
MANUAL_REVIEWS = 14
TIMED_REVIEWS = 22
TOTAL_REVIEWS = 26


def script(run: Run) -> Script:
    addon = midirep_addon()
    keyboard = VirtualKeyboard(KEYBOARD_NAME)
    yield lambda: addon._device_status.connected == KEYBOARD_NAME
    run.note("the add-on connected to the virtual keyboard by itself")

    config = mw.addonManager.getConfig("midirep")
    check(config["auto_grade"] is True, "automatic grading should be on by default")
    # The first cards are graded by hand; the automatic ways are switched on further down.
    addon._save_settings({**config, "auto_grade": False, "bindings": BINDINGS})

    yield from add_demo_deck_from_menu()
    demo_cards = len(mw.col.find_cards(f'deck:"{DEMO_DECK_NAME}"'))
    run.note(f"the menu added the demo deck with {demo_cards} cards")

    deck_id = mw.col.decks.id(DEMO_DECK_NAME)
    first_cards = []
    for _ in range(2):
        note = mw.col.new_note(mw.col.models.by_name(NOTE_TYPE_NAME))
        note["Prompt"], note["Notes"], note["Clef"], note["Mode"] = "Play", "C4", "treble", "single"
        mw.col.add_note(note, deck_id)
        first_cards.append(note.card_ids()[0])
    basic = mw.col.new_note(mw.col.models.by_name("Basic"))
    basic["Front"], basic["Back"] = "2 + 2", "4"
    mw.col.add_note(basic, deck_id)
    first_cards.append(basic.card_ids()[0])
    mw.col.sched.reposition_new_cards(first_cards, 0, 1, randomize=False, shift_existing=True)
    deck_config = mw.col.decks.config_dict_for_deck_id(deck_id)
    deck_config["new"]["perDay"] = 999
    mw.col.decks.update_config(deck_config)
    yield from start_reviewing(deck_id)

    did_arpeggio = False
    for index in range(TOTAL_REVIEWS):
        before = review_count()
        showing = mw.reviewer._reps
        note = mw.col.get_note(mw.reviewer.card.nid)
        music = is_music_note(note.keys())
        expected = [pitch.midi for pitch in parse_pitches(note["Notes"])] if music else []
        mistakes = 0
        automatic = index >= MANUAL_REVIEWS
        label = f"card {index + 1} ({note['Notes'] if music else 'not a music card'})"

        if index == MANUAL_REVIEWS:
            addon._save_settings(
                {
                    **mw.addonManager.getConfig("midirep"),
                    "auto_grade": True,
                    "auto_advance": "timer",
                    "auto_advance_delay_ms": 800,
                }
            )
            # Settings apply from the next card, so show this one again.
            mw.reviewer._redraw_current_card()
            yield lambda: mw.reviewer._reps > showing
            showing = mw.reviewer._reps
            yield 300
            run.note("turned automatic grading on, moving on after a delay")

        if index == TIMED_REVIEWS:
            addon._save_settings({**mw.addonManager.getConfig("midirep"), "auto_advance": "key"})
            mw.reviewer._redraw_current_card()
            yield lambda: mw.reviewer._reps > showing
            showing = mw.reviewer._reps
            yield 300
            run.note("switched to moving on with any key")

        if index == 0:
            check(expected == [60], "the first card should be middle C")
            text = yield LIVE_TEXT
            check(KEYBOARD_NAME in text, f"the card should show the device, got {text!r}")
            staff = yield "document.querySelectorAll('.midirep-staff svg').length"
            check(staff == 1, "the question should show a staff")
            screenshot("question")
            keyboard.press(60)
            yield lambda: reviewer_state() == "answer"
            text = yield LIVE_TEXT
            check("Correct" in text, f"expected 'Correct', got {text!r}")
            yield 300
            screenshot("answer")
            yield 1200
            check(review_count() == before, "nothing may be graded while automatic grading is off")
            mw.reviewer._answerCard(3)
            grade = 3
            run.note(f"{label}: played C4, saw 'Correct', answer revealed, graded with the button")
        elif index == 1:
            check(expected == [60], "the second card should be middle C too")
            yield 1500
            text = yield LIVE_TEXT
            check(reviewer_state() == "question", "a key held from the last card answered this one")
            check("Correct" not in text, "a key held from the last card counted as correct")
            keyboard.release(60)
            yield 100
            keyboard.press(60)
            yield lambda: reviewer_state() == "answer"
            keyboard.release(60)
            mw.reviewer._answerCard(3)
            grade = 3
            run.note(f"{label}: the held key was ignored until released and pressed again")
        elif not music:
            present = yield "document.getElementById('midirep-live') !== null"
            check(present is False, "an ordinary card must not get the add-on's block")
            for key in (60, REVEAL_KEY):
                keyboard.press(key)
                keyboard.release(key)
            yield 1200
            check(reviewer_state() == "question", "playing must not reveal an ordinary card")
            mw.reviewer._showAnswer()
            keyboard.press(GOOD_KEY)
            keyboard.release(GOOD_KEY)
            yield 800
            check(review_count() == before, "a bound key must not grade an ordinary card")
            mw.reviewer._answerCard(3)
            grade = 3
            run.note(f"{label}: playing and bound keys did nothing")
        elif index == 4:
            keyboard.press(REVEAL_KEY)
            keyboard.release(REVEAL_KEY)
            yield lambda: reviewer_state() == "answer"
            text = yield LIVE_TEXT
            check("Correct" not in text, "revealing with a key is not a correct answer")
            keyboard.press(HARD_KEY)
            keyboard.release(HARD_KEY)
            grade = 2
            run.note(f"{label}: revealed and graded Hard using only MIDI keys")
        else:
            if index == 5:
                keyboard.close()
                yield lambda: addon._device_status.connected is None
                text = yield LIVE_TEXT
                check("No MIDI keyboard" in text, f"expected a disconnected notice, got {text!r}")
                keyboard = VirtualKeyboard(KEYBOARD_NAME)
                yield lambda: addon._device_status.connected == KEYBOARD_NAME
                text = yield LIVE_TEXT
                check(KEYBOARD_NAME in text, "the card should show the device again")
                run.note(f"{label}: unplugged and replugged the keyboard mid-card")
            if index in (3, TIMED_REVIEWS - 1, TOTAL_REVIEWS - 1):
                keyboard.press(WRONG_KEY)
                yield 200
                text = yield LIVE_TEXT
                check("Try again" in text, f"expected 'Try again', got {text!r}")
                if index == 3:
                    screenshot("wrong")
                keyboard.release(WRONG_KEY)
                yield 1200
                check(reviewer_state() == "question", "a wrong note must not reveal the answer")
                mistakes += 1
            if len(expected) > 1 and not did_arpeggio:
                did_arpeggio = True
                for key in expected:
                    keyboard.press(key)
                    yield 450
                text = yield LIVE_TEXT
                check("together" in text, f"expected a 'together' notice, got {text!r}")
                keyboard.release(*expected)
                yield 1000
                check(reviewer_state() == "question", "a slow chord must not reveal the answer")
                mistakes += 1
                run.note(f"{label}: a chord played one note at a time was rejected")
            played = [key + 12 for key in expected] if note["Match"] == "pitch-class" else expected
            keyboard.press(*played)
            yield lambda: reviewer_state() == "answer"
            keyboard.release(*played)
            if len(expected) > 1 and not (SCREENSHOTS / "chord.png").exists():
                yield 300
                screenshot("chord")
            text = yield LIVE_TEXT
            check("Correct" in text, f"expected 'Correct', got {text!r}")
            if index == 3:
                sound = yield "window.midirepSound ? window.midirepSound.status() : null"
                check(
                    bool(sound) and sound["state"] == "running" and sound["loaded"] == 16,
                    f"the piano is not playing: {sound!r}",
                )
            if automatic:
                grade = [3, 2, 1][min(mistakes, 2)]
                check("Grad" in text, f"the automatic grade should be announced: {text!r}")
                if index >= TIMED_REVIEWS:
                    yield 1500
                    check(review_count() == before, "the grade must wait for a key")
                    keyboard.press(WRONG_KEY)
                    keyboard.release(WRONG_KEY)
            elif index % 2:
                mw.reviewer._answerCard(3)
                grade = 3
            else:
                keyboard.press(GOOD_KEY)
                keyboard.release(GOOD_KEY)
                grade = 3
            how = "automatically" if automatic else "by hand" if index % 2 else "with a MIDI key"
            run.note(f"{label}: correct after {mistakes} mistakes, graded {grade} {how}")

        yield lambda: review_count() > before
        yield lambda: mw.reviewer._reps > showing and reviewer_state() == "question"
        yield 400
        check(review_count() == before + 1, f"{label} was reviewed {review_count() - before} times")
        check(last_ease() == grade, f"{label} got ease {last_ease()}, expected {grade}")

    check(review_count() == TOTAL_REVIEWS, "every card should have exactly one review")
    keyboard.close()
    run.note(f"{TOTAL_REVIEWS} cards reviewed, {TOTAL_REVIEWS} reviews recorded by Anki")


run_after_profile_opens(script)
