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
    menu = next(menu for menu in mw.form.menuTools.findChildren(QMenu) if menu.title() == "midirep")
    next(action for action in menu.actions() if action.text() == "Add demo deck").trigger()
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


def run_after_profile_opens(script: Callable[[Run], Script]) -> None:
    def start() -> None:
        run = Run(script)
        # Keep the run alive: nothing else holds a reference to it.
        mw._midirep_run = run  # type: ignore[attr-defined]
        QTimer.singleShot(1500, run.start)

    gui_hooks.profile_did_open.append(start)
