"""Decide whether the notes being played answer a card.

Nothing here knows about MIDI hardware or Anki: it is fed note numbers and times.

An attempt starts with the first key pressed from silence and ends when every key
is released. Each attempt counts as at most one mistake, however many wrong keys it has.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum


class Status(Enum):
    WAITING = "waiting"
    PARTIAL = "partial"
    WRONG = "wrong"
    CORRECT = "correct"


class Problem(Enum):
    WRONG_NOTE = "wrong_note"
    NOT_TOGETHER = "not_together"
    INCOMPLETE = "incomplete"


@dataclass(frozen=True)
class Feedback:
    status: Status
    held: tuple[int, ...] = ()
    wrong: tuple[int, ...] = ()
    problem: Problem | None = None
    mistakes: int = 0


class Evaluator:
    """Judges the playing for one showing of one card."""

    def __init__(
        self,
        expected: Iterable[int],
        exact_octave: bool,
        chord_window_ms: float,
        held_before: Iterable[int] = (),
    ) -> None:
        self._expected = frozenset(expected)
        if not self._expected:
            raise ValueError("a card needs at least one expected note")
        self._exact_octave = exact_octave
        self._chord_window_ms = chord_window_ms
        # Keys still down from the previous card must not count towards this one.
        self._stale = set(held_before)
        self._pressed_at: dict[int, float] = {}
        self._status = Status.WAITING
        self._problem: Problem | None = None
        self._mistakes = 0

    @property
    def feedback(self) -> Feedback:
        held = tuple(sorted(self._pressed_at))
        return Feedback(
            status=self._status,
            held=held,
            wrong=tuple(note for note in held if not self._matches(note)),
            problem=self._problem,
            mistakes=self._mistakes,
        )

    def note_on(self, note: int, time_ms: float) -> Feedback:
        # A press of a stale key means its release was lost, so it is a fresh press.
        self._stale.discard(note)
        if self._status is Status.CORRECT or note in self._pressed_at:
            return self.feedback
        self._pressed_at[note] = time_ms
        if self._status is not Status.WRONG:
            self._judge()
        return self.feedback

    def note_off(self, note: int) -> Feedback:
        self._stale.discard(note)
        if self._status is Status.CORRECT or note not in self._pressed_at:
            return self.feedback
        del self._pressed_at[note]
        if not self._pressed_at:
            if self._status is Status.PARTIAL:
                self._fail(Problem.INCOMPLETE)
            self._status = Status.WAITING
        return self.feedback

    def release_all(self) -> Feedback:
        """Forget every key, for when the device vanished and releases will never arrive."""
        self._stale.clear()
        if self._status is not Status.CORRECT:
            self._pressed_at.clear()
            self._status = Status.WAITING
            self._problem = None
        return self.feedback

    def _judge(self) -> None:
        if not all(self._matches(note) for note in self._pressed_at):
            self._fail(Problem.WRONG_NOTE)
        elif not self._is_complete():
            self._status = Status.PARTIAL
            self._problem = None
        elif self._is_together():
            self._status = Status.CORRECT
            self._problem = None
        else:
            self._fail(Problem.NOT_TOGETHER)

    def _fail(self, problem: Problem) -> None:
        self._status = Status.WRONG
        self._problem = problem
        self._mistakes += 1

    def _matches(self, note: int) -> bool:
        if self._exact_octave:
            return note in self._expected
        return note % 12 in {expected % 12 for expected in self._expected}

    def _is_complete(self) -> bool:
        if self._exact_octave:
            return set(self._pressed_at) == self._expected
        return {note % 12 for note in self._pressed_at} == {note % 12 for note in self._expected}

    def _is_together(self) -> bool:
        if self._chord_window_ms <= 0:
            return True
        times = self._pressed_at.values()
        return max(times) - min(times) <= self._chord_window_ms
