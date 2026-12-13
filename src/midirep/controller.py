"""Runs one review at a time: feeds playing to the evaluator and tells Anki what to do.

It reaches Anki only through the ReviewerPort it is given, so tests drive it with a fake.
Everything here runs on one thread.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from .card import CardSpec
from .evaluator import Evaluator, Feedback, Status
from .messages import NoteEvent
from .settings import EASE_BY_ACTION, Settings


class ReviewerPort(Protocol):
    def show_answer(self) -> None: ...

    def answer(self, ease: int) -> None: ...

    def refresh(self) -> None:
        """Redraw the live feedback from the controller's current view."""

    def call_later(self, delay_ms: int, callback: Callable[[], None]) -> None: ...


class Phase(Enum):
    IDLE = "idle"
    QUESTION = "question"
    ANSWER = "answer"


@dataclass(frozen=True)
class View:
    """Everything the card needs to draw the live feedback."""

    feedback: Feedback
    pending_grade: str | None


class Controller:
    def __init__(self, port: ReviewerPort, settings: Settings) -> None:
        self._port = port
        self._settings = settings
        self._held: set[int] = set()
        self._phase = Phase.IDLE
        self._evaluator: Evaluator | None = None
        self._pending_grade: str | None = None
        # Each showing of a card gets a new number, so a timer from an older showing
        # can tell that it is out of date.
        self._showing = 0
        self._submitted = False

    @property
    def view(self) -> View | None:
        if self._evaluator is None:
            return None
        return View(
            feedback=self._evaluator.feedback,
            pending_grade=self._pending_grade,
        )

    def use_settings(self, settings: Settings) -> None:
        """Takes effect from the next card, so a card is never judged by two sets of rules."""
        self._settings = settings

    def question_shown(self, spec: CardSpec | None) -> None:
        """A card's question appeared. `spec` is None for cards that are not music cards."""
        self._showing += 1
        self._submitted = False
        self._pending_grade = None
        if spec is None:
            self._phase = Phase.IDLE
            self._evaluator = None
            return
        self._phase = Phase.QUESTION
        exact_octave = spec.exact_octave
        self._evaluator = Evaluator(
            expected=spec.expected,
            exact_octave=self._settings.exact_octave if exact_octave is None else exact_octave,
            chord_window_ms=self._settings.chord_window_ms,
            held_before=self._held,
        )

    def answer_shown(self) -> None:
        if self._evaluator is None or self._phase is not Phase.QUESTION:
            return
        self._phase = Phase.ANSWER
        feedback = self._evaluator.feedback
        if not self._settings.auto_grade:
            return
        grade = self._grade_earned(feedback)
        self._pending_grade = grade
        if self._settings.auto_advance == "timer":
            showing = self._showing
            self._port.call_later(
                self._settings.auto_advance_delay_ms, lambda: self._grade(grade, showing)
            )

    def card_answered(self) -> None:
        """Anki recorded a review, whether we asked for it or the user pressed a button."""
        self._submitted = True
        self._pending_grade = None
        self._phase = Phase.IDLE
        self._evaluator = None

    def review_ended(self) -> None:
        self._showing += 1
        self._phase = Phase.IDLE
        self._evaluator = None
        self._pending_grade = None

    def note_event(self, event: NoteEvent, time_ms: float) -> None:
        is_new_press = event.is_on and event.note not in self._held
        if event.is_on:
            self._held.add(event.note)
        else:
            self._held.discard(event.note)
        if self._evaluator is None:
            return

        action = self._bound_action(event.note)
        if action is not None:
            if is_new_press:
                self._run_action(action)
            return
        if self._phase is Phase.ANSWER:
            # Only a fresh press moves on, so the keys still held from answering do not.
            if is_new_press and self._pending_grade and self._settings.auto_advance == "key":
                self._grade(self._pending_grade, self._showing)
            return
        if self._phase is not Phase.QUESTION:
            return

        before = self._evaluator.feedback
        if event.is_on:
            after = self._evaluator.note_on(event.note, time_ms)
        else:
            after = self._evaluator.note_off(event.note)
        if after != before:
            self._port.refresh()
        if after.status is Status.CORRECT and before.status is not Status.CORRECT:
            showing = self._showing
            self._port.call_later(self._settings.reveal_delay_ms, lambda: self._reveal(showing))

    def device_lost(self) -> None:
        """The keyboard went away, so the releases of its held keys will never arrive."""
        self._held.clear()
        if self._evaluator is not None:
            self._evaluator.release_all()
            self._port.refresh()

    def _grade_earned(self, feedback: Feedback) -> str:
        if feedback.status is not Status.CORRECT or feedback.mistakes >= 2:
            return self._settings.auto_grade_after_mistakes
        if feedback.mistakes == 1:
            return self._settings.auto_grade_second_try
        return self._settings.auto_grade_first_try

    def _bound_action(self, note: int) -> str | None:
        for action, bound_note in self._settings.bindings.items():
            if bound_note != note:
                continue
            is_reveal = action == "reveal"
            if is_reveal == (self._phase is Phase.QUESTION):
                return action
        return None

    def _run_action(self, action: str) -> None:
        if action == "reveal":
            self._port.show_answer()
        else:
            self._grade(action, self._showing)

    def _reveal(self, showing: int) -> None:
        if showing == self._showing and self._phase is Phase.QUESTION:
            self._port.show_answer()

    def _grade(self, grade: str, showing: int) -> None:
        if showing != self._showing or self._phase is not Phase.ANSWER or self._submitted:
            return
        self._submitted = True
        self._pending_grade = None
        self._port.answer(EASE_BY_ACTION[grade])
