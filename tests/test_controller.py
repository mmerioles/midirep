from __future__ import annotations

from collections.abc import Callable

from midirep.card import CardSpec, card_spec
from midirep.controller import Controller
from midirep.evaluator import Status
from midirep.messages import NoteEvent
from midirep.settings import Settings

C4, D4, E4, G4, A0, B0 = 60, 62, 64, 67, 21, 23
MIDDLE_C_CARD = card_spec({"Notes": "C4", "Clef": "treble", "Mode": "single"})
E_CARD = card_spec({"Notes": "E4", "Clef": "treble", "Mode": "single"})
C_MAJOR_CARD = card_spec({"Notes": "C4 E4 G4", "Clef": "treble", "Mode": "chord"})


class FakeReviewer:
    """Stands in for Anki's reviewer and records what the controller asks of it.

    Like Anki, it only accepts a grade while an answer is showing.
    """

    def __init__(self) -> None:
        self.controller: Controller | None = None
        self.state = "idle"
        self.answers: list[int] = []
        self.reveals = 0
        self.refreshes = 0
        self.timers: list[tuple[int, Callable[[], None]]] = []

    def show_answer(self) -> None:
        assert self.controller is not None
        if self.state == "question":
            self.state = "answer"
            self.reveals += 1
            self.controller.answer_shown()

    def answer(self, ease: int) -> None:
        assert self.controller is not None
        if self.state == "answer":
            self.state = "idle"
            self.answers.append(ease)
            self.controller.card_answered()

    def refresh(self) -> None:
        self.refreshes += 1

    def call_later(self, delay_ms: int, callback: Callable[[], None]) -> None:
        self.timers.append((delay_ms, callback))

    def run_timers(self) -> None:
        timers, self.timers = self.timers, []
        for _delay, callback in timers:
            callback()

    def show_question(self, spec: CardSpec | None) -> None:
        assert self.controller is not None
        self.state = "question"
        self.controller.question_shown(spec)


MANUAL = Settings(auto_grade=False)


def start(settings: Settings | None = None) -> tuple[Controller, FakeReviewer]:
    reviewer = FakeReviewer()
    controller = Controller(reviewer, settings or MANUAL)
    reviewer.controller = controller
    return controller, reviewer


def press(controller: Controller, *notes: int, at: float = 0) -> None:
    for note in notes:
        controller.note_event(NoteEvent(note, True), at)


def release(controller: Controller, *notes: int) -> None:
    for note in notes:
        controller.note_event(NoteEvent(note, False), 0)


def tap(controller: Controller, *notes: int) -> None:
    press(controller, *notes)
    release(controller, *notes)


AUTO = Settings(auto_grade=True, auto_advance="timer")


# Revealing


def test_a_correct_note_reveals_the_answer_after_the_delay() -> None:
    controller, reviewer = start(Settings(reveal_delay_ms=700))
    reviewer.show_question(MIDDLE_C_CARD)
    press(controller, C4)
    assert reviewer.reveals == 0
    assert [delay for delay, _ in reviewer.timers] == [700]
    reviewer.run_timers()
    assert reviewer.reveals == 1


def test_a_wrong_note_does_not_reveal_the_answer() -> None:
    controller, reviewer = start()
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, D4)
    reviewer.run_timers()
    assert reviewer.reveals == 0
    assert controller.view is not None
    assert controller.view.feedback.mistakes == 1


def test_feedback_is_redrawn_when_it_changes() -> None:
    controller, reviewer = start()
    reviewer.show_question(MIDDLE_C_CARD)
    press(controller, D4)
    assert reviewer.refreshes == 1
    press(controller, D4)
    assert reviewer.refreshes == 1


def test_without_automatic_grading_nothing_is_submitted() -> None:
    controller, reviewer = start()
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, C4)
    reviewer.run_timers()
    reviewer.run_timers()
    assert reviewer.state == "answer"
    assert reviewer.answers == []


# Automatic grading


def test_automatic_grading_gives_good_for_a_first_try() -> None:
    controller, reviewer = start(AUTO)
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, C4)
    reviewer.run_timers()
    assert controller.view is not None
    assert controller.view.pending_grade == "good"
    assert reviewer.answers == []
    reviewer.run_timers()
    assert reviewer.answers == [3]


def test_automatic_grading_gives_hard_for_a_second_try() -> None:
    controller, reviewer = start(AUTO)
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, D4)
    tap(controller, C4)
    reviewer.run_timers()
    reviewer.run_timers()
    assert reviewer.answers == [2]


def test_automatic_grading_gives_again_from_the_third_try() -> None:
    controller, reviewer = start(AUTO)
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, D4)
    tap(controller, E4)
    tap(controller, D4)
    tap(controller, C4)
    reviewer.run_timers()
    reviewer.run_timers()
    assert reviewer.answers == [1]


def test_a_card_revealed_without_an_answer_is_graded_again() -> None:
    controller, reviewer = start(AUTO)
    reviewer.show_question(MIDDLE_C_CARD)
    reviewer.show_answer()
    assert controller.view is not None
    assert controller.view.pending_grade == "again"
    reviewer.run_timers()
    assert reviewer.answers == [1]


# Any key moves on


def test_by_default_the_grade_waits_for_any_key() -> None:
    controller, reviewer = start(Settings())
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, C4)
    reviewer.run_timers()
    reviewer.run_timers()
    assert controller.view is not None
    assert controller.view.pending_grade == "good"
    assert reviewer.answers == []
    press(controller, G4)
    assert reviewer.answers == [3]


def test_the_keys_still_held_from_answering_do_not_move_on() -> None:
    controller, reviewer = start(Settings())
    reviewer.show_question(C_MAJOR_CARD)
    press(controller, C4, E4, G4)
    reviewer.run_timers()
    press(controller, C4)
    release(controller, C4, E4, G4)
    assert reviewer.answers == []
    press(controller, C4)
    assert reviewer.answers == [3]


def test_the_key_that_moved_on_does_not_answer_the_next_card() -> None:
    controller, reviewer = start(Settings())
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, C4)
    reviewer.run_timers()
    press(controller, E4)
    reviewer.show_question(E_CARD)
    reviewer.run_timers()
    assert reviewer.state == "question"
    release(controller, E4)
    press(controller, E4)
    reviewer.run_timers()
    assert reviewer.state == "answer"
    assert reviewer.answers == [3]


def test_a_second_try_then_any_key_grades_hard() -> None:
    controller, reviewer = start(Settings())
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, D4)
    tap(controller, C4)
    reviewer.run_timers()
    tap(controller, C4)
    assert reviewer.answers == [2]


def test_a_bound_grade_key_overrides_the_automatic_grade() -> None:
    controller, reviewer = start(Settings(bindings={"easy": B0}))
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, C4)
    reviewer.run_timers()
    tap(controller, B0)
    assert reviewer.answers == [4]


def test_a_grade_button_overrides_the_automatic_grade() -> None:
    controller, reviewer = start(Settings())
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, C4)
    reviewer.run_timers()
    reviewer.answer(1)
    reviewer.show_question(E_CARD)
    tap(controller, D4)
    assert reviewer.answers == [1]


def test_the_automatic_grades_are_configurable() -> None:
    settings = Settings(auto_grade=True, auto_advance="timer", auto_grade_first_try="easy")
    controller, reviewer = start(settings)
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, C4)
    reviewer.run_timers()
    reviewer.run_timers()
    assert reviewer.answers == [4]


def test_with_automatic_grading_off_revealing_by_hand_grades_nothing() -> None:
    controller, reviewer = start(MANUAL)
    reviewer.show_question(MIDDLE_C_CARD)
    reviewer.show_answer()
    reviewer.run_timers()
    tap(controller, G4)
    assert reviewer.answers == []


# Exactly one review per card


def test_grading_by_hand_cancels_the_pending_automatic_grade() -> None:
    controller, reviewer = start(AUTO)
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, C4)
    reviewer.run_timers()
    reviewer.answer(2)
    reviewer.show_question(E_CARD)
    reviewer.run_timers()
    reviewer.show_answer()
    assert reviewer.answers == [2]


def test_a_timer_from_an_earlier_card_cannot_reveal_a_later_one() -> None:
    controller, reviewer = start()
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, C4)
    reviewer.show_answer()
    reviewer.answer(3)
    reviewer.show_question(E_CARD)
    reviewer.run_timers()
    assert reviewer.state == "question"
    assert reviewer.reveals == 1


def test_a_timer_from_an_earlier_showing_of_the_same_card_is_ignored() -> None:
    controller, reviewer = start(AUTO)
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, C4)
    reviewer.run_timers()
    stale_timers = list(reviewer.timers)
    reviewer.answer(1)
    reviewer.show_question(MIDDLE_C_CARD)
    reviewer.show_answer()
    for _delay, callback in stale_timers:
        callback()
    assert reviewer.answers == [1]


def test_a_timer_that_fires_twice_submits_once() -> None:
    controller, reviewer = start(AUTO)
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, C4)
    reviewer.run_timers()
    ((_delay, callback),) = reviewer.timers
    callback()
    callback()
    assert reviewer.answers == [3]


def test_many_cards_in_a_row_get_one_review_each() -> None:
    controller, reviewer = start(AUTO)
    for spec, notes in [(MIDDLE_C_CARD, [C4]), (E_CARD, [E4]), (C_MAJOR_CARD, [C4, E4, G4])] * 5:
        reviewer.show_question(spec)
        tap(controller, *notes)
        reviewer.run_timers()
        reviewer.run_timers()
    assert reviewer.answers == [3] * 15


def test_leaving_review_cancels_everything_pending() -> None:
    controller, reviewer = start(AUTO)
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, C4)
    reviewer.run_timers()
    controller.review_ended()
    reviewer.run_timers()
    assert reviewer.answers == []
    assert controller.view is None


# Keys held across cards


def test_a_key_still_held_from_the_last_card_does_not_answer_the_next() -> None:
    controller, reviewer = start(AUTO)
    reviewer.show_question(MIDDLE_C_CARD)
    press(controller, C4)
    reviewer.run_timers()
    reviewer.run_timers()
    assert reviewer.answers == [3]

    reviewer.show_question(MIDDLE_C_CARD)
    reviewer.run_timers()
    assert reviewer.state == "question"
    release(controller, C4)
    press(controller, C4)
    reviewer.run_timers()
    assert reviewer.state == "answer"


def test_keys_pressed_while_the_answer_shows_do_not_count_for_the_next_card() -> None:
    controller, reviewer = start()
    reviewer.show_question(MIDDLE_C_CARD)
    reviewer.show_answer()
    press(controller, E4)
    reviewer.answer(3)
    reviewer.show_question(E_CARD)
    reviewer.run_timers()
    assert controller.view is not None
    assert controller.view.feedback.status is Status.WAITING
    assert reviewer.state == "question"


def test_playing_on_the_answer_side_changes_nothing() -> None:
    controller, reviewer = start()
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, D4)
    reviewer.show_answer()
    tap(controller, C4)
    assert controller.view is not None
    assert controller.view.feedback.status is Status.WAITING
    assert controller.view.feedback.mistakes == 1


# Other cards


def test_cards_that_are_not_music_cards_are_left_alone() -> None:
    controller, reviewer = start(Settings(bindings={"reveal": A0, "good": B0}))
    reviewer.show_question(None)
    tap(controller, C4, A0, B0)
    reviewer.run_timers()
    assert controller.view is None
    assert reviewer.state == "question"
    assert reviewer.answers == []
    assert reviewer.refreshes == 0


# Keys as buttons


BOUND = Settings(auto_grade=False, bindings={"reveal": A0, "again": 22, "good": B0})


def test_the_reveal_key_shows_the_answer() -> None:
    controller, reviewer = start(BOUND)
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, A0)
    assert reviewer.state == "answer"
    assert controller.view is not None
    assert controller.view.feedback.mistakes == 0


def test_a_grade_key_grades_on_the_answer_side_only() -> None:
    controller, reviewer = start(BOUND)
    reviewer.show_question(MIDDLE_C_CARD)
    tap(controller, B0)
    assert reviewer.answers == []
    reviewer.show_answer()
    tap(controller, B0)
    assert reviewer.answers == [3]


def test_a_held_grade_key_grades_once() -> None:
    controller, reviewer = start(BOUND)
    reviewer.show_question(MIDDLE_C_CARD)
    reviewer.show_answer()
    press(controller, B0)
    press(controller, B0)
    reviewer.show_question(E_CARD)
    reviewer.show_answer()
    press(controller, B0)
    assert reviewer.answers == [3]
    release(controller, B0)
    press(controller, B0)
    assert reviewer.answers == [3, 3]


def test_a_whole_review_can_be_done_from_the_keyboard() -> None:
    controller, reviewer = start(BOUND)
    reviewer.show_question(C_MAJOR_CARD)
    tap(controller, C4, E4, G4)
    reviewer.run_timers()
    tap(controller, B0)
    assert reviewer.answers == [3]


# Losing the device


def test_losing_the_device_forgets_the_keys_it_was_holding() -> None:
    controller, reviewer = start()
    reviewer.show_question(C_MAJOR_CARD)
    press(controller, C4, E4)
    controller.device_lost()
    assert controller.view is not None
    assert controller.view.feedback.held == ()
    assert controller.view.feedback.mistakes == 0
    press(controller, C4, E4, G4, at=9000)
    assert controller.view.feedback.status is Status.CORRECT


def test_keys_stuck_when_the_device_was_lost_are_not_held_on_the_next_card() -> None:
    controller, reviewer = start()
    reviewer.show_question(MIDDLE_C_CARD)
    reviewer.show_answer()
    press(controller, E4)
    controller.device_lost()
    reviewer.answer(3)
    reviewer.show_question(E_CARD)
    press(controller, E4)
    assert controller.view is not None
    assert controller.view.feedback.status is Status.CORRECT


# Settings


def test_the_card_can_override_octave_matching() -> None:
    controller, reviewer = start(Settings(auto_grade=False, exact_octave=True))
    reviewer.show_question(
        card_spec({"Notes": "C4", "Clef": "", "Mode": "", "Match": "pitch-class"})
    )
    press(controller, C4 + 12)
    assert controller.view is not None
    assert controller.view.feedback.status is Status.CORRECT


def test_new_settings_apply_from_the_next_card() -> None:
    controller, reviewer = start(Settings(auto_grade=False, exact_octave=True))
    reviewer.show_question(MIDDLE_C_CARD)
    controller.use_settings(Settings(auto_grade=False, exact_octave=False))
    tap(controller, C4 + 12)
    assert controller.view is not None
    assert controller.view.feedback.mistakes == 1
    reviewer.show_question(MIDDLE_C_CARD)
    press(controller, C4 + 12)
    assert controller.view.feedback.status is Status.CORRECT
