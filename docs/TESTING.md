# Testing

Four levels, and what each one does and does not show.

## 1. Unit tests: `make test`

No Anki window and no MIDI device. Runs on macOS, Windows and Linux in CI.

| Area | File |
| --- | --- |
| Single notes, wrong notes, chords, octave matching, repeated events, event order, keys held from the previous card, lost device | `tests/test_evaluator.py` |
| Review state, reveal and grade timers, one review per card, keys as buttons, ordinary cards untouched | `tests/test_controller.py` |
| Device appearing, disappearing, returning; preferred device | `tests/test_devices.py` |
| Linux backend reading a stand-in device file; Windows message unpacking; on Windows, loading `winmm.dll` | `tests/test_alsa.py`, `tests/test_winmm.py`, `tests/test_watcher.py` |
| MIDI bytes: running status, velocity-0 note-off, clock bytes, ignored messages | `tests/test_messages.py` |
| Staff positions, ledger lines, accidentals, grand staff | `tests/test_notation.py` |
| Note names, card fields, settings, card HTML | `tests/test_pitch.py`, `test_card.py`, `test_settings.py`, `test_render.py` |
| Note type and demo deck, in a real Anki collection | `tests/test_notetype.py` |

MIDI here is simulated: tests call the evaluator and controller directly, or use
`midirep.midi.simulated.SimulatedBackend`.

## 2. End-to-end run: `make e2e` (macOS)

Builds `midirep.ankiaddon`, installs it into a real Anki in a temporary folder, creates a software MIDI
keyboard with CoreMIDI, and reviews 26 cards. An Anki window opens for about a minute.

It checks, in the running Anki:

- the add-on connects to the keyboard by itself, and notices it being removed and returned;
- the menu adds the demo deck;
- a played note reaches the card, which shows "Correct" or "Try again";
- a correct answer reveals the answer; a wrong one does not;
- a key held over from the previous card does not answer the next one;
- a chord played one note at a time is rejected;
- an ordinary Basic card ignores playing and bound keys;
- grading works by button, by bound MIDI key, automatically after a delay, and automatically
  on any key, with the grade following the number of tries;
- the piano recordings load and the sound engine is running after a key press;
- after every card, Anki's review log has exactly one more entry, with the expected grade.

The software keyboard is a real CoreMIDI device, so this covers the same code path as
hardware from CoreMIDI onwards. It does not cover a USB or Bluetooth device itself.

Last run: Anki 26.11, macOS 27.2, Apple silicon: passed.

## 3. Smoke run: `make smoke` (macOS, Windows, Linux)

Installs the package into a real Anki and reviews four demo cards. The runners have no
MIDI devices, so note bytes are handed to the add-on at the point where the system's
backend would deliver them. CI runs it on all three systems.

It also renders a note being pressed and released into an audio buffer and measures it:
the note is audible, it is silent a second after release, and the release has no jump
between samples larger than the note itself has (a click would be one). And it opens the
free-play window, checks that held keys are drawn and named, and that the card behind it
does not react.

It shows that on that system the add-on loads in Anki, starts its MIDI backend without
error, draws the staff, gives feedback, reveals, and records one review per card. It does
not show that bytes arrive from a real device.

Last run: CI for commit a6dc823, Anki 26.11: passed on all three.

## 4. Not verified: needs a physical keyboard

Nobody has tried the add-on with real MIDI hardware yet. Still to check by hand:

- [ ] The piano sounds right to a person: loud enough, in tune, no noticeable delay, no
      noise on release. The tests measure the rendered audio but nobody has listened to it.
- [ ] No flicker or garbled frame while playing, on cards and in free play. A flash was
      reported once; screenshots cannot catch one, so only a person can check this.
- [ ] A USB keyboard is listed in Settings and connects when plugged in.
- [ ] Unplugging and replugging the cable during a review recovers without restarting Anki.
- [ ] A Bluetooth MIDI keyboard connects.
- [ ] A hand-played chord falls inside the default 300 ms tolerance.
- [ ] Keyboards that send running status or active sensing behave (unit tested, not seen live).
- [ ] The sustain pedal and other controls are ignored.
- [ ] A long session (100+ cards) stays responsive.
- [ ] Two keyboards connected: the chosen one is used.
- [ ] **Windows with any MIDI keyboard.** The backend has only been loaded, never fed by a device.
- [ ] **Linux with any MIDI keyboard.** The backend has only read a stand-in file in tests.
- [ ] Windows and Linux: unplugging and replugging is noticed within about two seconds.
- [ ] An Intel Mac. CoreMIDI packs its data differently there; the code allows for it but it has not run.
- [ ] Anki versions older than 26.11. The manifest allows 23.10 and later; only 26.11 has run.

To try things without hardware, run `uv run python tools/virtual_keyboard.py` next to
`make run` and type note names.
