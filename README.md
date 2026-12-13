<h1 align="center">midirep</h1>

<p align="center">answer anki flashcards by playing a midi keyboard</p>

midirep is an Anki add-on that shows a note or chord on a staff, listens to your MIDI keyboard, and tells you whether you played it right.

<p align="center">
  <img src="docs/screenshots/question.png" width="32%" alt="A card showing middle C on a treble staff">
  <img src="docs/screenshots/wrong.png" width="32%" alt="Feedback after a wrong note">
  <img src="docs/screenshots/chord.png" width="32%" alt="The answer side of a chord card">
</p>

## Setup

Download `midirep.ankiaddon` from the [latest release](https://github.com/mmerioles/midirep/releases/latest) and open it, or build it yourself. It needs nothing else installed.

```sh
make setup      # install the development tools with uv
make package    # writes dist/midirep.ankiaddon
make deck       # writes dist/midirep-demo.apkg, the demo deck as a file
open dist/midirep.ankiaddon   # Anki asks to install it; restart Anki afterwards
```

## Usage

Plug in a MIDI keyboard, choose Tools → midirep → Add demo deck (or import `midirep-demo.apkg` from the [latest release](https://github.com/mmerioles/midirep/releases/latest)), and review the deck "midirep demo". Anki schedules the cards as usual, FSRS included.

```text
card shows a note or chord  →  you play it and hear a piano  →  the keys you hold turn green or red
→  when it is right the answer appears with a grade: first try Good, second Hard, later Again
→  press any key on the keyboard for the next card
```

## Play

Tools → midirep → Free play opens a window with no cards: it shows the keys you hold on a grand staff, names them, and sounds them. While it is open, cards do not react to the keyboard.

```text
hold C4 and E4  →  both appear on the treble staff  →  let go  →  the staff is empty again
```

## Cards

Make your own cards with the note type `midirep`. Only **Notes** is required; write notes as `C4`, `F#3`, `Bb2`, with middle C as `C4`.

```text
Prompt          Play this chord
Notes           C4 E4 G4
Clef            treble | bass | grand          blank: chosen to fit the notes
Mode            single | chord                 blank: chosen by the number of notes
Match           exact | pitch-class            blank: use the setting; pitch-class accepts any octave
Show Notation   question | answer              answer hides the staff until the card is revealed
Explanation     C major: C, E and G.
```

## Settings

Tools → midirep → Settings. Anki's own grade buttons always work and override the automatic grade.

```text
MIDI keyboard        which device to use, and whether it is connected
Answers              require the written octave; how close together a chord must be played
Automatic grading    on or off; the grade for a first, second and later try; move on by any key or after a delay
Keys as buttons      keyboard keys that reveal the answer or grade Again, Hard, Good, Easy
Display and sound    show or hide the connection line and the held keys; piano sound on or off
```

## Platforms

MIDI input is written for macOS, Windows and Linux, using only what each system ships with. Only macOS has been run with a MIDI device so far.

```text
macOS      CoreMIDI; run against Anki 26.11 with a software MIDI keyboard
Windows    winmm; never run with a MIDI device; another program using the keyboard blocks it
Linux      ALSA raw MIDI files in /dev/snd; never run with a MIDI device; hardware ports only
phones     AnkiMobile and AnkiDroid do not run add-ons; cards show the prompt, and the notes as text on the back
```

No physical MIDI keyboard has been tried on any system yet: see [docs/TESTING.md](docs/TESTING.md) for what is and is not verified. The piano sound is one recording every six keys, stretched to the keys between. Single notes and chords only; no rhythm, sequences or ear training yet.

## Development

Everything that judges an answer runs without Anki or hardware. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) explains the design.

```sh
make test       # unit tests, no keyboard needed
make lint       # ruff and mypy
make run        # Anki with the add-on from src/, in its own folder
make e2e        # a real Anki reviewing the demo deck with a software keyboard (macOS)
make smoke      # a real Anki reviewing a few cards with injected notes (any system)
uv run python tools/virtual_keyboard.py   # a software keyboard to type notes into
```

## Contributing

Read [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) first. Issues and pull requests are welcome.

```sh
make test && make lint
```

## Publishing

Create an AnkiWeb account at ankiweb.net well ahead of time: new accounts cannot upload add-ons for an unpublished waiting period. Until then, share the file from a GitHub release.

```text
1. check      make test && make lint && make e2e
2. version    set human_version in src/midirep/manifest.json and version in pyproject.toml, commit
3. tag        git tag v0.1.0 && git push origin main v0.1.0
4. download   GitHub builds midirep.ankiaddon and midirep-demo.apkg and attaches them to the v0.1.0 release
5. try it     in a fresh Anki profile: Tools → Add-ons → Install from file, then restart
6. ankiweb    ankiweb.net/shared/addons → Upload
                title         one line, under 80 characters
                support page  https://github.com/mmerioles/midirep/issues
                description   Markdown: what it does, which systems it works on, "License: MIT"
                branch        min version 23.10, max version empty, the downloaded file
7. code       AnkiWeb shows a numeric code for the add-on; add it to this README
```

People install it from Tools → Add-ons → Get Add-ons with the code, or by opening the `.ankiaddon` file from the release. To publish an update, repeat steps 1 to 5 with the next version, then upload the new file at ankiweb.net/shared/mine → Update; users keep their settings.
