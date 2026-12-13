from __future__ import annotations

from collections.abc import Iterable

import pytest

from midirep.evaluator import Evaluator, Problem, Status

C4, D4, E4, G4, C5, E3 = 60, 62, 64, 67, 72, 52


def evaluator(
    expected: Iterable[int],
    exact_octave: bool = True,
    chord_window_ms: float = 300,
    held_before: Iterable[int] = (),
) -> Evaluator:
    return Evaluator(expected, exact_octave, chord_window_ms, held_before)


# Single notes


def test_the_right_note_is_correct() -> None:
    feedback = evaluator([C4]).note_on(C4, 0)
    assert feedback.status is Status.CORRECT
    assert feedback.mistakes == 0


def test_a_wrong_note_is_wrong_and_names_the_key() -> None:
    feedback = evaluator([C4]).note_on(D4, 0)
    assert feedback.status is Status.WRONG
    assert feedback.problem is Problem.WRONG_NOTE
    assert feedback.wrong == (D4,)
    assert feedback.mistakes == 1


def test_a_second_try_can_be_correct_and_remembers_the_mistake() -> None:
    judge = evaluator([C4])
    judge.note_on(D4, 0)
    assert judge.note_off(D4).status is Status.WAITING
    feedback = judge.note_on(C4, 500)
    assert feedback.status is Status.CORRECT
    assert feedback.mistakes == 1


def test_the_right_note_does_not_rescue_an_attempt_with_a_wrong_note() -> None:
    judge = evaluator([C4])
    judge.note_on(D4, 0)
    assert judge.note_on(C4, 10).status is Status.WRONG
    assert judge.note_off(D4).status is Status.WRONG
    assert judge.note_off(C4).status is Status.WAITING
    assert judge.feedback.mistakes == 1


def test_nothing_changes_after_a_correct_answer() -> None:
    judge = evaluator([C4])
    judge.note_on(C4, 0)
    judge.note_on(D4, 10)
    judge.note_off(C4)
    feedback = judge.note_off(D4)
    assert feedback.status is Status.CORRECT
    assert feedback.mistakes == 0


# Octaves


def test_exact_octave_rejects_the_right_note_in_another_octave() -> None:
    assert evaluator([C4], exact_octave=True).note_on(C5, 0).status is Status.WRONG


def test_pitch_class_matching_accepts_any_octave() -> None:
    assert evaluator([C4], exact_octave=False).note_on(C5, 0).status is Status.CORRECT


def test_pitch_class_matching_still_rejects_other_notes() -> None:
    assert evaluator([C4], exact_octave=False).note_on(D4, 0).status is Status.WRONG


def test_pitch_class_chord_accepts_an_inversion_and_doubled_notes() -> None:
    judge = evaluator([C4, E4, G4], exact_octave=False)
    assert judge.note_on(E3, 0).status is Status.PARTIAL
    assert judge.note_on(G4, 10).status is Status.PARTIAL
    assert judge.note_on(G4 + 12, 15).status is Status.PARTIAL
    assert judge.note_on(C5, 20).status is Status.CORRECT


# Chords


def test_a_chord_is_correct_once_every_note_is_down() -> None:
    judge = evaluator([C4, E4, G4])
    assert judge.note_on(C4, 0).status is Status.PARTIAL
    assert judge.note_on(G4, 20).status is Status.PARTIAL
    assert judge.note_on(E4, 40).status is Status.CORRECT


@pytest.mark.parametrize("order", [(C4, E4, G4), (G4, E4, C4), (E4, G4, C4)])
def test_the_order_of_a_chord_does_not_matter(order: tuple[int, ...]) -> None:
    judge = evaluator([C4, E4, G4])
    for index, note in enumerate(order):
        feedback = judge.note_on(note, index * 10)
    assert feedback.status is Status.CORRECT


def test_a_chord_with_an_extra_note_is_wrong() -> None:
    judge = evaluator([C4, E4, G4])
    judge.note_on(C4, 0)
    judge.note_on(E4, 5)
    feedback = judge.note_on(D4, 10)
    assert feedback.status is Status.WRONG
    assert feedback.wrong == (D4,)
    assert judge.note_on(G4, 15).status is Status.WRONG


def test_a_chord_played_one_note_at_a_time_is_not_together() -> None:
    judge = evaluator([C4, E4, G4], chord_window_ms=300)
    judge.note_on(C4, 0)
    judge.note_on(E4, 200)
    feedback = judge.note_on(G4, 301)
    assert feedback.status is Status.WRONG
    assert feedback.problem is Problem.NOT_TOGETHER


def test_notes_exactly_at_the_tolerance_are_together() -> None:
    judge = evaluator([C4, E4], chord_window_ms=300)
    judge.note_on(C4, 1000)
    assert judge.note_on(E4, 1300).status is Status.CORRECT


def test_a_tolerance_of_zero_means_no_time_limit() -> None:
    judge = evaluator([C4, E4], chord_window_ms=0)
    judge.note_on(C4, 0)
    assert judge.note_on(E4, 60_000).status is Status.CORRECT


def test_releasing_part_of_a_chord_and_finishing_it_is_judged_on_the_held_notes() -> None:
    judge = evaluator([C4, E4, G4], chord_window_ms=300)
    judge.note_on(C4, 0)
    judge.note_off(C4)
    judge.note_on(C4, 1000)
    judge.note_on(E4, 1010)
    assert judge.note_on(G4, 1020).status is Status.CORRECT
    assert judge.feedback.mistakes == 1


def test_letting_go_of_an_unfinished_chord_is_one_mistake() -> None:
    judge = evaluator([C4, E4, G4])
    judge.note_on(C4, 0)
    judge.note_on(E4, 10)
    judge.note_off(C4)
    feedback = judge.note_off(E4)
    assert feedback.status is Status.WAITING
    assert feedback.problem is Problem.INCOMPLETE
    assert feedback.mistakes == 1


# Repeated events


def test_a_repeated_note_on_is_not_a_second_attempt() -> None:
    judge = evaluator([C4])
    judge.note_on(D4, 0)
    judge.note_on(D4, 5)
    feedback = judge.note_on(D4, 10)
    assert feedback.mistakes == 1
    assert feedback.held == (D4,)


def test_several_wrong_keys_in_one_attempt_are_one_mistake() -> None:
    judge = evaluator([C4])
    judge.note_on(D4, 0)
    judge.note_on(E4, 10)
    judge.note_on(G4, 20)
    assert judge.feedback.mistakes == 1


def test_each_new_attempt_with_a_wrong_note_is_a_new_mistake() -> None:
    judge = evaluator([C4])
    for time in (0, 100, 200):
        judge.note_on(D4, time)
        judge.note_off(D4)
    assert judge.feedback.mistakes == 3


def test_a_release_of_a_key_that_was_never_pressed_is_ignored() -> None:
    judge = evaluator([C4, E4])
    judge.note_on(C4, 0)
    feedback = judge.note_off(G4)
    assert feedback.status is Status.PARTIAL
    assert feedback.mistakes == 0


def test_a_repeated_note_on_does_not_stretch_the_chord_timing() -> None:
    judge = evaluator([C4, E4], chord_window_ms=300)
    judge.note_on(C4, 0)
    judge.note_on(C4, 250)
    assert judge.note_on(E4, 400).status is Status.WRONG


# Keys held from the previous card


def test_a_key_held_from_the_previous_card_does_not_answer_this_one() -> None:
    judge = evaluator([C4], held_before=[C4])
    assert judge.feedback.status is Status.WAITING
    assert judge.feedback.held == ()


def test_a_held_key_counts_once_it_is_released_and_pressed_again() -> None:
    judge = evaluator([C4], held_before=[C4])
    assert judge.note_off(C4).status is Status.WAITING
    assert judge.note_on(C4, 10).status is Status.CORRECT


def test_a_held_wrong_key_does_not_spoil_the_new_card() -> None:
    judge = evaluator([E4], held_before=[C4])
    assert judge.note_on(E4, 0).status is Status.CORRECT


def test_releasing_a_held_key_is_not_a_mistake() -> None:
    judge = evaluator([E4, G4], held_before=[C4])
    judge.note_on(E4, 0)
    feedback = judge.note_off(C4)
    assert feedback.status is Status.PARTIAL
    assert feedback.mistakes == 0


def test_a_held_chord_does_not_answer_the_same_chord_again() -> None:
    judge = evaluator([C4, E4, G4], held_before=[C4, E4, G4])
    assert judge.note_on(D4, 0).status is Status.WRONG


# Losing the device


def test_release_all_clears_stuck_keys_without_a_mistake() -> None:
    judge = evaluator([C4, E4])
    judge.note_on(C4, 0)
    feedback = judge.release_all()
    assert feedback.status is Status.WAITING
    assert feedback.held == ()
    assert feedback.mistakes == 0
    judge.note_on(C4, 5000)
    assert judge.note_on(E4, 5010).status is Status.CORRECT


def test_an_empty_answer_is_refused() -> None:
    with pytest.raises(ValueError):
        evaluator([])
