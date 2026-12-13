"""Shared by the scripts that drive a real Anki: tools/e2e_driver and tools/smoke_driver."""

from __future__ import annotations

import json
import os
import traceback
from collections.abc import Callable, Generator
from pathlib import Path
from typing import Any

from aqt import gui_hooks, mw
from aqt.qt import QMenu, QTimer

from midirep.notetype import DEMO_DECK_NAME

RESULT_FILE = Path(os.environ["MIDIREP_RESULT"])
SCREENSHOTS = Path(os.environ["MIDIREP_SCREENSHOTS"])
WAIT_TIMEOUT_MS = 15_000
POLL_MS = 40
LIVE_TEXT = "(document.getElementById('midirep-live') || {innerText: '<absent>'}).innerText"

Step = Any
Script = Generator[Step, Any, None]


class Run:
    """Advances the script generator from Qt timers so Anki keeps running in between."""

    def __init__(self, script: Callable[[Run], Script]) -> None:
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
        elif isinstance(step, tuple):
            # JavaScript for a web view other than the reviewer's.
            web, script = step
            web.evalWithCallback(script, self._advance)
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


def add_demo_deck_from_menu() -> Script:
    open_from_menu("Add demo deck")
    yield lambda: len(mw.col.find_cards(f'deck:"{DEMO_DECK_NAME}"')) >= 21
    # Let Anki finish redrawing after the menu action before the script moves on.
    yield 1500


def start_reviewing(deck_id: Any) -> Script:
    mw.col.decks.select(deck_id)
    mw.moveToState("review")
    yield lambda: reviewer_state() == "question"
    # A person takes seconds to get here after starting Anki; a script takes none, and
    # has shown the first card before the reviewer page had loaded Anki's own scripts.
    # Why that happens is not understood. Wait for them, then show the card again.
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


def open_from_menu(label: str) -> None:
    menu = next(menu for menu in mw.form.menuTools.findChildren(QMenu) if menu.title() == "midirep")
    next(action for action in menu.actions() if action.text() == label).trigger()


# Renders middle C pressed and released half a second later on an offline audio context,
# then measures the output. A click at the release shows up as a jump between two
# neighbouring samples that is larger than any jump while the note was sounding.
START_RELEASE_CHECK = """
(function () {
  if (!window.midirepSound || window.midirepSound.status().loaded < 16) { return false; }
  var rate = 44100;
  var offline = new OfflineAudioContext(1, rate * 2, rate);
  var piano = window.midirepPiano(offline, window.midirepSound.buffers);
  piano.on(60, 100, 0);
  piano.off(60, 0.5);
  offline.startRendering().then(function (rendered) {
    var samples = rendered.getChannelData(0);
    function largestStep(from, to) {
      var largest = 0;
      for (var i = Math.floor(from * rate) + 1; i < to * rate; i++) {
        largest = Math.max(largest, Math.abs(samples[i] - samples[i - 1]));
      }
      return largest;
    }
    function peak(from, to) {
      var largest = 0;
      for (var i = Math.floor(from * rate); i < to * rate; i++) {
        largest = Math.max(largest, Math.abs(samples[i]));
      }
      return largest;
    }
    window.midirepReleaseCheck = {
      attack: peak(0, 0.3),
      sounding: peak(0.3, 0.5),
      stepWhileSounding: largestStep(0.3, 0.5),
      stepAtRelease: largestStep(0.5, 0.9),
      afterwards: peak(1.5, 2.0)
    };
  });
  return true;
})()
"""


def check_piano_sound(run: Run) -> Script:
    """The recordings load, a note sounds, and releasing it fades without a click."""
    for _ in range(100):
        started = yield START_RELEASE_CHECK
        if started:
            break
        yield 100
    status = yield "window.midirepSound ? window.midirepSound.status() : null"
    check(started, f"the piano recordings did not load: {status}")
    for _ in range(100):
        result = yield "window.midirepReleaseCheck || null"
        if result:
            break
        yield 100
    check(bool(result), "the release check never finished")
    check(result["sounding"] > 0.01, f"the note made no sound: {result}")
    check(result["afterwards"] < 0.001, f"the note did not stop after release: {result}")
    check(
        result["stepAtRelease"] <= result["stepWhileSounding"] * 1.2,
        f"releasing the note clicks: {result}",
    )
    run.note(f"piano: {status}; release fades without a click: {result}")


def run_after_profile_opens(script: Callable[[Run], Script]) -> None:
    def start() -> None:
        run = Run(script)
        # Keep the run alive: nothing else holds a reference to it.
        mw._midirep_run = run  # type: ignore[attr-defined]
        QTimer.singleShot(1500, run.start)

    gui_hooks.profile_did_open.append(start)
