# Progress

Mark something done only with proof: a passing test, a clean build, a screenshot.

## Now

## Next

- Try a physical MIDI keyboard and work through the checklist in `docs/TESTING.md`.
- Try a MIDI keyboard on Windows before publishing to AnkiWeb; the backend has never received real input.
- Same on Linux.
- Tag v0.1.0 so the release workflow attaches `midirep.ankiaddon`.

## Open questions

- Is 300 ms the right default chord tolerance for hand-played chords? Needs real playing.
- Does the recorded piano sound right by ear (level, delay, release)? Only measured so far.

- `make e2e` sometimes entered review before Anki's reviewer page had loaded (JS errors, card not drawn). The driver now pauses and redraws; the cause is unconfirmed and plain Anki did not reproduce it.

- A brief screen glitch covering about half the window was reported while playing notes. Not reproduced or seen; page updates were reduced and a repaint added as likely causes. Needs the reporter to confirm it is gone.

## Done

- Web MIDI ruled out: `requestMIDIAccess()` is rejected in Anki 26.11's web view (probe run).
- macOS MIDI through CoreMIDI and ctypes, with hot-plugging: `make e2e`.
- Evaluator, controller, device manager, notation, settings: `make test`, 174 passing.
- Note type, demo deck, settings window, menu: `make e2e` and `tests/test_notetype.py`.
- One review per card across 24 cards in a real Anki 26.11: `make e2e`.
- Packaging: `make package` writes `dist/midirep.ankiaddon`.
- Windows (`winmm`) and Linux (ALSA raw MIDI) backends written: `make test`, 186 passing; never run with a device.
- `make smoke` reviews four cards in a real Anki with injected notes: passed in CI on macOS, Windows and Linux (run for commit a6dc823).
- Automatic grading by tries with any key to move on, on by default; piano-like sound for pressed keys: `make test` (202 passing), `make e2e` (26 reviews).
- Recorded piano samples replace the synthesized tone; release measured click-free; free-play window: `make test` (210 passing), `make smoke`.
