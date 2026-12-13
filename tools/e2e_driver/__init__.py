"""An Anki add-on that reviews cards by itself, to prove midirep works inside a real Anki.

tools/e2e.py installs it next to midirep in a throwaway Anki folder. It plays a software
MIDI keyboard, so everything from CoreMIDI to Anki's scheduler runs for real. Only the
physical keyboard and the human are missing.
"""

from __future__ import annotations

import json
import os
import sys
import traceback
from collections.abc import Callable, Generator
from pathlib import Path
from typing import Any

from aqt import gui_hooks, mw
from aqt.qt import QMenu, QTimer

REPOSITORY = Path(os.environ["MIDIREP_REPOSITORY"])
RESULT_FILE = Path(os.environ["MIDIREP_E2E_RESULT"])
SCREENSHOTS = Path(os.environ["MIDIREP_E2E_SCREENSHOTS"])
sys.path.insert(0, str(REPOSITORY / "tools"))

from virtual_keyboard import VirtualKeyboard  # noqa: E402

from midirep.card import is_music_note  # noqa: E402
from midirep.notetype import DEMO_DECK_NAME, NOTE_TYPE_NAME  # noqa: E402
from midirep.pitch import parse_pitches  # noqa: E402

KEYBOARD_NAME = "midirep e2e keyboard"
REVEAL_KEY, AGAIN_KEY, HARD_KEY, GOOD_KEY = 21, 22, 24, 23
BINDINGS = {"reveal": "A0", "again": "A#0", "hard": "C1", "good": "B0", "easy": ""}
WRONG_KEY = 30
MANUAL_REVIEWS = 14
TOTAL_REVIEWS = 24
WAIT_TIMEOUT_MS = 15_000
POLL_MS = 40
LIVE_TEXT = "(document.getElementById('midirep-live') || {innerText: '<absent>'}).innerText"

Step = Any
Script = Generator[Step, Any, None]


class Run:
    """Advances the script generator from Qt timers so Anki keeps running in between."""

    def __init__(self) -> None:
        self.log: list[str] = []
        self._script = script(self)
        self._waited_ms = 0

    def start(self) -> None:
        self._advance(None)

    def note(self, message: str) -> None:
        self.log.append(message)
        print(f"[e2e] {message}", flush=True)

    def _advance(self, value: Any) -> None:
        try:
            step = self._script.send(value)
        except StopIteration:
            self._finish(None)
            return
        except Exception:
            self._finish(traceback.format_exc())
            return
        if isinstance(step, (int, float)):
            QTimer.singleShot(int(step), lambda: self._advance(None))
        elif isinstance(step, str):
            mw.reviewer.web.evalWithCallback(step, self._advance)
        else:
            self._waited_ms = 0
            self._poll(step)

    def _poll(self, condition: Callable[[], bool]) -> None:
        try:
            met = condition()
        except Exception:
            self._finish(traceback.format_exc())
            return
        if met:
            self._advance(None)
        elif self._waited_ms >= WAIT_TIMEOUT_MS:
            self._finish(f"timed out waiting; last steps: {self.log[-3:]}")
        else:
            self._waited_ms += POLL_MS
            QTimer.singleShot(POLL_MS, lambda: self._poll(condition))

    def _finish(self, error: str | None) -> None:
        reviews = mw.col.db.all("select cid, ease from revlog order by id") if mw.col else []
        RESULT_FILE.write_text(
            json.dumps({"ok": error is None, "error": error, "log": self.log, "revlog": reviews})
        )
        mw.unloadProfileAndExit()


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def midirep_addon() -> Any:
    """The add-on keeps no global, so find its object through a hook it registered."""
    for hook in gui_hooks.reviewer_did_show_question._hooks:
        owner = getattr(hook, "__self__", None)
        if type(owner).__module__ == "midirep.anki_addon":
            return owner
    raise AssertionError("midirep did not register its hooks")


def review_count() -> int:
    return int(mw.col.db.scalar("select count() from revlog"))


def last_ease() -> int:
    return int(mw.col.db.scalar("select ease from revlog order by id desc limit 1"))


def reviewer_state() -> str:
    return mw.reviewer.state if mw.state == "review" else mw.state


def screenshot(name: str) -> None:
    mw.grab().save(str(SCREENSHOTS / f"{name}.png"))


def script(run: Run) -> Script:
    addon = midirep_addon()
    keyboard = VirtualKeyboard(KEYBOARD_NAME)
    yield lambda: addon._device_status.connected == KEYBOARD_NAME
    run.note("the add-on connected to the virtual keyboard by itself")

    config = mw.addonManager.getConfig("midirep")
    check(config["auto_grade"] is False, "automatic grading must be off by default")
    addon._save_settings({**config, "bindings": BINDINGS})

    menu = next(menu for menu in mw.form.menuTools.findChildren(QMenu) if menu.title() == "midirep")
    next(action for action in menu.actions() if action.text() == "Add demo deck").trigger()
    yield lambda: len(mw.col.find_cards(f'deck:"{DEMO_DECK_NAME}"')) >= 21
    # Let Anki finish redrawing after the menu action before the script moves on.
    yield 1500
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
    mw.col.decks.select(deck_id)
    mw.moveToState("review")
    yield lambda: reviewer_state() == "question"
    # A person takes seconds to get here after starting Anki; this script takes none, and
    # can show the first card before the reviewer page has loaded Anki's own scripts.
    # Wait for them, then show the card again.
    for _ in range(100):
        loaded = yield "typeof _showQuestion === 'function'"
        if loaded:
            break
        yield 100
    check(loaded, "Anki's reviewer page never finished loading")
    showing = mw.reviewer._reps
    mw.reviewer._redraw_current_card()
    yield lambda: mw.reviewer._reps > showing
    yield 500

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
                    "auto_advance_delay_ms": 800,
                }
            )
            # Settings apply from the next card, so show this one again.
            mw.reviewer._redraw_current_card()
            yield lambda: mw.reviewer._reps > showing
            showing = mw.reviewer._reps
            yield 300
            run.note("turned automatic grading on")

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
            if index in (3, TOTAL_REVIEWS - 1):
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
            if automatic:
                grade = 1 if mistakes else 3
                check("Grading as" in text, f"the automatic grade should be announced: {text!r}")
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


def start() -> None:
    run = Run()
    # Keep the run alive: nothing else holds a reference to it.
    mw._midirep_e2e = run  # type: ignore[attr-defined]
    QTimer.singleShot(1500, run.start)


gui_hooks.profile_did_open.append(start)
