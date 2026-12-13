# Progress

Mark something done only with proof: a passing test, a clean build, a screenshot.

## Now

## Next

- Try a physical MIDI keyboard and work through the checklist in `docs/TESTING.md`.
- Windows backend (`winmm` through ctypes), then Linux (ALSA sequencer).
- Tag v0.1.0 so the release workflow attaches `midirep.ankiaddon`.

## Open questions

- Is 300 ms the right default chord tolerance for hand-played chords? Needs real playing.
- Should revealing a card without answering be graded Again when automatic grading is on?
  Today it is left to the user.

- `make e2e` sometimes entered review before Anki's reviewer page had loaded (JS errors, card not drawn). The driver now pauses and redraws; the cause is unconfirmed and plain Anki did not reproduce it.

## Done

- Web MIDI ruled out: `requestMIDIAccess()` is rejected in Anki 26.11's web view (probe run).
- macOS MIDI through CoreMIDI and ctypes, with hot-plugging: `make e2e`.
- Evaluator, controller, device manager, notation, settings: `make test`, 174 passing.
- Note type, demo deck, settings window, menu: `make e2e` and `tests/test_notetype.py`.
- One review per card across 24 cards in a real Anki 26.11: `make e2e`.
- Packaging: `make package` writes `dist/midirep.ankiaddon`.
