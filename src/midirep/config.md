These settings are easier to change in **Tools → midirep → Settings**.

- `device`: name of the MIDI input to use. Empty means the first one found.
- `exact_octave`: `true` to require the written octave, `false` to accept the right notes in any octave. A card's **Match** field overrides this.
- `chord_window_ms`: how far apart, in milliseconds, the first and last key of a chord may be pressed. `0` turns the limit off.
- `reveal_delay_ms`: how long the "Correct" feedback stays before the answer is shown.
- `auto_grade`: `true` to grade cards for you by the number of tries. `false` to grade every card yourself.
- `auto_grade_first_try`: grade when the first try was correct (`again`, `hard`, `good` or `easy`).
- `auto_grade_second_try`: grade when the second try was correct.
- `auto_grade_after_mistakes`: grade for a third try or later, and for a card you revealed without answering.
- `auto_advance`: `key` to submit the grade when you press any key on the MIDI keyboard, `timer` to submit it after a delay.
- `auto_advance_delay_ms`: the delay for `timer`.
- `play_sound`: play a piano-like sound for the keys you press.
- `show_status`: show the MIDI connection line on cards.
- `show_played_notes`: show the keys you are holding on cards.
- `bindings`: keys that act as buttons, as note names such as `A0`. `reveal` works on the question side; `again`, `hard`, `good` and `easy` work on the answer side. Empty means not bound.
